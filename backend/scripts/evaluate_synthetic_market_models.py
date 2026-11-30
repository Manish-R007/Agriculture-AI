"""Train/evaluate the app's rolling forecasts on synthetic demo market rows.

Uses chronological 80/20 splits per crop-market. Forecasts are re-issued every
seven days in the test period, using only data that would have been available
at each forecast origin. This validates code paths, not real-world accuracy.
"""

import csv
import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("DEBUG", "true")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ml.price_predictor import _forecast_target, _simulate_forecast  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "agri_market_demo_synthetic.csv"
REPORT_JSON = ROOT / "data" / "synthetic_model_evaluation.json"
RANKINGS_CSV = ROOT / "data" / "synthetic_market_rankings.csv"
TARGETS = {
    "price": "modal_price",
    "demand": "demand_qty_quintal",
    "arrival": "arrival_qty",
}


def number(value):
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) else None
    except (TypeError, ValueError):
        return None


def read_series():
    grouped = defaultdict(list)
    costs = {}
    with DATA.open("r", encoding="utf-8-sig", newline="") as source:
        for raw in csv.DictReader(source):
            key = (raw["commodity"], raw["market"])
            day = datetime.strptime(raw["date"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
            grouped[key].append({
                "date": day,
                "price": number(raw.get(TARGETS["price"])),
                "demand": number(raw.get(TARGETS["demand"])),
                "arrival": number(raw.get(TARGETS["arrival"])),
                "msp": number(raw.get("msp_2026_27")),
            })
            costs[key] = number(raw.get("transport_cost_per_quintal_inr"))
    for rows in grouped.values():
        rows.sort(key=lambda row: row["date"])
    return grouped, costs


def score(target, predicted, actual):
    errors = [p - a for p, a in zip(predicted, actual)]
    mae = sum(abs(err) for err in errors) / len(errors)
    rmse = math.sqrt(sum(err * err for err in errors) / len(errors))
    smape = sum(2 * abs(p - a) / max(abs(p) + abs(a), 1e-9) for p, a in zip(predicted, actual)) / len(errors) * 100
    return {"target": target, "n_test_predictions": len(errors), "mae": round(mae, 3), "rmse": round(rmse, 3), "smape_percent": round(smape, 3)}


def evaluate_series(rows, target, split_ratio=0.8):
    cutoff = max(30, int(len(rows) * split_ratio))
    predicted, actual, naive = [], [], []
    selected = defaultdict(int)
    for origin in range(cutoff, len(rows), 7):
        history = rows[:origin]
        result = _forecast_target(history, target, 7)
        if not result.get("available"):
            continue
        selected[result["selected_method"]] += 1
        by_date = {dt.date(): value for dt, value in result["predictions"]}
        last_value = next((row[target] for row in reversed(history) if row[target] is not None), None)
        for row in rows[origin:origin + 7]:
            key = row["date"].date()
            if key in by_date and row[target] is not None:
                predicted.append(by_date[key])
                actual.append(row[target])
                naive.append(last_value)
    if not actual:
        return None
    chosen_score = score(target, predicted, actual)
    baseline_score = score(target, naive, actual)
    chosen_score.update({
        "last_value_baseline_mae": baseline_score["mae"],
        "selected_methods": dict(selected),
        "training_test_split": "chronological 80/20, weekly 7-day forecast origins",
    })
    return chosen_score


def main():
    grouped, costs = read_series()
    results = {}
    for target in TARGETS:
        all_predictions, all_actual, all_naive = [], [], []
        benchmark_predictions = defaultdict(list)
        method_counts = defaultdict(int)
        evaluated_groups = 0
        for rows in grouped.values():
            cutoff = max(30, int(len(rows) * 0.8))
            for origin in range(cutoff, len(rows), 7):
                history = rows[:origin]
                forecast = _forecast_target(history, target, 7)
                if not forecast.get("available"):
                    continue
                evaluated_groups += 1
                method_counts[forecast["selected_method"]] += 1
                predicted_by_date = {dt.date(): value for dt, value in forecast["predictions"]}
                test_end = rows[min(origin + 6, len(rows) - 1)]["date"]
                benchmark_maps = {
                    method: _simulate_forecast(None, history, target, test_end, method)
                    for method in ("last observed", "7-observation mean", "7-day seasonal naive")
                }
                last_value = next((row[target] for row in reversed(history) if row[target] is not None), None)
                for row in rows[origin:origin + 7]:
                    day = row["date"].date()
                    if day in predicted_by_date and row[target] is not None:
                        all_predictions.append(predicted_by_date[day])
                        all_actual.append(row[target])
                        all_naive.append(last_value)
                        for method, values in benchmark_maps.items():
                            if day in values:
                                benchmark_predictions[method].append(values[day])
        if all_actual:
            result = score(target, all_predictions, all_actual)
            result.update({
                "last_value_baseline_mae": score(target, all_naive, all_actual)["mae"],
                "test_baseline_metrics": {
                    method: score(target, predictions, all_actual)
                    for method, predictions in benchmark_predictions.items()
                },
                "forecast_windows": evaluated_groups,
                "selected_methods": dict(method_counts),
                "training_test_split": "chronological 80/20 per crop-market, weekly 7-day forecast origins",
            })
            results[target] = result

    rankings = []
    for (crop, market), rows in grouped.items():
        result = _forecast_target(rows, "price", 7)
        values = [value for _, value in result.get("predictions", [])]
        if not values:
            continue
        transport = costs[(crop, market)] or 0
        avg_price = sum(values) / len(values)
        rankings.append({
            "crop": crop,
            "market": market,
            "predicted_average_price_inr_per_quintal": round(avg_price, 2),
            "synthetic_transport_cost_inr_per_quintal": transport,
            "predicted_net_price_inr_per_quintal": round(avg_price - transport, 2),
            "forecast_method": result.get("selected_method"),
            "is_synthetic": True,
        })
    rankings.sort(key=lambda row: (row["crop"], -row["predicted_net_price_inr_per_quintal"]))
    for crop in {row["crop"] for row in rankings}:
        for rank, row in enumerate([item for item in rankings if item["crop"] == crop], 1):
            row["rank"] = rank

    report = {
        "dataset": DATA.name,
        "synthetic_only": True,
        "warning": "Generated data validates implementation and demonstration flow only. It is not evidence of real market forecasting accuracy.",
        "rows": sum(len(rows) for rows in grouped.values()),
        "crop_market_series": len(grouped),
        "metrics": results,
        "market_rankings_rows": len(rankings),
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    with RANKINGS_CSV.open("w", encoding="utf-8", newline="") as output:
        fields = list(rankings[0]) if rankings else []
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rankings)
    print(json.dumps(report, indent=2))
    print(f"Wrote rankings to {RANKINGS_CSV}")


if __name__ == "__main__":
    main()

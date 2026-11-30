"""Generate a clearly synthetic market dataset for feature demos and model checks.

Nothing in the output represents a real mandi, location, price, arrival, demand,
or freight quote. The existing national sample is used only to scale crop prices.
"""

import csv
import math
import random
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "agri_market_schema_transformed.csv"
OUTPUT = ROOT / "data" / "agri_market_demo_synthetic.csv"
SEED = 20261130
START = date(2025, 1, 1)
END = date(2026, 11, 30)

MARKETS = [
    {"market": "Demo Mandi North (Synthetic)", "state": "Synthetic State A", "district": "Synthetic District 1", "price_factor": 1.035, "transport": 110.0},
    {"market": "Demo Mandi Central (Synthetic)", "state": "Synthetic State A", "district": "Synthetic District 2", "price_factor": 1.010, "transport": 65.0},
    {"market": "Demo Mandi West (Synthetic)", "state": "Synthetic State B", "district": "Synthetic District 3", "price_factor": 0.985, "transport": 35.0},
    {"market": "Demo Mandi South (Synthetic)", "state": "Synthetic State B", "district": "Synthetic District 4", "price_factor": 0.960, "transport": 20.0},
]


def load_crop_anchors():
    grouped = defaultdict(list)
    msp = {}
    groups = {}
    with SOURCE.open("r", encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            crop = row["commodity"].strip()
            try:
                price = float(row["national_aggregate_price"])
            except (TypeError, ValueError):
                continue
            grouped[crop].append(price)
            try:
                msp[crop] = float(row["msp_2026_27"])
            except (TypeError, ValueError):
                pass
            groups[crop] = row.get("commodity_group", "Other")

    # Six crops spanning grains and vegetables, including crops with missing MSP.
    chosen = ["Bajra(Pearl Millet/Cumbu)", "Maize", "Paddy(Common)", "Wheat", "Onion", "Tomato"]
    anchors = {}
    for crop in chosen:
        values = grouped.get(crop, [])
        if not values:
            raise ValueError(f"No supplied price values found for {crop!r}")
        anchors[crop] = {
            "price": sum(values) / len(values),
            "msp": msp.get(crop),
            "group": groups[crop],
        }
    return anchors


def main():
    rng = random.Random(SEED)
    anchors = load_crop_anchors()
    headers = [
        "date", "state", "district", "market", "commodity", "variety", "grade",
        "min_price", "max_price", "modal_price", "arrival_qty", "unit",
        "national_aggregate_price", "national_arrival_qty_mt", "msp_2026_27",
        "commodity_group", "data_scope", "source_price_field", "source_arrival_field",
        "demand_qty_quintal", "transport_cost_per_quintal_inr", "data_origin",
    ]
    days = (END - START).days + 1
    with OUTPUT.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=headers)
        writer.writeheader()
        for crop_index, (crop, info) in enumerate(anchors.items()):
            base = info["price"]
            for market_index, market in enumerate(MARKETS):
                market_trend = 0.000045 * ((market_index % 2) * 2 - 1)
                for offset in range(days):
                    day = START + timedelta(days=offset)
                    annual = math.sin((2 * math.pi * (day.timetuple().tm_yday + crop_index * 13)) / 365.25)
                    seasonal = 1 + 0.075 * annual
                    trend = 1 + market_trend * (offset - days * 0.45)
                    weekly = 1 + 0.008 * math.sin(2 * math.pi * day.weekday() / 7)
                    price = max(100.0, base * market["price_factor"] * seasonal * trend * weekly * (1 + rng.gauss(0, 0.012)))

                    # Synthetic demand has seasonality and price sensitivity; arrivals model supply.
                    crop_scale = 1.0 + crop_index * 0.08
                    arrivals = max(0.4, (26 + 8 * (1 - annual) + rng.gauss(0, 3.0)) * crop_scale)
                    demand = max(15.0, (210 + 52 * annual - 0.012 * (price - base) + rng.gauss(0, 15)) * crop_scale)
                    spread = 0.07 if crop in ("Onion", "Tomato") else 0.045
                    writer.writerow({
                        "date": day.isoformat(),
                        "state": market["state"],
                        "district": market["district"],
                        "market": market["market"],
                        "commodity": crop,
                        "variety": "Synthetic demo variety",
                        "grade": "Synthetic demo grade",
                        "min_price": round(price * (1 - spread), 2),
                        "max_price": round(price * (1 + spread), 2),
                        "modal_price": round(price, 2),
                        "arrival_qty": round(arrivals, 2),
                        "unit": "INR/quintal",
                        "national_aggregate_price": "",
                        "national_arrival_qty_mt": "",
                        "msp_2026_27": info["msp"] if info["msp"] is not None else "",
                        "commodity_group": info["group"],
                        "data_scope": "Synthetic demo market row",
                        "source_price_field": "Synthetic generated modal price",
                        "source_arrival_field": "Synthetic generated arrival quantity",
                        "demand_qty_quintal": round(demand, 2),
                        "transport_cost_per_quintal_inr": market["transport"],
                        "data_origin": "synthetic_demo_not_real_market_data",
                    })
    print(f"Wrote {len(anchors) * len(MARKETS) * days:,} synthetic rows to {OUTPUT}")
    print(f"Crops: {len(anchors)} | fictional markets: {len(MARKETS)} | dates: {START} to {END}")


if __name__ == "__main__":
    main()

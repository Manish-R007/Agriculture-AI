"""
AgriConnect AI - Scikit-Learn Market Intelligence & Price Prediction Service
Trains lightweight regression models ONLY on genuine MarketPrice records and
completed platform Transactions stored in MongoDB.
If insufficient real training data exists, explicitly returns prediction_available=False.
"""

import re
from datetime import datetime, timedelta, timezone
from typing import Optional
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge

from app.models.market_price import MarketPrice
from app.models.product import Product
from app.models.bid import Bid
from app.models.transaction import Transaction

MIN_TRAINING_RECORDS = 6


async def analyze_crop_market_and_predict(
    crop_name: str,
    days_ahead: int = 7,
) -> dict:
    """
    Analyze historical market prices & platform bids for a crop and produce
    Scikit-learn price forecasts when sufficient real records exist.
    """
    regex = {"$regex": re.escape(crop_name.strip()), "$options": "i"}
    price_docs = (
        await MarketPrice.find({"crop_name": regex})
        .sort([("price_date", 1), ("fetched_at", 1)])
        .to_list()
    )

    # Also gather real platform bid/listing demand for this crop
    active_listings = await Product.find(
        {"crop_name": regex, "status": {"$in": ["active", "bidding"]}}
    ).to_list()
    listing_ids = [str(p.id) for p in active_listings]
    bids_count = 0
    if listing_ids:
        bids_count = await Bid.find({"product_id": {"$in": listing_ids}}).count()

    completed_txs = await Transaction.find(
        {"crop_name": regex, "status": "completed"}
    ).to_list()

    latest_fetched_at = (
        max(d.fetched_at for d in price_docs).isoformat() if price_docs else None
    )

    # Compute market-by-market comparison from actual records
    by_market = {}
    for d in price_docs:
        val = d.modal_price or d.max_price or d.min_price
        if val is None:
            continue
        mkey = f"{d.market_name or 'Regional Mandi'} ({d.district or d.state or 'India'})"
        by_market.setdefault(mkey, []).append(val)

    market_comparison = [
        {
            "market": mkey,
            "avg_modal_price": round(float(np.mean(vals)), 2),
            "latest_price": round(float(vals[-1]), 2),
            "samples": len(vals),
        }
        for mkey, vals in by_market.items()
    ]
    market_comparison.sort(key=lambda x: x["avg_modal_price"], reverse=True)

    # Demand indicator from real marketplace activity
    if len(active_listings) == 0 and len(completed_txs) == 0:
        demand_signal = "Insufficient platform trading activity"
    else:
        bids_per_listing = bids_count / max(1, len(active_listings))
        if bids_per_listing >= 3 or len(completed_txs) >= 5:
            demand_signal = "High Demand"
        elif bids_per_listing >= 1 or len(completed_txs) >= 1:
            demand_signal = "Moderate Demand"
        else:
            demand_signal = "Low / Early Demand"

    # Build time-series training points strictly from real stored prices
    valid_series = []
    for idx, d in enumerate(price_docs):
        y_val = d.modal_price or d.max_price or d.min_price
        if y_val is not None:
            dt = d.price_date or d.fetched_at
            valid_series.append((dt, float(y_val), d.min_price, d.max_price, d.market_name, d.source))

    if len(valid_series) < MIN_TRAINING_RECORDS:
        return {
            "crop_name": crop_name,
            "data_available": len(valid_series) > 0,
            "prediction_available": False,
            "reason": (
                f"Insufficient historical market data ({len(valid_series)} records found; "
                f"at least {MIN_TRAINING_RECORDS} real market price records are required to train the ML model)."
            ),
            "latest_data_updated_at": latest_fetched_at,
            "records_count": len(valid_series),
            "historical_prices": [
                {
                    "date": dt.strftime("%Y-%m-%d"),
                    "modal_price": val,
                    "min_price": min_p,
                    "max_price": max_p,
                    "market": mkt,
                    "source": src,
                }
                for dt, val, min_p, max_p, mkt, src in valid_series
            ],
            "market_comparison": market_comparison,
            "demand_analysis": {
                "signal": demand_signal,
                "active_listings": len(active_listings),
                "active_bids": bids_count,
                "completed_transactions": len(completed_txs),
            },
            "predictions": [],
            "recommendation": None,
        }

    # Train lightweight Scikit-learn models on real chronological series
    base_dt = valid_series[0][0]
    X = np.array(
        [[(dt - base_dt).total_seconds() / 86400.0, dt.month, dt.weekday()] for dt, *_ in valid_series],
        dtype=float,
    )
    y = np.array([val for _, val, *_ in valid_series], dtype=float)

    rf = RandomForestRegressor(n_estimators=50, random_state=42, max_depth=6)
    ridge = Ridge(alpha=1.0)
    rf.fit(X, y)
    ridge.fit(X, y)

    last_dt = valid_series[-1][0]
    predictions = []
    for step in range(1, min(days_ahead, 14) + 1):
        fut_dt = last_dt + timedelta(days=step)
        x_fut = np.array(
            [[(fut_dt - base_dt).total_seconds() / 86400.0, fut_dt.month, fut_dt.weekday()]],
            dtype=float,
        )
        pred_val = float(0.6 * rf.predict(x_fut)[0] + 0.4 * ridge.predict(x_fut)[0])
        predictions.append(
            {
                "date": fut_dt.strftime("%Y-%m-%d"),
                "predicted_modal_price": round(max(0.0, pred_val), 2),
                "is_ml_prediction": True,
            }
        )

    latest_actual = y[-1]
    avg_pred = float(np.mean([p["predicted_modal_price"] for p in predictions]))
    pct_change = ((avg_pred - latest_actual) / max(1.0, latest_actual)) * 100.0
    best_market = market_comparison[0]["market"] if market_comparison else "local mandi"

    if pct_change > 2.5:
        rec = (
            f"ML forecast indicates an upward trend (+{pct_change:.1f}% over next {len(predictions)} days) "
            f"based on {len(valid_series)} real records. Highest historical prices observed at {best_market}."
        )
    elif pct_change < -2.5:
        rec = (
            f"ML forecast suggests a softening trend ({pct_change:.1f}%) based on {len(valid_series)} real records. "
            f"Consider selling promptly or targeting {best_market}."
        )
    else:
        rec = (
            f"Prices appear stable ({pct_change:+.1f}%). Compare offers on AgriConnect against {best_market}."
        )

    return {
        "crop_name": crop_name,
        "data_available": True,
        "prediction_available": True,
        "model_info": "Scikit-learn Ensemble (RandomForestRegressor + Ridge) trained strictly on stored MongoDB market records",
        "latest_data_updated_at": latest_fetched_at,
        "records_count": len(valid_series),
        "historical_prices": [
            {
                "date": dt.strftime("%Y-%m-%d"),
                "modal_price": val,
                "min_price": min_p,
                "max_price": max_p,
                "market": mkt,
                "source": src,
            }
            for dt, val, min_p, max_p, mkt, src in valid_series[-30:]
        ],
        "market_comparison": market_comparison[:10],
        "demand_analysis": {
            "signal": demand_signal,
            "active_listings": len(active_listings),
            "active_bids": bids_count,
            "completed_transactions": len(completed_txs),
        },
        "predictions": predictions,
        "recommendation": rec,
    }

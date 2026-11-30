"""
AgriConnect AI - Market Intelligence & ML Forecasting Routes
"""

import re
from typing import Optional
from fastapi import APIRouter, Depends, File, Query, UploadFile

from app.core.security import get_current_user
from app.models.market_price import MarketPrice
from app.models.user import User
from app.services.market.market_data_service import (
    sync_agmarknet_from_datagov,
    import_agmarknet_csv_bytes,
)
from app.services.ml.price_predictor import analyze_crop_market_and_predict

router = APIRouter()


@router.get("/prices")
async def get_market_prices(
    crop_name: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
):
    """Retrieve stored real agricultural market prices with source & last-updated timestamp."""
    query = {}
    if crop_name:
        query["crop_name"] = {"$regex": re.escape(crop_name.strip()), "$options": "i"}
    if state:
        query["state"] = {"$regex": re.escape(state.strip()), "$options": "i"}

    records = await MarketPrice.find(query).sort("-fetched_at").limit(limit).to_list()
    latest_updated = records[0].fetched_at.isoformat() if records else None
    crops = sorted({r.crop_name for r in records})

    return {
        "count": len(records),
        "latest_updated_at": latest_updated,
        "available_crops": crops,
        "records": [
            {
                "id": str(r.id),
                "crop_name": r.crop_name,
                "market_name": r.market_name,
                "district": r.district,
                "state": r.state,
                "min_price": r.min_price,
                "max_price": r.max_price,
                "modal_price": r.modal_price,
                "unit": r.unit,
                "source": r.source,
                "price_date": r.price_date,
                "fetched_at": r.fetched_at,
            }
            for r in records
        ],
    }


@router.post("/sync")
async def sync_external_market_prices(
    commodity: Optional[str] = Query(None),
    state: Optional[str] = Query("Karnataka"),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
):
    """Fetch real mandi prices from data.gov.in Agmarknet API and store in MongoDB."""
    return await sync_agmarknet_from_datagov(
        commodity=commodity, state=state, limit=limit
    )


@router.post("/import-csv")
async def import_market_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """Upload an official Agmarknet/eNAM CSV export into MongoDB."""
    content = await file.read()
    return await import_agmarknet_csv_bytes(content, source_label=f"Agmarknet CSV ({file.filename})")


@router.get("/predict")
async def predict_crop_price(
    crop_name: str = Query(..., min_length=1),
    days_ahead: int = Query(7, ge=1, le=14),
):
    """Run Scikit-learn price prediction & market analysis on real stored market data."""
    return await analyze_crop_market_and_predict(crop_name=crop_name, days_ahead=days_ahead)

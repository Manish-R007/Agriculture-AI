"""
AgriConnect AI - Real Agricultural Market Data Service
Fetches genuine mandi prices from data.gov.in (Agmarknet open dataset resource)
when DATA_GOV_API_KEY is configured, or ingests verified Agmarknet CSV exports.
NEVER fabricates or hardcodes market prices.
"""

import csv
import io
from datetime import datetime, timezone
from typing import Optional
import httpx
from fastapi import HTTPException, status

from app.core.config import settings
from app.models.market_price import MarketPrice

# Official data.gov.in Agmarknet daily commodity price resource ID
DATA_GOV_AGMARKNET_RESOURCE_ID = "9ef84268-d588-465a-a308-a864a43d0070"
DATA_GOV_URL = f"https://api.data.gov.in/resource/{DATA_GOV_AGMARKNET_RESOURCE_ID}"


def _parse_float(val) -> Optional[float]:
    try:
        if val is None or str(val).strip() == "":
            return None
        return float(str(val).replace(",", "").strip())
    except Exception:
        return None


def _parse_date(val: str) -> Optional[datetime]:
    if not val:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(val.strip(), fmt).replace(tzinfo=timezone.utc)
        except Exception:
            continue
    return None


async def sync_agmarknet_from_datagov(
    commodity: Optional[str] = None,
    state: Optional[str] = "Karnataka",
    limit: int = 50,
) -> dict:
    """
    Fetch real-time mandi price records from data.gov.in Agmarknet API.
    Requires DATA_GOV_API_KEY in backend/.env (free registration on data.gov.in).
    """
    api_key = settings.DATA_GOV_API_KEY.strip()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "External market API unavailable: DATA_GOV_API_KEY is not configured in backend/.env. "
                "Get a free API key at https://data.gov.in/ or upload an official Agmarknet CSV dataset."
            ),
        )

    params = {
        "api-key": api_key,
        "format": "json",
        "limit": min(max(limit, 1), 200),
    }
    if state:
        params["filters[state]"] = state
    if commodity:
        params["filters[commodity]"] = commodity

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(DATA_GOV_URL, params=params)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to reach data.gov.in Agmarknet API: {str(exc)}",
        )

    if resp.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"data.gov.in API returned HTTP {resp.status_code}: {resp.text[:300]}",
        )

    data = resp.json()
    records = data.get("records") or []
    now = datetime.now(timezone.utc)
    inserted = 0

    for rec in records:
        crop = (rec.get("commodity") or "").strip()
        if not crop:
            continue
        modal_p = _parse_float(rec.get("modal_price"))
        min_p = _parse_float(rec.get("min_price"))
        max_p = _parse_float(rec.get("max_price"))
        if modal_p is None and min_p is None and max_p is None:
            continue

        mp = MarketPrice(
            crop_name=crop,
            market_name=(rec.get("market") or "").strip() or None,
            district=(rec.get("district") or "").strip() or None,
            state=(rec.get("state") or state or "").strip() or None,
            min_price=min_p,
            max_price=max_p,
            modal_price=modal_p,
            unit="quintal",
            source="data.gov.in (Agmarknet)",
            source_url=DATA_GOV_URL,
            fetched_at=now,
            price_date=_parse_date(rec.get("arrival_date", "")),
        )
        await mp.insert()
        inserted += 1

    return {
        "success": True,
        "source": "data.gov.in (Agmarknet)",
        "records_fetched": len(records),
        "records_saved": inserted,
        "fetched_at": now.isoformat(),
    }


async def import_agmarknet_csv_bytes(csv_bytes: bytes, source_label: str = "Agmarknet CSV") -> dict:
    """Import real agricultural market data from an official Agmarknet/eNAM CSV file."""
    text = csv_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV file has no header row.")

    # Normalize header keys lowercase
    now = datetime.now(timezone.utc)
    inserted = 0
    for raw_row in reader:
        row = {k.strip().lower(): (v or "").strip() for k, v in raw_row.items() if k}
        crop = row.get("commodity") or row.get("crop_name") or row.get("crop")
        if not crop:
            continue
        modal_p = _parse_float(
            row.get("modal_price")
            or row.get("modal price")
            or row.get("modal price (rs./quintal)")
            or row.get("modal_x0020_price")
            or row.get("modal")
        )
        min_p = _parse_float(
            row.get("min_price")
            or row.get("min price")
            or row.get("min price (rs./quintal)")
            or row.get("min_x0020_price")
            or row.get("min")
        )
        max_p = _parse_float(
            row.get("max_price")
            or row.get("max price")
            or row.get("max price (rs./quintal)")
            or row.get("max_x0020_price")
            or row.get("max")
        )
        if modal_p is None and min_p is None and max_p is None:
            continue

        mp = MarketPrice(
            crop_name=crop,
            market_name=row.get("market") or row.get("market_name") or row.get("market name") or None,
            district=row.get("district") or None,
            state=row.get("state") or "Karnataka",
            min_price=min_p,
            max_price=max_p,
            modal_price=modal_p or ((min_p + max_p) / 2 if min_p and max_p else min_p or max_p),
            unit=row.get("unit") or "quintal",
            source=source_label,
            fetched_at=now,
            price_date=_parse_date(
                row.get("arrival_date")
                or row.get("arrival date")
                or row.get("price_date")
                or row.get("price date")
                or ""
            ),
        )
        await mp.insert()
        inserted += 1

    if inserted == 0:
        raise HTTPException(
            status_code=400,
            detail="No valid market price rows found in CSV. Expected columns like commodity/crop_name, modal_price, min_price, max_price, market, district, state.",
        )

    return {
        "success": True,
        "source": source_label,
        "records_saved": inserted,
        "fetched_at": now.isoformat(),
    }

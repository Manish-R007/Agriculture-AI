"""
AgriConnect AI - Product (Crop Listing) Routes
Create, search/filter, view, update, delete crop listings + real-time WebSocket broadcasts.
"""

from datetime import datetime, timezone
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from beanie import PydanticObjectId
import re

from app.models.product import Product
from app.models.user import User
from app.schemas.product import (
    ProductCreateRequest,
    ProductUpdateRequest,
    ProductResponse,
)
from app.core.security import get_current_user, get_current_farmer
from app.core.websocket_manager import manager
from app.utils.file_upload import save_uploaded_image

router = APIRouter()


def serialize_product(p: Product) -> ProductResponse:
    return ProductResponse(
        id=str(p.id),
        farmer_id=p.farmer_id,
        farmer_name=p.farmer_name,
        crop_name=p.crop_name,
        description=p.description,
        category=p.category or "crops",
        quantity=p.quantity,
        unit=p.unit,
        expected_price=p.expected_price,
        quality=p.quality,
        harvest_date=p.harvest_date,
        images=p.images or [],
        location=p.location,
        location_coords=p.location_coords,
        district=p.district,
        state=p.state,
        status=p.status,
        highest_bid=p.highest_bid,
        total_bids=p.total_bids,
        accepted_bid_id=p.accepted_bid_id,
        winning_buyer_id=p.winning_buyer_id,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


@router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreateRequest,
    current_farmer: User = Depends(get_current_farmer),
):
    """Create a new crop listing (Farmer only) and broadcast to marketplace."""
    now = datetime.now(timezone.utc)
    product = Product(
        farmer_id=str(current_farmer.id),
        farmer_name=current_farmer.full_name,
        crop_name=payload.crop_name.strip(),
        description=payload.description,
        category=payload.category,
        quantity=payload.quantity,
        unit=payload.unit,
        expected_price=payload.expected_price,
        quality=payload.quality,
        harvest_date=payload.harvest_date,
        location=payload.location or current_farmer.farm_address,
        location_coords=payload.location_coords or current_farmer.farm_location,
        district=payload.district or current_farmer.district,
        state=payload.state or current_farmer.state or "Karnataka",
        status="active",
        highest_bid=0.0,
        total_bids=0,
        created_at=now,
        updated_at=now,
    )
    await product.insert()

    resp = serialize_product(product)
    await manager.broadcast_to_all(
        {"type": "listing_created", "product": resp.model_dump(mode="json")}
    )
    return resp


@router.post("/{product_id}/images", response_model=ProductResponse)
async def upload_product_images(
    product_id: str,
    files: List[UploadFile] = File(...),
    current_farmer: User = Depends(get_current_farmer),
):
    """Upload one or more images for a farmer's crop listing."""
    try:
        product = await Product.get(PydanticObjectId(product_id))
    except Exception:
        product = None

    if not product:
        raise HTTPException(status_code=404, detail="Listing not found.")
    if product.farmer_id != str(current_farmer.id):
        raise HTTPException(status_code=403, detail="You can only modify your own listings.")

    uploaded_urls = []
    for f in files[:5]:  # cap to 5 files per upload call
        url = await save_uploaded_image(f, "crops")
        uploaded_urls.append(url)

    product.images = (product.images or []) + uploaded_urls
    product.updated_at = datetime.now(timezone.utc)
    await product.save()

    resp = serialize_product(product)
    await manager.broadcast_to_all(
        {"type": "listing_updated", "product": resp.model_dump(mode="json")}
    )
    return resp


@router.get("/", response_model=List[ProductResponse])
async def list_products(
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    quality: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    min_price: Optional[float] = Query(None, ge=0),
    max_price: Optional[float] = Query(None, ge=0),
    sort_by: str = Query("newest"),  # newest, price_asc, price_desc, highest_bid
):
    """Browse, search, filter, and sort crop listings from MongoDB."""
    query = {}
    if status_filter and status_filter != "all":
        query["status"] = status_filter
    elif not status_filter:
        query["status"] = {"$in": ["active", "bidding"]}

    if category and category != "all":
        query["category"] = category
    if quality and quality != "all":
        query["quality"] = quality
    if district:
        query["district"] = {"$regex": re.escape(district.strip()), "$options": "i"}
    if search:
        regex = {"$regex": re.escape(search.strip()), "$options": "i"}
        query["$or"] = [
            {"crop_name": regex},
            {"description": regex},
            {"district": regex},
            {"farmer_name": regex},
        ]
    if min_price is not None or max_price is not None:
        price_q = {}
        if min_price is not None:
            price_q["$gte"] = min_price
        if max_price is not None:
            price_q["$lte"] = max_price
        query["expected_price"] = price_q

    sort_map = {
        "newest": "-created_at",
        "price_asc": "+expected_price",
        "price_desc": "-expected_price",
        "highest_bid": "-highest_bid",
    }
    sort_expr = sort_map.get(sort_by, "-created_at")

    products = await Product.find(query).sort(sort_expr).to_list()
    return [serialize_product(p) for p in products]


@router.get("/my-listings", response_model=List[ProductResponse])
async def get_my_listings(current_farmer: User = Depends(get_current_farmer)):
    """Return all crop listings created by the logged-in farmer."""
    products = (
        await Product.find(Product.farmer_id == str(current_farmer.id))
        .sort("-created_at")
        .to_list()
    )
    return [serialize_product(p) for p in products]


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product_detail(product_id: str):
    """Get full details for a single crop listing."""
    try:
        product = await Product.get(PydanticObjectId(product_id))
    except Exception:
        product = None

    if not product:
        raise HTTPException(status_code=404, detail="Crop listing not found.")
    return serialize_product(product)


@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: str,
    payload: ProductUpdateRequest,
    current_farmer: User = Depends(get_current_farmer),
):
    """Update a farmer's own crop listing (blocked if already sold)."""
    try:
        product = await Product.get(PydanticObjectId(product_id))
    except Exception:
        product = None

    if not product:
        raise HTTPException(status_code=404, detail="Listing not found.")
    if product.farmer_id != str(current_farmer.id):
        raise HTTPException(status_code=403, detail="You can only edit your own listings.")
    if product.status == "sold":
        raise HTTPException(status_code=400, detail="Sold listings cannot be modified.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(product, field, value)
    product.updated_at = datetime.now(timezone.utc)
    await product.save()

    resp = serialize_product(product)
    await manager.broadcast_to_all(
        {"type": "listing_updated", "product": resp.model_dump(mode="json")}
    )
    return resp


@router.delete("/{product_id}")
async def delete_product(
    product_id: str,
    current_user: User = Depends(get_current_user),
):
    """Remove a crop listing (owner farmer or admin only; blocked if sold)."""
    try:
        product = await Product.get(PydanticObjectId(product_id))
    except Exception:
        product = None

    if not product:
        raise HTTPException(status_code=404, detail="Listing not found.")
    if product.farmer_id != str(current_user.id) and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Unauthorized to delete this listing.")
    if product.status == "sold":
        raise HTTPException(status_code=400, detail="Cannot delete a sold listing.")

    await product.delete()
    await manager.broadcast_to_all(
        {"type": "listing_deleted", "product_id": product_id}
    )
    return {"success": True, "message": "Listing removed.", "product_id": product_id}

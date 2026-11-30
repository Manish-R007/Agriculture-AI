"""
AgriConnect AI - Agricultural Equipment Marketplace Routes
Create, browse, search, upload images, and manage real equipment listings in MongoDB.
"""

import re
from datetime import datetime, timezone
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from pydantic import BaseModel, Field
from beanie import PydanticObjectId

from app.core.security import get_current_user
from app.models.equipment import Equipment
from app.models.user import User
from app.utils.file_upload import save_uploaded_image

router = APIRouter()


class EquipmentCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = Field(None, max_length=2000)
    category: str = Field(..., pattern="^(tractor|harvester|irrigation|sprayer|tools|other)$")
    brand: Optional[str] = Field(None, max_length=100)
    condition: str = Field(default="used", pattern="^(new|used|refurbished)$")
    price: float = Field(..., gt=0)
    negotiable: bool = True
    location: Optional[str] = Field(None, max_length=250)
    contact_phone: Optional[str] = Field(None, max_length=20)


class EquipmentResponse(BaseModel):
    id: str
    seller_id: str
    seller_name: str
    name: str
    description: Optional[str] = None
    category: str
    brand: Optional[str] = None
    condition: str
    price: float
    negotiable: bool
    images: List[str] = Field(default_factory=list)
    location: Optional[str] = None
    contact_phone: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime


def serialize_equipment(e: Equipment) -> EquipmentResponse:
    return EquipmentResponse(
        id=str(e.id),
        seller_id=e.seller_id,
        seller_name=e.seller_name,
        name=e.name,
        description=e.description,
        category=e.category,
        brand=e.brand,
        condition=e.condition,
        price=e.price,
        negotiable=e.negotiable,
        images=e.images or [],
        location=e.location,
        contact_phone=e.contact_phone,
        status=e.status,
        created_at=e.created_at,
        updated_at=e.updated_at,
    )


@router.post("/", response_model=EquipmentResponse, status_code=status.HTTP_201_CREATED)
async def create_equipment_listing(
    payload: EquipmentCreateRequest,
    current_user: User = Depends(get_current_user),
):
    """Create a real agricultural equipment listing."""
    now = datetime.now(timezone.utc)
    eq = Equipment(
        seller_id=str(current_user.id),
        seller_name=current_user.business_name or current_user.full_name,
        name=payload.name.strip(),
        description=payload.description,
        category=payload.category,
        brand=payload.brand,
        condition=payload.condition,
        price=payload.price,
        negotiable=payload.negotiable,
        location=payload.location or current_user.district or current_user.farm_address,
        contact_phone=payload.contact_phone or current_user.phone,
        status="available",
        created_at=now,
        updated_at=now,
    )
    await eq.insert()
    return serialize_equipment(eq)


@router.post("/{equipment_id}/images", response_model=EquipmentResponse)
async def upload_equipment_images(
    equipment_id: str,
    files: List[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
):
    """Upload images for an equipment listing owned by the current user."""
    try:
        eq = await Equipment.get(PydanticObjectId(equipment_id))
    except Exception:
        eq = None
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment listing not found.")
    if eq.seller_id != str(current_user.id) and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Unauthorized.")

    urls = []
    for f in files[:5]:
        urls.append(await save_uploaded_image(f, "equipment"))
    eq.images = (eq.images or []) + urls
    eq.updated_at = datetime.now(timezone.utc)
    await eq.save()
    return serialize_equipment(eq)


@router.get("/", response_model=List[EquipmentResponse])
async def list_equipment(
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    condition: Optional[str] = Query(None),
    max_price: Optional[float] = Query(None, ge=0),
):
    """Browse agricultural equipment listings from MongoDB."""
    query = {"status": "available"}
    if category and category != "all":
        query["category"] = category
    if condition and condition != "all":
        query["condition"] = condition
    if max_price is not None:
        query["price"] = {"$lte": max_price}
    if search:
        regex = {"$regex": re.escape(search.strip()), "$options": "i"}
        query["$or"] = [
            {"name": regex},
            {"brand": regex},
            {"description": regex},
            {"location": regex},
        ]
    items = await Equipment.find(query).sort("-created_at").to_list()
    return [serialize_equipment(e) for e in items]


@router.delete("/{equipment_id}")
async def delete_equipment(
    equipment_id: str,
    current_user: User = Depends(get_current_user),
):
    """Remove an equipment listing (owner or admin)."""
    try:
        eq = await Equipment.get(PydanticObjectId(equipment_id))
    except Exception:
        eq = None
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment listing not found.")
    if eq.seller_id != str(current_user.id) and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Unauthorized.")
    await eq.delete()
    return {"success": True, "message": "Equipment listing removed."}

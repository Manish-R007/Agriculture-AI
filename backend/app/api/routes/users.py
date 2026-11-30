"""
AgriConnect AI - User Profile Routes
Profile viewing, editing, avatar upload, password change, and public user lookup.
"""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from beanie import PydanticObjectId

from app.models.user import User
from app.schemas.auth import ChangePasswordRequest
from app.schemas.user import (
    UserResponse,
    PublicUserResponse,
    UserProfileUpdateRequest,
)
from app.core.security import get_current_user, hash_password, verify_password
from app.services.auth_service import serialize_user, serialize_public_user
from app.utils.file_upload import save_uploaded_image

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def get_my_profile(current_user: User = Depends(get_current_user)):
    """Get the authenticated user's full profile."""
    return serialize_user(current_user)


@router.put("/me", response_model=UserResponse)
async def update_my_profile(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
):
    """Update the authenticated user's profile fields."""
    update_data = payload.model_dump(exclude_unset=True)

    if "farm_location" in update_data and update_data["farm_location"] is not None:
        loc = update_data["farm_location"]
        if hasattr(loc, "model_dump"):
            update_data["farm_location"] = loc.model_dump()

    for field, value in update_data.items():
        setattr(current_user, field, value)

    current_user.updated_at = datetime.now(timezone.utc)
    await current_user.save()
    return serialize_user(current_user)


@router.post("/me/avatar", response_model=UserResponse)
async def upload_profile_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """Upload or update the user's profile image."""
    image_url = await save_uploaded_image(file, "profiles")
    current_user.profile_image = image_url
    current_user.updated_at = datetime.now(timezone.utc)
    await current_user.save()
    return serialize_user(current_user)


@router.put("/me/password")
async def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
):
    """Change the authenticated user's password."""
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    current_user.password_hash = hash_password(payload.new_password)
    current_user.updated_at = datetime.now(timezone.utc)
    await current_user.save()
    return {"success": True, "message": "Password updated successfully."}


@router.get("/{user_id}/public", response_model=PublicUserResponse)
async def get_public_user_profile(
    user_id: str,
    current_user: User = Depends(get_current_user),
):
    """Get public marketplace profile details for a farmer or buyer."""
    try:
        user = await User.get(PydanticObjectId(user_id))
    except Exception:
        user = None

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    return serialize_public_user(user)

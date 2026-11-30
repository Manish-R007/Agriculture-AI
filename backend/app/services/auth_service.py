"""
AgriConnect AI - Authentication & User Serialization Service
"""

from app.models.user import User
from app.schemas.user import UserResponse, PublicUserResponse, TokenResponse
from app.core.security import create_access_token, create_refresh_token


def serialize_user(user: User) -> UserResponse:
    """Convert a User Beanie document into a safe UserResponse."""
    return UserResponse(
        id=str(user.id),
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        role=user.role,
        is_active=user.is_active,
        is_verified=user.is_verified,
        preferred_language=user.preferred_language,
        profile_image=user.profile_image,
        created_at=user.created_at,
        updated_at=user.updated_at,
        farm_address=user.farm_address,
        farm_location=user.farm_location,
        farm_size=user.farm_size,
        crops_grown=user.crops_grown or [],
        farming_experience_years=user.farming_experience_years,
        district=user.district,
        state=user.state,
        business_name=user.business_name,
        business_type=user.business_type,
        business_address=user.business_address,
        gst_number=user.gst_number,
    )


def serialize_public_user(user: User) -> PublicUserResponse:
    """Convert a User document into a limited public profile."""
    return PublicUserResponse(
        id=str(user.id),
        full_name=user.full_name,
        role=user.role,
        profile_image=user.profile_image,
        district=user.district,
        state=user.state,
        farm_size=user.farm_size,
        crops_grown=user.crops_grown or [],
        farming_experience_years=user.farming_experience_years,
        business_name=user.business_name,
        business_type=user.business_type,
        created_at=user.created_at,
    )


def issue_tokens_for_user(user: User) -> TokenResponse:
    """Generate JWT access & refresh tokens for an authenticated user."""
    token_data = {"sub": str(user.id), "role": user.role, "email": user.email}
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        user=serialize_user(user),
    )

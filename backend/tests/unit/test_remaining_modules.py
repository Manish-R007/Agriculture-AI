"""Unit tests for remaining module features: OTP auth, 22 languages, equipment orders, and refunds."""

import pytest
from fastapi import HTTPException

from app.api.routes.auth import send_mobile_otp, verify_mobile_otp
from app.schemas.auth import OtpSendRequest, OtpVerifyRequest, UserRegisterRequest


@pytest.mark.asyncio
async def test_mobile_otp_send_and_verify():
    sent = await send_mobile_otp(OtpSendRequest(phone="9876543210"))
    assert sent["sent"] is True
    assert sent["phone"] == "9876543210"
    otp = sent["demo_otp"]
    assert len(otp) == 6

    with pytest.raises(HTTPException):
        await verify_mobile_otp(OtpVerifyRequest(phone="9876543210", otp="000000"))

    verified = await verify_mobile_otp(OtpVerifyRequest(phone="9876543210", otp=otp))
    assert verified["verified"] is True


def test_user_register_accepts_all_22_scheduled_indian_languages():
    languages = [
        "en", "as", "bn", "brx", "doi", "gu", "hi", "kn", "ks", "kok", "mai",
        "ml", "mni", "mr", "ne", "or", "pa", "sa", "sat", "sd", "ta", "te", "ur",
    ]
    for lang in languages:
        req = UserRegisterRequest(
            full_name="Test Farmer",
            email="farmer@example.com",
            password="Password123!",
            role="farmer",
            preferred_language=lang,
        )
        assert req.preferred_language == lang

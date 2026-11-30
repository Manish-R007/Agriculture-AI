"""
AgriConnect AI - Phase 3 Authentication & User Role Integration Tests
Tests registration, login, token refresh, role protection, and profile updates.
Cleans up all created test records from MongoDB after each test run.
"""

import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from asgi_lifespan import LifespanManager

from app.main import app
from app.models.user import User
from app.models.wallet import Wallet
from app.models.reward import RewardPoints


async def _cleanup_user_by_email(email: str):
    user = await User.find_one(User.email == email)
    if user:
        uid = str(user.id)
        await Wallet.find(Wallet.user_id == uid).delete()
        await RewardPoints.find(RewardPoints.user_id == uid).delete()
        await user.delete()


@pytest.mark.asyncio
async def test_farmer_registration_login_refresh_and_profile():
    unique_email = f"farmer_{uuid.uuid4().hex[:8]}@example.com"
    async with LifespanManager(app):
        try:
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                # 1. Register Farmer (free)
                reg_resp = await client.post(
                    "/api/auth/register",
                    json={
                        "full_name": "Test Farmer",
                        "email": unique_email,
                        "phone": "9876543210",
                        "password": "StrongPassword123!",
                        "role": "farmer",
                        "preferred_language": "kn",
                        "district": "Shivamogga",
                        "state": "Karnataka",
                        "crops_grown": ["Rice", "Arecanut"],
                    },
                )
                assert reg_resp.status_code == 201, reg_resp.text
                reg_data = reg_resp.json()
                assert reg_data["user"]["email"] == unique_email
                assert reg_data["user"]["role"] == "farmer"
                assert reg_data["user"]["preferred_language"] == "kn"
                access_token = reg_data["access_token"]
                refresh_token = reg_data["refresh_token"]

                # Verify RewardPoints initialized at 0
                reward_doc = await RewardPoints.find_one(
                    RewardPoints.user_id == reg_data["user"]["id"]
                )
                assert reward_doc is not None
                assert reward_doc.total_points == 0
                assert reward_doc.current_level == "Bronze"

                # 2. Duplicate registration blocked
                dup_resp = await client.post(
                    "/api/auth/register",
                    json={
                        "full_name": "Test Farmer 2",
                        "email": unique_email,
                        "password": "StrongPassword123!",
                        "role": "farmer",
                    },
                )
                assert dup_resp.status_code == 400

                # 3. Login with wrong password fails
                bad_login = await client.post(
                    "/api/auth/login",
                    json={"email": unique_email, "password": "WrongPassword!"},
                )
                assert bad_login.status_code == 401

                # 4. Login with valid credentials
                login_resp = await client.post(
                    "/api/auth/login",
                    json={"email": unique_email, "password": "StrongPassword123!"},
                )
                assert login_resp.status_code == 200
                assert login_resp.json()["user"]["email"] == unique_email

                # 5. Access /api/auth/me with access token
                me_resp = await client.get(
                    "/api/auth/me",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                assert me_resp.status_code == 200
                assert me_resp.json()["district"] == "Shivamogga"

                # 6. Refresh token cannot be used directly as access token
                bad_me = await client.get(
                    "/api/auth/me",
                    headers={"Authorization": f"Bearer {refresh_token}"},
                )
                assert bad_me.status_code == 401

                # 7. Exchange refresh token for new tokens
                ref_resp = await client.post(
                    "/api/auth/refresh",
                    json={"refresh_token": refresh_token},
                )
                assert ref_resp.status_code == 200
                new_access = ref_resp.json()["access_token"]

                # 8. Update profile including farm_location coordinates
                upd_resp = await client.put(
                    "/api/users/me",
                    headers={"Authorization": f"Bearer {new_access}"},
                    json={
                        "farm_size": "5 Acres",
                        "farm_location": {"lat": 13.9299, "lng": 75.5681},
                    },
                )
                assert upd_resp.status_code == 200
                assert upd_resp.json()["farm_size"] == "5 Acres"
                assert upd_resp.json()["farm_location"]["lat"] == 13.9299

                # 9. Change password & verify new password works
                pw_resp = await client.put(
                    "/api/users/me/password",
                    headers={"Authorization": f"Bearer {new_access}"},
                    json={
                        "current_password": "StrongPassword123!",
                        "new_password": "NewStrongPassword456!",
                    },
                )
                assert pw_resp.status_code == 200

                new_login = await client.post(
                    "/api/auth/login",
                    json={"email": unique_email, "password": "NewStrongPassword456!"},
                )
                assert new_login.status_code == 200
        finally:
            await _cleanup_user_by_email(unique_email)


@pytest.mark.asyncio
async def test_buyer_registration_and_admin_self_register_blocked():
    buyer_email = f"buyer_{uuid.uuid4().hex[:8]}@example.com"
    admin_email = f"admin_{uuid.uuid4().hex[:8]}@example.com"
    async with LifespanManager(app):
        try:
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                # 1. Public admin registration rejected by validation (422)
                admin_reg = await client.post(
                    "/api/auth/register",
                    json={
                        "full_name": "Fake Admin",
                        "email": admin_email,
                        "password": "StrongPassword123!",
                        "role": "admin",
                    },
                )
                assert admin_reg.status_code == 422

                # 2. Buyer registration creates empty wallet (0.0 INR)
                buyer_reg = await client.post(
                    "/api/auth/register",
                    json={
                        "full_name": "Test Buyer",
                        "email": buyer_email,
                        "password": "StrongPassword123!",
                        "role": "buyer",
                        "business_name": "Agro Traders",
                        "business_type": "wholesaler",
                    },
                )
                assert buyer_reg.status_code == 201
                buyer_data = buyer_reg.json()
                assert buyer_data["user"]["role"] == "buyer"

                wallet_doc = await Wallet.find_one(
                    Wallet.user_id == buyer_data["user"]["id"]
                )
                assert wallet_doc is not None
                assert wallet_doc.balance == 0.0
        finally:
            await _cleanup_user_by_email(buyer_email)
            await _cleanup_user_by_email(admin_email)

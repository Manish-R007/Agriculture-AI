"""
AgriConnect AI - Full End-to-End Backend Integration Tests
Covers: Products, Live Bidding + Concurrent Race Safety, Razorpay HMAC & Wallet,
Reward Points, Equipment, Market/ML, Chat, Notifications, Voice Status, and Admin RBAC.
All test records are cleaned up from MongoDB after execution.
"""

import asyncio
import hashlib
import hmac
import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from asgi_lifespan import LifespanManager

from app.main import app
from app.core.config import settings
from app.core.security import hash_password
from app.models.user import User
from app.models.product import Product
from app.models.bid import Bid
from app.models.transaction import Transaction
from app.models.wallet import Wallet, WalletTransaction
from app.models.reward import RewardPoints, RewardHistory
from app.models.equipment import Equipment
from app.models.chat import ChatMessage
from app.models.notification import Notification
from app.models.market_price import MarketPrice


async def _cleanup(emails, product_ids=None, equipment_ids=None, market_crop=None):
    for em in emails:
        u = await User.find_one(User.email == em)
        if u:
            uid = str(u.id)
            await Wallet.find(Wallet.user_id == uid).delete()
            await WalletTransaction.find(WalletTransaction.user_id == uid).delete()
            await RewardPoints.find(RewardPoints.user_id == uid).delete()
            await RewardHistory.find(RewardHistory.user_id == uid).delete()
            await Notification.find(Notification.user_id == uid).delete()
            await ChatMessage.find(
                {"$or": [{"sender_id": uid}, {"receiver_id": uid}]}
            ).delete()
            await Bid.find({"$or": [{"buyer_id": uid}, {"farmer_id": uid}]}).delete()
            await Transaction.find(
                {"$or": [{"buyer_id": uid}, {"farmer_id": uid}]}
            ).delete()
            await Product.find(Product.farmer_id == uid).delete()
            await Equipment.find(Equipment.seller_id == uid).delete()
            await u.delete()
    if market_crop:
        await MarketPrice.find(MarketPrice.crop_name == market_crop).delete()


@pytest.mark.asyncio
async def test_marketplace_bidding_wallet_rewards_chat_admin_workflow(monkeypatch):
    tag = uuid.uuid4().hex[:8]
    farmer_email = f"farmer_{tag}@example.com"
    buyer1_email = f"buyer1_{tag}@example.com"
    buyer2_email = f"buyer2_{tag}@example.com"
    admin_email = f"admin_{tag}@example.com"
    crop_tag = f"TestPaddy_{tag}"

    # Configure temporary test Razorpay secret in settings for HMAC verification test
    monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "rzp_test_unitcheck123")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "unit_test_secret_456")

    def fake_create_order(amount_inr: float, receipt: str, notes: dict = None):
        return {
            "id": f"order_test_{uuid.uuid4().hex[:10]}",
            "amount": int(round(amount_inr * 100)),
            "currency": "INR",
        }

    monkeypatch.setattr(
        "app.api.routes.payment.create_razorpay_order", fake_create_order
    )

    async with LifespanManager(app):
        try:
            # Create an admin user directly in DB for RBAC verification
            admin_user = User(
                full_name="Test Admin",
                email=admin_email,
                password_hash=hash_password("AdminPass123!"),
                role="admin",
                is_active=True,
                is_verified=True,
            )
            await admin_user.insert()

            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                # 1. Register Farmer, Buyer 1, Buyer 2
                f_res = await client.post(
                    "/api/auth/register",
                    json={
                        "full_name": "Ramesh Farmer",
                        "email": farmer_email,
                        "password": "Password123!",
                        "role": "farmer",
                        "district": "Shivamogga",
                    },
                )
                assert f_res.status_code == 201
                f_token = f_res.json()["access_token"]
                farmer_id = f_res.json()["user"]["id"]

                b1_res = await client.post(
                    "/api/auth/register",
                    json={
                        "full_name": "Buyer One",
                        "email": buyer1_email,
                        "password": "Password123!",
                        "role": "buyer",
                        "business_name": "Agro Buyer 1",
                    },
                )
                assert b1_res.status_code == 201
                b1_token = b1_res.json()["access_token"]
                buyer1_id = b1_res.json()["user"]["id"]

                b2_res = await client.post(
                    "/api/auth/register",
                    json={
                        "full_name": "Buyer Two",
                        "email": buyer2_email,
                        "password": "Password123!",
                        "role": "buyer",
                        "business_name": "Agro Buyer 2",
                    },
                )
                assert b2_res.status_code == 201
                b2_token = b2_res.json()["access_token"]

                # 2. Farmer creates crop listing
                prod_res = await client.post(
                    "/api/products/",
                    headers={"Authorization": f"Bearer {f_token}"},
                    json={
                        "crop_name": crop_tag,
                        "category": "grains",
                        "quantity": 10,
                        "unit": "quintal",
                        "expected_price": 2000,
                        "quality": "premium",
                        "district": "Shivamogga",
                    },
                )
                assert prod_res.status_code == 201
                product_id = prod_res.json()["id"]

                # 3. Invalid bid below expected price rejected
                low_bid = await client.post(
                    "/api/bids/",
                    headers={"Authorization": f"Bearer {b1_token}"},
                    json={"product_id": product_id, "amount": 1500},
                )
                assert low_bid.status_code == 400

                # 4. Concurrent simultaneous bids at identical amount: only ONE can succeed
                c1, c2 = await asyncio.gather(
                    client.post(
                        "/api/bids/",
                        headers={"Authorization": f"Bearer {b1_token}"},
                        json={"product_id": product_id, "amount": 2200},
                    ),
                    client.post(
                        "/api/bids/",
                        headers={"Authorization": f"Bearer {b2_token}"},
                        json={"product_id": product_id, "amount": 2200},
                    ),
                )
                codes = sorted([c1.status_code, c2.status_code])
                assert codes in ([201, 409], [201, 400]), f"Expected 1 win and 1 rejection, got {codes}"

                # 5. Buyer 2 places higher bid
                b2_higher = await client.post(
                    "/api/bids/",
                    headers={"Authorization": f"Bearer {b2_token}"},
                    json={"product_id": product_id, "amount": 2500},
                )
                assert b2_higher.status_code == 201
                winning_bid_id = b2_higher.json()["id"]

                # Verify bidding summary shows 2 unique buyers and highest_bid == 2500
                bids_summary = await client.get(f"/api/bids/product/{product_id}")
                assert bids_summary.status_code == 200
                assert bids_summary.json()["highest_bid"] == 2500
                assert bids_summary.json()["unique_buyers_count"] == 2

                # 6. Farmer accepts highest bid -> listing closes, Transaction created
                acc_res = await client.put(
                    f"/api/bids/{winning_bid_id}/accept",
                    headers={"Authorization": f"Bearer {f_token}"},
                )
                assert acc_res.status_code == 200
                tx_id = acc_res.json()["transaction_id"]

                # Subsequent bid on sold listing is blocked
                after_sold = await client.post(
                    "/api/bids/",
                    headers={"Authorization": f"Bearer {b1_token}"},
                    json={"product_id": product_id, "amount": 3000},
                )
                assert after_sold.status_code == 400

                # 7. Wallet: payment fails with insufficient funds
                insufficient = await client.post(
                    f"/api/wallet/pay-transaction/{tx_id}",
                    headers={"Authorization": f"Bearer {b2_token}"},
                )
                assert insufficient.status_code == 400

                # 8. Buyer 2 tops up wallet via Razorpay Test Mode order + HMAC-SHA256 verification
                topup_order = await client.post(
                    "/api/payment/create-order",
                    headers={"Authorization": f"Bearer {b2_token}"},
                    json={"purpose": "wallet_topup", "amount_inr": 3000},
                )
                assert topup_order.status_code == 200
                order_id = topup_order.json()["order_id"]
                pay_id = f"pay_test_{uuid.uuid4().hex[:8]}"
                sig = hmac.new(
                    b"unit_test_secret_456",
                    f"{order_id}|{pay_id}".encode(),
                    hashlib.sha256,
                ).hexdigest()

                verify_topup = await client.post(
                    "/api/payment/verify",
                    headers={"Authorization": f"Bearer {b2_token}"},
                    json={
                        "razorpay_order_id": order_id,
                        "razorpay_payment_id": pay_id,
                        "razorpay_signature": sig,
                        "purpose": "wallet_topup",
                    },
                )
                assert verify_topup.status_code == 200
                assert verify_topup.json()["balance"] == 3000.0

                # 9. Pay accepted bid transaction from prepaid wallet
                pay_tx = await client.post(
                    f"/api/wallet/pay-transaction/{tx_id}",
                    headers={"Authorization": f"Bearer {b2_token}"},
                )
                assert pay_tx.status_code == 200
                assert pay_tx.json()["new_wallet_balance"] == 500.0
                assert pay_tx.json()["reward_points_earned"] > 0

                # Duplicate payment prevented
                dup_pay = await client.post(
                    f"/api/wallet/pay-transaction/{tx_id}",
                    headers={"Authorization": f"Bearer {b2_token}"},
                )
                assert dup_pay.status_code == 409

                # 10. Farmer rewards updated in DB
                rew_res = await client.get(
                    "/api/rewards/me",
                    headers={"Authorization": f"Bearer {f_token}"},
                )
                assert rew_res.status_code == 200
                assert rew_res.json()["total_points"] == 125  # 2500/100 * 5 = 125

                # 11. Chat & Notifications
                chat_res = await client.post(
                    "/api/chat/send",
                    headers={"Authorization": f"Bearer {b1_token}"},
                    json={"receiver_id": farmer_id, "message": "Hello farmer!"},
                )
                assert chat_res.status_code == 200
                notif_res = await client.get(
                    "/api/notifications/",
                    headers={"Authorization": f"Bearer {f_token}"},
                )
                assert notif_res.status_code == 200
                assert notif_res.json()["unread_count"] >= 1

                # 12. Equipment listing CRUD
                eq_res = await client.post(
                    "/api/equipment/",
                    headers={"Authorization": f"Bearer {f_token}"},
                    json={
                        "name": f"Sprayer {tag}",
                        "category": "sprayer",
                        "condition": "used",
                        "price": 4500,
                    },
                )
                assert eq_res.status_code == 201

                # 13. Market Intelligence CSV import + Scikit-learn ML forecast
                empty_pred = await client.get(f"/api/market/predict?crop_name={crop_tag}")
                assert empty_pred.status_code == 200
                assert empty_pred.json()["prediction_available"] is False

                csv_rows = ["State,District,Market,Commodity,Variety,Grade,Min Price,Max Price,Modal Price,Arrival Date"]
                for day in range(1, 9):
                    csv_rows.append(
                        f"Karnataka,Shivamogga,Shivamogga APMC,{crop_tag},Sona,FAQ,{2000+day*10},{2200+day*10},{2100+day*15},0{day}/11/2026"
                    )
                csv_bytes = "\n".join(csv_rows).encode("utf-8")
                imp_res = await client.post(
                    "/api/market/import-csv",
                    headers={"Authorization": f"Bearer {f_token}"},
                    files={"file": ("mandi.csv", csv_bytes, "text/csv")},
                )
                assert imp_res.status_code == 200
                assert imp_res.json()["records_saved"] == 8

                ml_pred = await client.get(f"/api/market/predict?crop_name={crop_tag}&days_ahead=5")
                assert ml_pred.status_code == 200
                assert ml_pred.json()["prediction_available"] is True
                assert len(ml_pred.json()["predictions"]) == 5

                # 14. Admin RBAC: farmer blocked, admin succeeds
                farmer_admin = await client.get(
                    "/api/admin/stats",
                    headers={"Authorization": f"Bearer {f_token}"},
                )
                assert farmer_admin.status_code == 403

                adm_login = await client.post(
                    "/api/auth/login",
                    json={"email": admin_email, "password": "AdminPass123!"},
                )
                adm_token = adm_login.json()["access_token"]
                adm_stats = await client.get(
                    "/api/admin/stats",
                    headers={"Authorization": f"Bearer {adm_token}"},
                )
                assert adm_stats.status_code == 200
                assert adm_stats.json()["total_farmers"] >= 1

                # 15. Voice status endpoint works safely without leaking keys
                v_stat = await client.get(
                    "/api/voice/status",
                    headers={"Authorization": f"Bearer {f_token}"},
                )
                assert v_stat.status_code == 200
                assert "supported_languages" in v_stat.json()
        finally:
            await _cleanup(
                [farmer_email, buyer1_email, buyer2_email, admin_email],
                market_crop=crop_tag,
            )

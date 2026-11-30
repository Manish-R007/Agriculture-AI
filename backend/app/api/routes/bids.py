"""
AgriConnect AI - Real-Time Live Bidding Routes
Atomic MongoDB concurrency protection, validation, acceptance, and WebSocket broadcasts.
"""

from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from beanie import PydanticObjectId
from pymongo import ReturnDocument

from app.models.bid import Bid
from app.models.product import Product
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.bid import BidPlaceRequest, BidResponse, ProductBidsSummaryResponse
from app.core.security import get_current_user, get_current_buyer, get_current_farmer
from app.core.websocket_manager import manager
from app.services.notification_service import create_and_send_notification
from app.api.routes.products import serialize_product

router = APIRouter()


def serialize_bid(
    b: Bid,
    crop_name: str = None,
    product_status: str = None,
    transaction_id: str = None,
    transaction_status: str = None,
) -> BidResponse:
    return BidResponse(
        id=str(b.id),
        product_id=b.product_id,
        buyer_id=b.buyer_id,
        buyer_name=b.buyer_name,
        farmer_id=b.farmer_id,
        amount=b.amount,
        message=b.message,
        status=b.status,
        is_highest=b.is_highest,
        created_at=b.created_at,
        updated_at=b.updated_at,
        crop_name=crop_name,
        product_status=product_status,
        transaction_id=transaction_id,
        transaction_status=transaction_status,
    )


async def _get_unique_buyers_count(product_id: str) -> int:
    bids = await Bid.find(Bid.product_id == product_id).to_list()
    return len({b.buyer_id for b in bids})


@router.post("/", response_model=BidResponse, status_code=status.HTTP_201_CREATED)
async def place_bid(
    payload: BidPlaceRequest,
    current_buyer: User = Depends(get_current_buyer),
):
    """
    Place or increase a live bid on a crop listing (Buyer only).
    Uses atomic MongoDB conditional update so simultaneous bids cannot corrupt listing state.
    """
    try:
        prod_oid = PydanticObjectId(payload.product_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid product ID.")

    product = await Product.get(prod_oid)
    if not product:
        raise HTTPException(status_code=404, detail="Crop listing not found.")
    if product.status not in ("active", "bidding"):
        raise HTTPException(
            status_code=400,
            detail=f"Bidding is closed for this listing (status: {product.status}).",
        )
    if product.farmer_id == str(current_buyer.id):
        raise HTTPException(status_code=403, detail="You cannot bid on your own listing.")

    min_required = (
        product.highest_bid if product.highest_bid > 0 else product.expected_price
    )
    if product.highest_bid == 0 and payload.amount < product.expected_price:
        raise HTTPException(
            status_code=400,
            detail=f"Minimum acceptable bid is ₹{product.expected_price:.2f}.",
        )
    if product.highest_bid > 0 and payload.amount <= product.highest_bid:
        raise HTTPException(
            status_code=400,
            detail=f"Your bid must exceed the current highest bid of ₹{product.highest_bid:.2f}.",
        )

    # Find previous highest bid (to notify outbid buyer after atomic win)
    prev_highest = await Bid.find_one(
        Bid.product_id == payload.product_id,
        Bid.is_highest == True,
    )
    if prev_highest and prev_highest.buyer_id == str(current_buyer.id) and prev_highest.amount == payload.amount:
        raise HTTPException(
            status_code=400,
            detail="You already hold the highest bid at this exact amount.",
        )

    now = datetime.now(timezone.utc)

    # Atomic compare-and-set update on Product to guard against race conditions
    motor_col = Product.get_motor_collection()
    updated_doc = await motor_col.find_one_and_update(
        {
            "_id": prod_oid,
            "status": {"$in": ["active", "bidding"]},
            "highest_bid": {"$lt": payload.amount},
        },
        {
            "$set": {
                "highest_bid": payload.amount,
                "status": "bidding",
                "updated_at": now,
            },
            "$inc": {"total_bids": 1},
        },
        return_document=ReturnDocument.AFTER,
    )

    if not updated_doc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A higher or equal bid was just placed or bidding closed. Refresh and try a higher amount.",
        )

    # Demote previous highest bid(s)
    await Bid.find(
        Bid.product_id == payload.product_id,
        Bid.is_highest == True,
    ).update({"$set": {"is_highest": False, "status": "outbid", "updated_at": now}})

    new_bid = Bid(
        product_id=payload.product_id,
        buyer_id=str(current_buyer.id),
        buyer_name=current_buyer.business_name or current_buyer.full_name,
        farmer_id=product.farmer_id,
        amount=payload.amount,
        message=payload.message,
        status="pending",
        is_highest=True,
        created_at=now,
        updated_at=now,
    )
    await new_bid.insert()

    unique_buyers = await _get_unique_buyers_count(payload.product_id)
    bid_resp = serialize_bid(new_bid, crop_name=product.crop_name, product_status="bidding")

    # Broadcast to live bidding room
    await manager.broadcast_to_bidding_room(
        payload.product_id,
        {
            "type": "new_bid",
            "product_id": payload.product_id,
            "highest_bid": payload.amount,
            "total_bids": updated_doc.get("total_bids", 1),
            "unique_buyers_count": unique_buyers,
            "bid": bid_resp.model_dump(mode="json"),
        },
    )

    # Broadcast marketplace listing update
    refreshed_product = await Product.get(prod_oid)
    if refreshed_product:
        await manager.broadcast_to_all(
            {
                "type": "listing_updated",
                "product": serialize_product(refreshed_product).model_dump(mode="json"),
            }
        )

    # Notify Farmer in real time
    await create_and_send_notification(
        user_id=product.farmer_id,
        title=f"New Bid on {product.crop_name}",
        message=f"{new_bid.buyer_name} placed a bid of ₹{payload.amount:,.2f} on {product.crop_name}.",
        notif_type="bid_received",
        reference_id=payload.product_id,
        reference_type="product",
    )

    # Notify outbid buyer (if different)
    if prev_highest and prev_highest.buyer_id != str(current_buyer.id):
        await create_and_send_notification(
            user_id=prev_highest.buyer_id,
            title=f"Outbid on {product.crop_name}",
            message=f"Your bid of ₹{prev_highest.amount:,.2f} on {product.crop_name} was outbid (new highest: ₹{payload.amount:,.2f}).",
            notif_type="bid_outbid",
            reference_id=payload.product_id,
            reference_type="product",
        )

    return bid_resp


@router.get("/product/{product_id}", response_model=ProductBidsSummaryResponse)
async def get_product_bids(product_id: str):
    """Get bidding history and live summary for a crop listing."""
    try:
        product = await Product.get(PydanticObjectId(product_id))
    except Exception:
        product = None

    if not product:
        raise HTTPException(status_code=404, detail="Listing not found.")

    bids = (
        await Bid.find(Bid.product_id == product_id)
        .sort([("amount", -1), ("created_at", -1)])
        .to_list()
    )
    unique_buyers = len({b.buyer_id for b in bids})
    return ProductBidsSummaryResponse(
        product_id=product_id,
        highest_bid=product.highest_bid,
        expected_price=product.expected_price,
        total_bids=product.total_bids,
        unique_buyers_count=unique_buyers,
        product_status=product.status,
        bids=[serialize_bid(b, crop_name=product.crop_name, product_status=product.status) for b in bids],
    )


@router.get("/my-bids", response_model=List[BidResponse])
async def get_my_bids(current_buyer: User = Depends(get_current_buyer)):
    """Get all bids placed by the logged-in buyer, enriched with listing & transaction state."""
    bids = (
        await Bid.find(Bid.buyer_id == str(current_buyer.id))
        .sort("-created_at")
        .to_list()
    )
    results = []
    for b in bids:
        product = None
        try:
            product = await Product.get(PydanticObjectId(b.product_id))
        except Exception:
            pass
        tx = await Transaction.find_one(Transaction.bid_id == str(b.id))
        results.append(
            serialize_bid(
                b,
                crop_name=product.crop_name if product else None,
                product_status=product.status if product else None,
                transaction_id=str(tx.id) if tx else None,
                transaction_status=tx.status if tx else None,
            )
        )
    return results


@router.get("/farmer/incoming", response_model=List[BidResponse])
async def get_farmer_incoming_bids(current_farmer: User = Depends(get_current_farmer)):
    """Get all bids received across the logged-in farmer's listings."""
    bids = (
        await Bid.find(Bid.farmer_id == str(current_farmer.id))
        .sort("-created_at")
        .to_list()
    )
    results = []
    product_cache = {}
    for b in bids:
        if b.product_id not in product_cache:
            try:
                product_cache[b.product_id] = await Product.get(PydanticObjectId(b.product_id))
            except Exception:
                product_cache[b.product_id] = None
        prod = product_cache[b.product_id]
        results.append(
            serialize_bid(
                b,
                crop_name=prod.crop_name if prod else None,
                product_status=prod.status if prod else None,
            )
        )
    return results


@router.put("/{bid_id}/accept")
async def accept_bid(
    bid_id: str,
    current_farmer: User = Depends(get_current_farmer),
):
    """
    Farmer accepts a bid -> closes listing atomically, rejects competing bids,
    creates a pending Transaction for Razorpay/wallet settlement, and notifies buyers.
    """
    try:
        bid_oid = PydanticObjectId(bid_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid bid ID.")

    bid = await Bid.get(bid_oid)
    if not bid:
        raise HTTPException(status_code=404, detail="Bid not found.")
    if bid.farmer_id != str(current_farmer.id):
        raise HTTPException(status_code=403, detail="You can only accept bids on your own listings.")
    if bid.status == "rejected":
        raise HTTPException(status_code=400, detail="Cannot accept an already rejected bid.")

    prod_oid = PydanticObjectId(bid.product_id)
    now = datetime.now(timezone.utc)

    # Atomically close the listing so no concurrent acceptance or new bid can race
    motor_col = Product.get_motor_collection()
    closed_product = await motor_col.find_one_and_update(
        {
            "_id": prod_oid,
            "status": {"$in": ["active", "bidding"]},
        },
        {
            "$set": {
                "status": "sold",
                "accepted_bid_id": str(bid.id),
                "winning_buyer_id": bid.buyer_id,
                "highest_bid": bid.amount,
                "updated_at": now,
            }
        },
        return_document=ReturnDocument.AFTER,
    )

    if not closed_product:
        raise HTTPException(
            status_code=409,
            detail="Listing is already sold or closed.",
        )

    # Mark winning bid accepted
    bid.status = "accepted"
    bid.is_highest = True
    bid.updated_at = now
    await bid.save()

    # Reject all other bids on this product and collect affected buyer IDs
    other_bids = await Bid.find(
        Bid.product_id == bid.product_id,
        Bid.id != bid.id,
        Bid.status != "rejected",
    ).to_list()
    rejected_buyer_ids = set()
    for ob in other_bids:
        ob.status = "rejected"
        ob.is_highest = False
        ob.updated_at = now
        await ob.save()
        if ob.buyer_id != bid.buyer_id:
            rejected_buyer_ids.add(ob.buyer_id)

    # Create pending Transaction for buyer checkout
    tx = Transaction(
        product_id=bid.product_id,
        bid_id=str(bid.id),
        farmer_id=bid.farmer_id,
        buyer_id=bid.buyer_id,
        crop_name=closed_product["crop_name"],
        quantity=closed_product["quantity"],
        unit=closed_product["unit"],
        amount=bid.amount,
        status="pending",
        created_at=now,
    )
    await tx.insert()

    # Notify winning buyer
    await create_and_send_notification(
        user_id=bid.buyer_id,
        title=f"Bid Accepted: {closed_product['crop_name']}",
        message=f"Your bid of ₹{bid.amount:,.2f} was accepted! Complete payment to finalize the purchase.",
        notif_type="bid_accepted",
        reference_id=str(tx.id),
        reference_type="transaction",
    )

    # Notify rejected buyers
    for r_buyer_id in rejected_buyer_ids:
        await create_and_send_notification(
            user_id=r_buyer_id,
            title=f"Bidding Closed: {closed_product['crop_name']}",
            message=f"The farmer accepted another offer for {closed_product['crop_name']}.",
            notif_type="bid_rejected",
            reference_id=bid.product_id,
            reference_type="product",
        )

    # Broadcast room closed + marketplace update
    await manager.broadcast_to_bidding_room(
        bid.product_id,
        {
            "type": "bid_accepted",
            "product_id": bid.product_id,
            "accepted_bid_id": str(bid.id),
            "winning_buyer_id": bid.buyer_id,
            "amount": bid.amount,
            "transaction_id": str(tx.id),
        },
    )
    refreshed_prod = await Product.get(prod_oid)
    if refreshed_prod:
        await manager.broadcast_to_all(
            {
                "type": "listing_updated",
                "product": serialize_product(refreshed_prod).model_dump(mode="json"),
            }
        )

    return {
        "success": True,
        "message": "Bid accepted and transaction created.",
        "bid_id": str(bid.id),
        "transaction_id": str(tx.id),
        "amount": bid.amount,
    }


@router.put("/{bid_id}/reject")
async def reject_bid(
    bid_id: str,
    current_farmer: User = Depends(get_current_farmer),
):
    """Farmer rejects a specific bid and recalculates highest active bid if needed."""
    try:
        bid = await Bid.get(PydanticObjectId(bid_id))
    except Exception:
        bid = None

    if not bid:
        raise HTTPException(status_code=404, detail="Bid not found.")
    if bid.farmer_id != str(current_farmer.id):
        raise HTTPException(status_code=403, detail="Unauthorized.")
    if bid.status in ("accepted", "rejected"):
        raise HTTPException(status_code=400, detail=f"Bid is already {bid.status}.")

    product = await Product.get(PydanticObjectId(bid.product_id))
    if not product or product.status == "sold":
        raise HTTPException(status_code=400, detail="Listing is already sold.")

    now = datetime.now(timezone.utc)
    was_highest = bid.is_highest
    bid.status = "rejected"
    bid.is_highest = False
    bid.updated_at = now
    await bid.save()

    # Recalculate highest bid among non-rejected bids
    if was_highest:
        remaining = (
            await Bid.find(
                Bid.product_id == bid.product_id,
                Bid.status != "rejected",
            )
            .sort("-amount")
            .to_list()
        )
        if remaining:
            top = remaining[0]
            top.is_highest = True
            top.status = "pending"
            top.updated_at = now
            await top.save()
            product.highest_bid = top.amount
        else:
            product.highest_bid = 0.0
            product.status = "active"
        product.updated_at = now
        await product.save()

    await create_and_send_notification(
        user_id=bid.buyer_id,
        title=f"Bid Rejected: {product.crop_name}",
        message=f"Your bid of ₹{bid.amount:,.2f} on {product.crop_name} was rejected by the farmer.",
        notif_type="bid_rejected",
        reference_id=bid.product_id,
        reference_type="product",
    )

    await manager.broadcast_to_bidding_room(
        bid.product_id,
        {
            "type": "bid_rejected",
            "product_id": bid.product_id,
            "bid_id": str(bid.id),
            "highest_bid": product.highest_bid,
        },
    )

    return {"success": True, "message": "Bid rejected.", "highest_bid": product.highest_bid}

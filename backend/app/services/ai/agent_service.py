"""
AgriConnect AI - LangChain + OpenRouter Agricultural Assistant Service
Uses LangChain tool-calling bound to OpenRouter LLM so the assistant retrieves
actual MongoDB data (listings, market prices, transactions, rewards) and never
fabricates business records.
"""

import json
import re
from datetime import datetime, timezone
from typing import Optional, List
from fastapi import HTTPException, status
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage

from app.core.config import settings
from app.models.user import User
from app.models.product import Product
from app.models.market_price import MarketPrice
from app.models.transaction import Transaction
from app.models.reward import RewardPoints
from app.models.ai_conversation import AIConversation


SYSTEM_PROMPT_TEMPLATE = """You are AgriConnect AI, a helpful, accurate agricultural assistant for Indian farmers and buyers.
You help with:
- Crop cultivation, soil preparation, fertilizers, irrigation, pest/disease management, and harvesting.
- Marketplace guidance (how to list crops, how live bidding works, how Razorpay checkout and rewards work).
- Real marketplace & market price lookups using your tools.

STRICT DATA INTEGRITY RULES:
1. NEVER invent, guess, or fabricate crop prices, market prices, crop listings, bid amounts, or transaction statuses.
2. Whenever the user asks about current crop listings, market prices, their listings, their transactions, or their reward points, you MUST call the appropriate tool first.
3. If a tool returns empty results or says no real market price data is stored yet, clearly state that real data is currently unavailable in the database/market feed.
4. Keep answers clear, practical, and easy to understand for farmers.
5. Respond in {language_name} ({language_code}). If Kannada ('kn'), write natural, clear Kannada script (ಕನ್ನಡ).
"""


def _build_user_tools(user: User):
    """Create LangChain tools scoped to the authenticated user and live MongoDB."""
    uid = str(user.id)

    @tool
    async def search_active_crop_listings(crop_name: str = "") -> str:
        """Search active and live-bidding crop listings currently in the AgriConnect marketplace."""
        query = {"status": {"$in": ["active", "bidding"]}}
        if crop_name.strip():
            query["crop_name"] = {
                "$regex": re.escape(crop_name.strip()),
                "$options": "i",
            }
        products = await Product.find(query).sort("-created_at").limit(10).to_list()
        if not products:
            return json.dumps({"count": 0, "listings": [], "note": "No matching active crop listings in MongoDB."})
        return json.dumps(
            {
                "count": len(products),
                "listings": [
                    {
                        "crop_name": p.crop_name,
                        "quantity": p.quantity,
                        "unit": p.unit,
                        "expected_price_inr": p.expected_price,
                        "highest_bid_inr": p.highest_bid,
                        "total_bids": p.total_bids,
                        "quality": p.quality,
                        "district": p.district,
                        "farmer_name": p.farmer_name,
                        "status": p.status,
                    }
                    for p in products
                ],
            }
        )

    @tool
    async def get_my_listings() -> str:
        """Get the current farmer's own crop listings and their live bid status."""
        if user.role != "farmer":
            return json.dumps({"note": "Only farmers have crop listings."})
        products = (
            await Product.find(Product.farmer_id == uid)
            .sort("-created_at")
            .limit(10)
            .to_list()
        )
        if not products:
            return json.dumps({"count": 0, "listings": [], "note": "You have not created any crop listings yet."})
        return json.dumps(
            {
                "count": len(products),
                "listings": [
                    {
                        "crop_name": p.crop_name,
                        "quantity": p.quantity,
                        "unit": p.unit,
                        "expected_price_inr": p.expected_price,
                        "highest_bid_inr": p.highest_bid,
                        "total_bids": p.total_bids,
                        "status": p.status,
                    }
                    for p in products
                ],
            }
        )

    @tool
    async def get_real_market_prices(crop_name: str = "") -> str:
        """Retrieve actual agricultural mandi market prices stored in MongoDB (from Agmarknet/data.gov.in)."""
        query = {}
        if crop_name.strip():
            query["crop_name"] = {
                "$regex": re.escape(crop_name.strip()),
                "$options": "i",
            }
        prices = await MarketPrice.find(query).sort("-fetched_at").limit(10).to_list()
        if not prices:
            return json.dumps(
                {
                    "count": 0,
                    "prices": [],
                    "note": "No verified market price records are currently stored in the database. Market data may need to be synced from Market Intelligence.",
                }
            )
        return json.dumps(
            {
                "count": len(prices),
                "prices": [
                    {
                        "crop_name": m.crop_name,
                        "market_name": m.market_name,
                        "district": m.district,
                        "state": m.state,
                        "min_price": m.min_price,
                        "max_price": m.max_price,
                        "modal_price": m.modal_price,
                        "unit": m.unit,
                        "source": m.source,
                        "fetched_at": m.fetched_at.isoformat(),
                    }
                    for m in prices
                ],
            }
        )

    @tool
    async def get_my_transactions() -> str:
        """Get the current user's recent purchase or sale transactions and payment status."""
        if user.role == "farmer":
            txs = await Transaction.find(Transaction.farmer_id == uid).sort("-created_at").limit(10).to_list()
        else:
            txs = await Transaction.find(Transaction.buyer_id == uid).sort("-created_at").limit(10).to_list()
        if not txs:
            return json.dumps({"count": 0, "transactions": [], "note": "No transactions found for your account."})
        return json.dumps(
            {
                "count": len(txs),
                "transactions": [
                    {
                        "id": str(t.id),
                        "crop_name": t.crop_name,
                        "quantity": t.quantity,
                        "unit": t.unit,
                        "amount_inr": t.amount,
                        "status": t.status,
                        "reward_points_earned": t.reward_points_earned,
                        "created_at": t.created_at.isoformat(),
                    }
                    for t in txs
                ],
            }
        )

    @tool
    async def get_my_reward_points() -> str:
        """Get the farmer's current loyalty reward points and tier level."""
        if user.role != "farmer":
            return json.dumps({"note": "Reward points apply to farmer accounts."})
        rp = await RewardPoints.find_one(RewardPoints.user_id == uid)
        if not rp:
            return json.dumps({"total_points": 0, "current_level": "Bronze"})
        return json.dumps(
            {
                "total_points": rp.total_points,
                "current_level": rp.current_level,
                "transactions_count": rp.transactions_count,
            }
        )

    return [
        search_active_crop_listings,
        get_my_listings,
        get_real_market_prices,
        get_my_transactions,
        get_my_reward_points,
    ]


async def run_agricultural_chat(
    user: User,
    message: str,
    language: str = "en",
    conversation_id: Optional[str] = None,
    is_voice: bool = False,
) -> dict:
    """Run a context-aware turn with LangChain + OpenRouter and save history to MongoDB."""
    api_key = settings.OPENROUTER_API_KEY.strip()
    if not api_key or "your-openrouter" in api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OpenRouter API key is not configured. Set OPENROUTER_API_KEY in backend/.env.",
        )

    # Load or create conversation
    convo = None
    if conversation_id:
        from beanie import PydanticObjectId
        try:
            convo = await AIConversation.get(PydanticObjectId(conversation_id))
            if convo and convo.user_id != str(user.id):
                convo = None
        except Exception:
            convo = None

    now = datetime.now(timezone.utc)
    if not convo:
        convo = AIConversation(
            user_id=str(user.id),
            title=message.strip()[:60] or "Agricultural Chat",
            messages=[],
            language=language,
            is_voice=is_voice,
            created_at=now,
            updated_at=now,
        )
        await convo.insert()

    lang_name = "Kannada (ಕನ್ನಡ)" if language == "kn" else "English"
    sys_msg = SystemMessage(
        content=SYSTEM_PROMPT_TEMPLATE.format(
            language_name=lang_name, language_code=language
        )
    )

    lc_messages = [sys_msg]
    # Include last 10 messages for context
    for item in convo.messages[-10:]:
        if item.get("role") == "user":
            lc_messages.append(HumanMessage(content=item["content"]))
        elif item.get("role") == "assistant":
            lc_messages.append(AIMessage(content=item["content"]))
    lc_messages.append(HumanMessage(content=message))

    tools = _build_user_tools(user)
    tool_map = {t.name: t for t in tools}

    llm = ChatOpenAI(
        model=settings.OPENROUTER_MODEL,
        openai_api_key=api_key,
        openai_api_base="https://openrouter.ai/api/v1",
        temperature=0.3,
        max_tokens=700,
    )
    llm_with_tools = llm.bind_tools(tools)

    try:
        response = await llm_with_tools.ainvoke(lc_messages)
        # Execute up to 3 tool-call rounds if requested by model
        for _ in range(3):
            tool_calls = getattr(response, "tool_calls", None)
            if not tool_calls:
                break
            lc_messages.append(response)
            for tc in tool_calls:
                fn = tool_map.get(tc["name"])
                if fn:
                    try:
                        tool_result = await fn.ainvoke(tc.get("args", {}))
                    except Exception as tool_err:
                        tool_result = json.dumps({"error": str(tool_err)})
                else:
                    tool_result = json.dumps({"error": "Unknown tool"})
                lc_messages.append(
                    ToolMessage(content=str(tool_result), tool_call_id=tc["id"])
                )
            response = await llm_with_tools.ainvoke(lc_messages)

        reply_text = response.content if isinstance(response.content, str) else str(response.content)
        if not reply_text.strip():
            reply_text = "I could not generate a response. Please try rephrasing your question."
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"OpenRouter AI service error: {str(exc)}",
        )

    # Save turn to MongoDB
    convo.messages.append(
        {"role": "user", "content": message, "timestamp": now.isoformat()}
    )
    convo.messages.append(
        {
            "role": "assistant",
            "content": reply_text,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    convo.language = language
    convo.updated_at = datetime.now(timezone.utc)
    await convo.save()

    return {
        "conversation_id": str(convo.id),
        "reply": reply_text,
        "language": language,
        "model": settings.OPENROUTER_MODEL,
        "messages": convo.messages,
    }

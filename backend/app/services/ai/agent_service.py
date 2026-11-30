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
from app.models.bid import Bid
from app.models.equipment import Equipment
from app.models.market_price import MarketPrice
from app.models.transaction import Transaction
from app.models.reward import RewardPoints
from app.models.wallet import Wallet, WalletTransaction
from app.models.ai_conversation import AIConversation
from app.services.market.market_data_service import fetch_realtime_agmarknet_prices
from app.services.ml.price_predictor import analyze_crop_market_and_predict


SYSTEM_PROMPT_TEMPLATE = """You are AgriConnect AI, an intelligent agricultural marketplace assistant for Indian farmers and buyers.
You communicate through both text and voice, and you know the full AgriConnect AI platform:
- Free Farmer Registration & Profile: Farmers register and use the marketplace completely free with no subscription charges.
- Direct Farmer-to-Buyer Marketplace & Stock-Market-Style Live Bidding: Farmers list crops (quantity, quality, harvest date, expected/minimum price); multiple verified buyers compete with live bids; farmers compare buyer names, bid rates, and accept or reject the best bid, which closes the listing and records the transaction.
- Market Intelligence & Forecasting: Live mandi prices (Agmarknet/data.gov.in), price-trend & demand forecasts, and suitable market recommendations.
- Farmer Rewards & Loyalty Points: Farmers earn points for profile completion, listing crops, completing transactions, and platform participation; points are loyalty credits (not loans/cash) redeemable for discounts on tools, seeds, fertilizers, and equipment.
- Agricultural Tools & Equipment Marketplace: Available farming equipment, tools, and company-sponsored offers/discounts.
- Buyer Prepaid Wallet & Razorpay Checkout: Buyers can fund a prepaid wallet via Razorpay, pay for accepted bids/purchases, and track wallet balance & transactions.
- Cultivation Advice: Crop cultivation, soil preparation, fertilizers, irrigation, pest/disease management, and harvesting.

STRICT DATA INTEGRITY RULES:
1. NEVER invent, guess, or fabricate crop prices, market prices, crop listings, bid amounts, wallet balances, reward points, equipment prices, or transaction statuses.
2. Whenever the user asks about their bids, best offers, crop listings, market rates, price forecasts, transactions, reward points, equipment listings, or wallet balance, you MUST call the appropriate tool first.
3. If a tool returns empty results or says data is unavailable, clearly state that real data is currently unavailable in the database/market feed.
4. Keep answers clear, practical, and easy to understand for farmers.
5. STRICT LANGUAGE RULE: You MUST respond in {language_instruction}. Use the natural native script of that language (for example, ಕನ್ನಡ for Kannada, देवनागरी for Hindi/Marathi, தமிழ் for Tamil, తెలుగు for Telugu, বাংলা for Bengali, ગુજરાતી for Gujarati). Do NOT switch to English unless the user spoke or wrote in English.
{voice_style_rule}"""

LANGUAGE_DISPLAY_NAMES = {
    "ar": "Arabic (العربية)",
    "as": "Assamese (অসমীয়া)",
    "bg": "Bulgarian",
    "bn": "Bengali (বাংলা)",
    "ca": "Catalan",
    "cs": "Czech",
    "da": "Danish",
    "de": "German",
    "el": "Greek",
    "en": "English",
    "es": "Spanish",
    "et": "Estonian",
    "fi": "Finnish",
    "fr": "French",
    "gu": "Gujarati (ગુજરાતી)",
    "hi": "Hindi (हिन्दी)",
    "hr": "Croatian",
    "hu": "Hungarian",
    "id": "Indonesian",
    "it": "Italian",
    "ja": "Japanese (日本語)",
    "kn": "Kannada (ಕನ್ನಡ)",
    "ko": "Korean (한국어)",
    "kok": "Konkani",
    "lt": "Lithuanian",
    "lv": "Latvian",
    "ml": "Malayalam (മലയാളം)",
    "mr": "Marathi (मराठी)",
    "ms": "Malay",
    "ne": "Nepali (नेपाली)",
    "nl": "Dutch",
    "no": "Norwegian",
    "or": "Odia (ଓଡ଼ିଆ)",
    "pa": "Punjabi (ਪੰਜਾਬੀ)",
    "pl": "Polish",
    "pt": "Portuguese",
    "ro": "Romanian",
    "ru": "Russian",
    "sk": "Slovak",
    "sl": "Slovenian",
    "sv": "Swedish",
    "ta": "Tamil (தமிழ்)",
    "te": "Telugu (తెలుగు)",
    "tl": "Tagalog",
    "tr": "Turkish",
    "uk": "Ukrainian",
    "ur": "Urdu (اردو)",
    "vi": "Vietnamese",
    "zh": "Chinese (中文)",
}


def _resolve_language_instruction(language: Optional[str]) -> tuple[str, str]:
    """Return (normalized_code, prompt_instruction) for any requested or detected language."""
    code = (language or "auto").strip().lower().replace("_", "-").split("-")[0]
    if not code or code == "auto":
        return (
            "auto",
            "the exact same language and script as the user's latest message",
        )
    display_name = LANGUAGE_DISPLAY_NAMES.get(code, code)
    return code, f"{display_name} ({code})"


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

    def _normalize_crop_query(crop_name: str) -> str:
        c = crop_name.strip()
        lower = c.lower()
        if lower.endswith("oes") and len(lower) > 4:
            return c[:-2]
        if lower.endswith("ies") and len(lower) > 4:
            return c[:-3] + "y"
        if lower.endswith("s") and not lower.endswith("ss") and len(lower) > 3:
            return c[:-1]
        return c

    @tool
    async def get_real_market_prices(crop_name: str = "", state: str = "") -> str:
        """Fetch live market prices (data.gov.in Agmarknet or TGK Agro Live Feed) for a crop and fall back to stored MongoDB market records."""
        normalized_crop = _normalize_crop_query(crop_name) if crop_name.strip() else ""
        live_status = (
            await fetch_realtime_agmarknet_prices(
                crop_name=normalized_crop,
                state=state.strip() or None,
                limit=15,
            )
            if normalized_crop
            else {"live_fetched": False, "platform": "TGK Agro Live Feed", "records_fetched": 0}
        )
        query = {}
        if normalized_crop:
            query["crop_name"] = {
                "$regex": re.escape(normalized_crop),
                "$options": "i",
            }
        if state.strip():
            query["state"] = {
                "$regex": re.escape(state.strip()),
                "$options": "i",
            }
        prices = await MarketPrice.find(query).sort([("price_date", -1), ("fetched_at", -1)]).limit(10).to_list()
        if not prices and state.strip() and normalized_crop:
            # Retry without state filter if state-specific records are unavailable
            prices = await MarketPrice.find(
                {"crop_name": {"$regex": re.escape(normalized_crop), "$options": "i"}}
            ).sort([("price_date", -1), ("fetched_at", -1)]).limit(10).to_list()
        if not prices:
            return json.dumps(
                {
                    "count": 0,
                    "platform": live_status.get("platform", "TGK Agro Live Feed"),
                    "live_fetched": live_status.get("live_fetched", False),
                    "prices": [],
                    "note": "No market price records are currently available for that crop. Sync Market Intelligence or import a CSV.",
                }
            )
        return json.dumps(
            {
                "count": len(prices),
                "platform": live_status.get("platform", "TGK Agro Live Feed"),
                "live_fetched": live_status.get("live_fetched", False),
                "live_records_fetched": live_status.get("records_fetched", 0),
                "prices": [
                    {
                        "crop_name": m.crop_name,
                        "market_name": m.market_name,
                        "district": m.district,
                        "state": m.state,
                        "min_price": m.min_price,
                        "max_price": m.max_price,
                        "modal_price": m.modal_price if m.modal_price is not None else m.price,
                        "price": m.price if m.price is not None else m.modal_price,
                        "unit": m.unit,
                        "source": m.source,
                        "price_date": m.price_date.isoformat() if m.price_date else None,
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

    @tool
    async def get_my_bids_and_best_offers(crop_name: str = "") -> str:
        """Get live bids on the farmer's listings (highlighting the best bid) or bids placed by a buyer."""
        if user.role == "farmer":
            product_query = {"farmer_id": uid}
            if crop_name.strip():
                product_query["crop_name"] = {
                    "$regex": re.escape(crop_name.strip()),
                    "$options": "i",
                }
            products = await Product.find(product_query).sort("-created_at").limit(10).to_list()
            if not products:
                return json.dumps({"count": 0, "listings_with_bids": [], "note": "No matching crop listings found for your account."})

            product_ids = [str(p.id) for p in products]
            bids = await Bid.find({"product_id": {"$in": product_ids}}).sort("-amount").limit(40).to_list()
            bids_by_product = {}
            for b in bids:
                bids_by_product.setdefault(b.product_id, []).append(
                    {
                        "buyer_name": b.buyer_name,
                        "bid_amount_inr": b.amount,
                        "status": b.status,
                        "is_highest": b.is_highest,
                        "message": b.message,
                        "created_at": b.created_at.isoformat(),
                    }
                )
            listings_summary = []
            for p in products:
                p_bids = bids_by_product.get(str(p.id), [])
                best_bid = p_bids[0] if p_bids else None
                listings_summary.append(
                    {
                        "crop_name": p.crop_name,
                        "quantity": p.quantity,
                        "unit": p.unit,
                        "expected_price_inr": p.expected_price,
                        "highest_bid_inr": p.highest_bid,
                        "total_bids": p.total_bids,
                        "listing_status": p.status,
                        "best_available_bid": best_bid,
                        "bids": p_bids[:5],
                    }
                )
            return json.dumps({"count": len(listings_summary), "listings_with_bids": listings_summary})

        # Buyer: show bids placed by this buyer
        buyer_bids = await Bid.find(Bid.buyer_id == uid).sort("-created_at").limit(15).to_list()
        if not buyer_bids:
            return json.dumps({"count": 0, "my_bids": [], "note": "You have not placed any bids yet."})

        from beanie import PydanticObjectId
        product_oids = []
        for b in buyer_bids:
            try:
                product_oids.append(PydanticObjectId(b.product_id))
            except Exception:
                continue
        products = await Product.find({"_id": {"$in": product_oids}}).to_list() if product_oids else []
        product_map = {str(p.id): p for p in products}

        results = []
        for b in buyer_bids:
            prod = product_map.get(b.product_id)
            if crop_name.strip() and prod and crop_name.strip().lower() not in prod.crop_name.lower():
                continue
            results.append(
                {
                    "crop_name": prod.crop_name if prod else "Unknown",
                    "farmer_name": prod.farmer_name if prod else None,
                    "my_bid_inr": b.amount,
                    "current_highest_bid_inr": prod.highest_bid if prod else None,
                    "expected_price_inr": prod.expected_price if prod else None,
                    "bid_status": b.status,
                    "is_highest": b.is_highest,
                    "created_at": b.created_at.isoformat(),
                }
            )
        return json.dumps({"count": len(results), "my_bids": results})

    @tool
    async def get_crop_market_forecast_and_rates(crop_name: str) -> str:
        """Analyze market price trends, ML forecast, arrival/demand trends, and active platform rates for a crop."""
        if not crop_name.strip():
            return json.dumps({"available": False, "note": "Please specify a crop name to forecast."})
        analysis = await analyze_crop_market_and_predict(crop_name=crop_name.strip(), days_ahead=7)
        return json.dumps(analysis, default=str)

    @tool
    async def search_equipment_and_deals(query: str = "", category: str = "") -> str:
        """Search available agricultural tools, equipment, and offers in the Equipment Marketplace."""
        eq_query = {"status": "available"}
        if category.strip():
            eq_query["category"] = {"$regex": re.escape(category.strip()), "$options": "i"}
        if query.strip():
            regex = {"$regex": re.escape(query.strip()), "$options": "i"}
            eq_query["$or"] = [{"name": regex}, {"description": regex}, {"brand": regex}]
        items = await Equipment.find(eq_query).sort("-created_at").limit(10).to_list()
        if not items:
            return json.dumps({"count": 0, "equipment": [], "note": "No matching available equipment found in MongoDB."})
        return json.dumps(
            {
                "count": len(items),
                "equipment": [
                    {
                        "name": e.name,
                        "category": e.category,
                        "brand": e.brand,
                        "condition": e.condition,
                        "price_inr": e.price,
                        "negotiable": e.negotiable,
                        "location": e.location,
                        "seller_name": e.seller_name,
                    }
                    for e in items
                ],
            }
        )

    @tool
    async def get_my_wallet_balance() -> str:
        """Get the buyer's prepaid digital wallet balance and recent wallet transactions."""
        if user.role == "farmer":
            return json.dumps(
                {
                    "note": "Farmers use AgriConnect AI completely free and do not need a prepaid wallet. Farmers earn loyalty reward points instead."
                }
            )
        wallet = await Wallet.find_one(Wallet.user_id == uid)
        if not wallet:
            return json.dumps({"balance_inr": 0.0, "currency": "INR", "recent_transactions": []})
        wtxs = await WalletTransaction.find(WalletTransaction.wallet_id == str(wallet.id)).sort("-created_at").limit(5).to_list()
        return json.dumps(
            {
                "balance_inr": wallet.balance,
                "currency": wallet.currency,
                "is_active": wallet.is_active,
                "recent_transactions": [
                    {
                        "type": w.type,
                        "amount_inr": w.amount,
                        "description": w.description,
                        "status": w.status,
                        "created_at": w.created_at.isoformat(),
                    }
                    for w in wtxs
                ],
            }
        )

    return [
        search_active_crop_listings,
        get_my_listings,
        get_my_bids_and_best_offers,
        get_real_market_prices,
        get_crop_market_forecast_and_rates,
        get_my_transactions,
        get_my_reward_points,
        search_equipment_and_deals,
        get_my_wallet_balance,
    ]


def _extract_text_tool_calls(content: str, tool_map: dict) -> list[dict]:
    """Parse JSON tool calls emitted as plain text by models that skip structured tool_calls."""
    if not content or not isinstance(content, str):
        return []

    decoder = json.JSONDecoder()
    extracted: list[dict] = []
    idx = 0
    length = len(content)

    while idx < length:
        brace_idx = content.find("{", idx)
        if brace_idx == -1:
            break
        try:
            obj, end_idx = decoder.raw_decode(content, brace_idx)
        except json.JSONDecodeError:
            idx = brace_idx + 1
            continue

        idx = end_idx
        if not isinstance(obj, dict):
            continue
        name = obj.get("name") or obj.get("tool")
        if isinstance(name, str) and name in tool_map:
            args = obj.get("parameters")
            if args is None:
                args = obj.get("arguments")
            if args is None:
                args = obj.get("args")
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            if not isinstance(args, dict):
                args = {}
            extracted.append({"name": name, "args": args})

    if not extracted:
        # Fallback for truncated/malformed JSON tool calls (e.g. missing closing braces/quotes)
        name_match = re.search(r'"(?:name|tool)"\s*:\s*"([a-zA-Z0-9_]+)"', content)
        if name_match and name_match.group(1) in tool_map:
            tool_name = name_match.group(1)
            args = {}
            for key in ("crop_name", "query", "category"):
                val_match = re.search(rf'"{key}"\s*:\s*"([^"\}}]+)', content)
                if val_match:
                    args[key] = val_match.group(1).strip()
            extracted.append({"name": tool_name, "args": args})

    return extracted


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

    normalized_lang, language_instruction = _resolve_language_instruction(language)
    now = datetime.now(timezone.utc)
    if not convo:
        convo = AIConversation(
            user_id=str(user.id),
            title=message.strip()[:60] or "Agricultural Chat",
            messages=[],
            language=normalized_lang,
            is_voice=is_voice,
            created_at=now,
            updated_at=now,
        )
        await convo.insert()

    voice_style_rule = (
        "6. VOICE OUTPUT RULE: Keep your response concise, natural, and conversational for spoken audio. "
        "Do not use markdown formatting (no *, #, bullet symbols, or backticks).\n"
        if is_voice
        else "6. TEXT FORMATTING RULE: Format your reply cleanly using short headings (###), bullet points, "
        "bold key numbers/prices (e.g., **INR 1,450/quintal**), and concise paragraphs so it is easy to scan. Never output raw JSON.\n"
    )
    sys_msg = SystemMessage(
        content=SYSTEM_PROMPT_TEMPLATE.format(
            language_instruction=language_instruction,
            voice_style_rule=voice_style_rule,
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
            if tool_calls:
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
                continue

            raw_content = response.content if isinstance(response.content, str) else str(response.content)
            text_tool_calls = _extract_text_tool_calls(raw_content, tool_map)
            if not text_tool_calls:
                break

            lc_messages.append(AIMessage(content=raw_content))
            tool_outputs = []
            for tc in text_tool_calls:
                fn = tool_map.get(tc["name"])
                if fn:
                    try:
                        tool_result = await fn.ainvoke(tc.get("args", {}))
                    except Exception as tool_err:
                        tool_result = json.dumps({"error": str(tool_err)})
                else:
                    tool_result = json.dumps({"error": "Unknown tool"})
                tool_outputs.append(f"Tool '{tc['name']}' result:\n{tool_result}")

            lc_messages.append(
                HumanMessage(
                    content=(
                        "\n\n".join(tool_outputs)
                        + f"\n\nNow answer the user's question clearly in {language_instruction} "
                        "using ONLY the real data above. Do NOT output raw JSON or tool call syntax."
                    )
                )
            )
            # Invoke the base LLM without tools bound so it cannot emit another raw tool-call JSON
            response = await llm.ainvoke(lc_messages)

        reply_text = response.content if isinstance(response.content, str) else str(response.content)
        reply_text = re.sub(r'\{"(?:name|tool)"\s*:.*$', "", reply_text, flags=re.DOTALL).strip()
        if not reply_text:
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
    convo.language = normalized_lang
    if is_voice:
        convo.is_voice = True
    convo.updated_at = datetime.now(timezone.utc)
    await convo.save()

    return {
        "conversation_id": str(convo.id),
        "reply": reply_text,
        "language": normalized_lang,
        "model": settings.OPENROUTER_MODEL,
        "messages": convo.messages,
    }

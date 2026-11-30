# AgriConnect AI — Intelligent Farmer-to-Market Direct Trading & Real-Time Bidding Platform

AgriConnect AI connects farmers directly with buyers through a transparent, stock-market-style real-time bidding marketplace, eliminating unnecessary middlemen. It integrates **MongoDB** for persistence, **FastAPI + WebSockets** for real-time trading, **Razorpay Test Mode** for payments and prepaid wallet top-ups, **OpenRouter + LangChain** for tool-grounded agricultural AI assistance, **ElevenLabs** for Kannada & English speech-to-text and voice synthesis, **Scikit-learn** for market price forecasting on real Agmarknet/data.gov.in data, and **Leaflet / OpenStreetMap** for farm location mapping.

---

## Key Features

1. **Free Farmer Registration & Role-Based Access (`farmer`, `buyer`, `admin`)**:
   - Secure JWT authentication (`access` + `refresh` tokens) with `bcrypt` password hashing.
   - Public registration restricted to `farmer` and `buyer`; admin accounts are created securely via CLI (`backend/scripts/create_admin.py`).
2. **Real-Time Farmer-to-Buyer Marketplace**:
   - Crop listings with images, quantity, quality grade, harvest date, expected minimum price, and Leaflet GPS coordinates.
   - Live marketplace broadcasts over WebSockets whenever listings are added, updated, or sold.
3. **Stock-Market-Style Live Bidding**:
   - Multiple buyers compete in real time; atomic MongoDB conditional updates prevent race conditions on simultaneous bids.
   - Live highest bid, participating buyer count, bid history, instant farmer acceptance/rejection, and automatic closure once accepted.
4. **Razorpay Test Mode Payments & Buyer Prepaid Wallet**:
   - Pay for accepted bids directly via **Razorpay Test Mode** or via the **Buyer Prepaid Wallet** (topped up through Razorpay Test Mode with HMAC-SHA256 signature verification and atomic overdraft protection).
5. **Farmer Loyalty Reward Points**:
   - Automatic point awards on completed transactions, tier progression (`Bronze` -> `Silver` -> `Gold` -> `Platinum`), voucher redemption, and admin-configurable reward rules.
6. **AI Agricultural Assistant (OpenRouter + LangChain)**:
   - Grounded in live MongoDB tools (queries actual listings, stored market prices, transactions, and reward points — never fabricates business data).
7. **ElevenLabs Voice Assistant (Kannada & English)**:
   - Uses **ElevenLabs Scribe** (`scribe_v1`) for Speech-to-Text (`eng` & `kan`), **ElevenLabs Multilingual TTS** (`eleven_multilingual_v2`), and optional **ElevenLabs Conversational AI Agent** signed URLs. Does **not** use Whisper or separate STT/TTS models.
8. **Multilingual Interface (`en` / `kn`) & Dark Mode**:
   - Central JSON translation dictionaries (`frontend/src/i18n/locales/en.json`, `kn.json`) ready for adding further Indian languages.
9. **Agricultural Equipment Marketplace**:
   - Real database-backed listings for tractors, harvesters, irrigation equipment, sprayers, and tools.
10. **Market Intelligence & Scikit-learn ML**:
    - Syncs genuine mandi data from `data.gov.in` (Agmarknet) or official CSV imports, stores source & `fetched_at` timestamps, and trains a Scikit-learn `RandomForestRegressor + Ridge` ensemble only when sufficient real historical points exist.
11. **Real-Time Notifications, Farmer-Buyer Chat & Admin Dashboard**:
    - Instant WebSocket notifications, persistent direct chat with unread counts, moderation reports, and admin oversight.

---

## Technology Stack

- **Frontend**: React 18, Vite, Tailwind CSS, Framer Motion, Chart.js, Leaflet + OpenStreetMap, Lucide Icons
- **Backend**: Python 3.12, FastAPI, WebSockets, Motor + Beanie ODM, Pydantic v2
- **Database**: MongoDB (Local Windows Service — **no Docker**)
- **Payments**: Razorpay Test Mode (`razorpay` Python SDK + Checkout.js)
- **AI & ML**: OpenRouter + LangChain, Scikit-learn, Pandas, NumPy
- **Voice**: ElevenLabs (Scribe STT + Multilingual TTS + ConvAI Signed URL)

---

## Prerequisites (Windows 11)

- **Python 3.11+** (tested on Python 3.12.4)
- **Node.js 18+** & npm
- **MongoDB Community Server 7.x / 8.x** running locally on `mongodb://localhost:27017`

---

## Local Setup & Running Instructions

### 1. Backend Setup
```powershell
cd C:\Users\manis\agriconnect-ai\backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `backend/.env` with your keys (never commit `.env`):
- `JWT_SECRET_KEY`: random strong secret string
- `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET`: Razorpay **Test Mode** keys (`rzp_test_...`)
- `OPENROUTER_API_KEY`: API key from https://openrouter.ai/
- `ELEVENLABS_API_KEY` / `ELEVENLABS_VOICE_ID`: API key & voice ID from https://elevenlabs.io/
- `DATA_GOV_API_KEY` *(optional)*: free API key from https://data.gov.in/ for Agmarknet sync

Verify MongoDB connection & indexes:
```powershell
.\venv\Scripts\python.exe scripts\verify_db.py
```

*(Optional)* Create an Administrator account:
```powershell
.\venv\Scripts\python.exe scripts\create_admin.py
```

Start FastAPI server:
```powershell
.\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
- Swagger UI: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

### 2. Frontend Setup
```powershell
cd C:\Users\manis\agriconnect-ai\frontend
copy .env.example .env
npm install
npm run dev
```
Open http://localhost:5173 in your browser.

---

## External Service Credits & Free-Tier Notes

| Service | Free Tier / Test Mode | Usage Limits & Notes |
|---|---|---|
| **MongoDB Community** | Free (local) | Runs directly on Windows 11; no cloud limits |
| **Razorpay Test Mode** | Unlimited test payments | Uses `rzp_test_` keys; test UPI `success@razorpay` or test cards; zero real money |
| **OpenRouter** | Free models available (e.g. `meta-llama/llama-3.1-8b-instruct:free`) | Rate-limited per minute/day; paid credits optional |
| **ElevenLabs** | Free tier: 10,000 characters/month | Scribe STT & TTS consume monthly character/credit quota |
| **data.gov.in (Agmarknet)** | Free public API key | Subject to daily API call limits; CSV upload also supported |
| **OpenStreetMap / Leaflet** | Free | Standard tile usage policy applies |

---

## Testing

Run the full automated backend integration test suite:
```powershell
cd C:\Users\manis\agriconnect-ai\backend
.\venv\Scripts\pytest.exe -v
```

Verify frontend production build:
```powershell
cd C:\Users\manis\agriconnect-ai\frontend
npm run build
```

---

## Troubleshooting

- **MongoDB not connecting**: Ensure the `MongoDB` Windows service is running (`Get-Service MongoDB` or `services.msc`).
- **Razorpay / OpenRouter / ElevenLabs returning HTTP 503**: Confirm the corresponding keys in `backend/.env` are filled in (not placeholder values) and restart `uvicorn`.
- **Microphone blocked in Voice Assistant**: Allow microphone permission in your browser on `http://localhost:5173`.
- **Insufficient ML prediction data**: The Scikit-learn model requires at least 6 real stored market price records for the selected crop. Sync from `data.gov.in` or upload an official Agmarknet CSV.

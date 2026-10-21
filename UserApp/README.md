# 📱 Intraday Analyzer — User App

A multi-user web application that enables traders to define trading strategies using plain English and receive real-time WhatsApp alerts when NSE stocks match their conditions — analyzing **1000+ stocks concurrently** with **sub-30-second latency**.

The backend server (data pipeline + analyzer) runs **independently** as a service. Users interact only through this lightweight web UI with zero server-side configuration required.

---

## 🏗️ Architecture

```
Server (always running)                         User's Browser
────────────────────────────────────            ─────────────────────────────
Main.py → worker subprocesses                   http://localhost:5173
  └─ Analyzer.py (every 15m candle)             React SPA (Vite + Tailwind)
       ├─ built-in strategies                        │
       └─ run_user_app_strategies()  ←── reads       │  REST API (JSON / JWT)
                │                        strategies.db│
                │  fires alerts                       │
                └─► WhatsApp (Twilio) → user's phone  │
                                                      │
FastAPI backend ──────────────────────────────────────┘
  http://localhost:8000
  /api/auth/*         JWT auth
  /api/verify/*       WhatsApp OTP verification
  /api/strategies/*   Strategy CRUD + parse
  /api/signals/*      Signal history feed
```

---

## 🚀 Quick Start

### 1 — Install backend dependencies

```powershell
# From the project root
pip install -r UserApp/backend/requirements.txt
```

### 2 — Add JWT secret to .env

Open the project's `.env` and add:

```env
JWT_SECRET=replace-with-a-long-random-string-at-least-32-chars
```

### 3 — Start the backend API

```powershell
.\UserApp\start_backend.ps1
# OR
python -m uvicorn UserApp.backend.main:app --reload --port 8000
```

API docs live at **http://localhost:8000/docs**

### 4 — Install and start the React frontend

```powershell
.\UserApp\start_frontend.ps1
# OR manually:
cd UserApp/frontend
npm install
npm run dev
```

Frontend runs at **http://localhost:5173**

### 5 — Start the main analyzer (as usual)

```powershell
python Main.py
```

The analyzer now calls `run_user_app_strategies()` at the end of each 15-minute candle cycle, evaluating all active user strategies and sending WhatsApp alerts.

---

## 🖥️ User Flow

1. **Register** — create an account with name + email + password
2. **Add WhatsApp number** — go to Profile, enter your number (+91XXXXXXXXXX)
3. **Verify** — click "Send OTP", receive a code on WhatsApp, enter it
4. **Build a strategy** — type plain English (e.g., "r2 above 0.90 and volume spike"), see live parse preview with tier indicator (rule-based ⚡ / AI-assisted 🤖)
5. **Activate** — saved strategies are active by default and scan 1000+ stocks every 15 minutes with multi-timeframe confirmation
6. **Receive alerts** — WhatsApp notification within 30 seconds when your conditions match any stock

---

## 📁 File Structure

```
UserApp/
├── backend/
│   ├── main.py              FastAPI app (port 8000)
│   ├── runner.py            Multi-user strategy runner (called from Analyzer.py)
│   ├── requirements.txt     Backend pip dependencies
│   ├── core/
│   │   ├── security.py      Password hashing + JWT
│   │   ├── deps.py          FastAPI auth dependency (get_current_user)
│   │   └── whatsapp.py      Dynamic Twilio sender (per-user number)
│   ├── db/
│   │   ├── users.py         Users SQLite CRUD
│   │   ├── strategies.py    Multi-tenant strategies SQLite CRUD
│   │   └── signals.py       User signal history SQLite CRUD
│   ├── routes/
│   │   ├── auth.py          Register / login / me
│   │   ├── verify.py        WhatsApp OTP flow
│   │   ├── strategies.py    Parse + CRUD
│   │   └── signals.py       Signal feed
│   └── data/                SQLite databases (auto-created)
│       ├── users.db
│       ├── strategies.db
│       └── user_signals.db
│
├── frontend/
│   ├── package.json
│   ├── vite.config.js       Dev server + API proxy to :8000
│   ├── tailwind.config.js
│   ├── index.html
│   └── src/
│       ├── main.jsx
│       ├── App.jsx          Router (public/private routes)
│       ├── index.css        Tailwind + custom component classes
│       ├── api/             Axios API clients
│       ├── context/         AuthContext (JWT + user state)
│       ├── layouts/         DashboardLayout (sidebar + topbar)
│       ├── components/      ConditionPreview, StrategyCard, Sidebar, TopBar
│       └── pages/
│           ├── LoginPage.jsx
│           ├── RegisterPage.jsx
│           ├── BuilderPage.jsx       ← main UI: describe → parse → save
│           ├── MyStrategiesPage.jsx  ← activate / pause / delete
│           ├── SignalsFeedPage.jsx   ← live alert history
│           └── ProfilePage.jsx       ← WhatsApp setup + OTP verification
│
├── start_backend.ps1
├── start_frontend.ps1
└── README.md
```

---

## 🔑 Environment Variables

Add these to the project root `.env`:

| Key | Description |
|---|---|
| `SID` | Twilio Account SID |
| `TOKEN` | Twilio Auth Token |
| `JWT_SECRET` | Long random string for signing JWTs |
| `GEMINI_API_KEY` | Optional — for LLM fallback in strategy parser |

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Backend API | FastAPI + Uvicorn |
| Auth | JWT (python-jose) + bcrypt (passlib) |
| Database | SQLite (users, strategies, signals) |
| WhatsApp | Twilio API |
| Frontend | React 18 + Vite |
| Styling | Tailwind CSS |
| HTTP client | Axios |
| Notifications | react-hot-toast |

---

## 🎯 Key Features

- **Natural Language Strategy Builder**: Define complex multi-condition strategies in plain English without coding
- **Scalable Analysis**: Scans 1000+ NSE stocks concurrently with batch-based parallel processing
- **Real-Time Alerts**: Sub-30-second latency from signal detection to WhatsApp notification
- **Multi-Timeframe Confirmation**: Cross-interval validation (e.g., 15-minute breakout + 5-minute momentum)
- **20+ Technical Indicators**: RSI, EMA, VWAP, volume ratios, market structure (swing highs/lows, FVG, demand zones), trendline R², pattern matching (DTW)
- **Two-Tier Parser**: Rule-based parser (instant) with Gemini AI fallback for complex conditions
- **JWT Authentication**: Secure multi-user system with bcrypt password hashing
- **WhatsApp OTP Verification**: Phone number verification before enabling alerts
- **Signal History**: Per-user alert feed with searchable, filterable interface

---

## ⚠️ Notes

- **Twilio Sandbox**: The Twilio WhatsApp sandbox requires users to opt-in first by sending `join <sandbox-word>` to `+14155238886`. For production, upgrade to a Twilio approved sender.
- **SEBI Compliance**: This platform does not provide investment advice. Users define their own strategies. It is a notification tool, not an advisory service.
- **Server Independence**: `python Main.py` runs the data pipeline. The FastAPI server is separate. Both must be running for the full experience, but neither depends on the other being up.
- **Market Hours**: Alerts are only triggered during NSE market hours (09:15–15:30 IST). Off-hours strategies remain saved and resume at market open.

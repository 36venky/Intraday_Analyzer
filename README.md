# 📊 Intraday Analyzer

A real-time intraday stock analysis system for NSE (Indian market) that scans **1000+ tickers concurrently**, applies technical strategies every 15 minutes during market hours, and surfaces signals through a live Streamlit dashboard.

---

## 🖼️ What It Does

| Component | Description |
|---|---|
| **Analyzer Engine** | Downloads live OHLC data via yfinance, runs strategy logic on every closed 15m candle, and stores BUY/SELL signals |
| **Concurrent Scanner** | Auto-discovers active batches from `tickers.json` and spawns one `worker.py` subprocess per batch — all batches run simultaneously |
| **Signal Storage** | Persists signals to MongoDB (with market-hours gating) and flat-file logs under `Signals/` |
| **Live Dashboard** | Streamlit multi-page app with real-time candlestick charts, market structure overlays, a searchable signal feed, and a plain-English strategy builder |
| **Strategy Engine** | Two-tier natural language parser that converts user-written plain-English strategies into structured JSON, evaluates them against live tickers, and fires alerts |
| **UserApp** | Multi-user web application (React + FastAPI) that enables traders to build personal strategies and receive WhatsApp alerts — see `UserApp/README.md` |

---

## 🏗️ Architecture

```
Main.py                          ← Entry point; auto-discovers batches from tickers.json
│                                  and spawns one worker.py subprocess per active batch
│
├── Dependencies/Modules/
│   └── worker.py                ← Generic subprocess worker: while True → Analyzer(batch) → wait_next_candle("15m")
│
├── Analyzer.py                  ← Per-cycle logic: Download → Regression → FiveEMA → scan_breakouts → run_user_strategies
│
├── Data_Manager/
│   ├── data.py                  ← yfinance bulk download, IST timezone handling, candle-close guard
│   ├── tickers.py               ← JSON-backed ticker registry with batch/active metadata
│   ├── tickers.json             ← 1000+ NSE symbols: [{symbol, batch, active}, ...]
│   ├── incremental.py           ← Incremental data update helpers
│   └── store.py                 ← MARKET_DATA in-process cache
│
├── Strategy/
│   ├── Regression.py            ← Linear regression slope + R² scanner
│   ├── FiveEMA.py               ← 5-EMA momentum strategy
│   ├── Breakout.py              ← Price breakout detection
│   ├── Pump.py                  ← Pump/volume surge detection
│   └── Ranges.py                ← Range / consolidation scanner
│
├── Dictionary/
│   ├── Structure/
│   │   ├── Highs_Lows.py        ← Swing detection, confirmed swings, swing zones, PDH/PDL
│   │   ├── FVG.py               ← Fair Value Gap detection (vectorised numpy), mitigation tracking
│   │   ├── Demand_Zones.py      ← Demand / supply zone detection (multi-touch institutional zones)
│   │   ├── OutLine.py           ← Outline / boundary structure helpers
│   │   └── Simmilar.py          ← DTW-based pattern similarity matching
│   └── Indicators/
│       ├── EMA.py  RSI.py  VWAP.py  Volume.py
│
├── StrategyEngine/              ← User-defined strategy subsystem
│   ├── parser.py                ← Tier 1: rule-based plain-English → structured JSON
│   ├── llm_fallback.py          ← Tier 2: Gemini API fallback for unresolved conditions
│   ├── evaluator.py             ← Computes live indicator values and checks conditions
│   ├── runner.py                ← Plugs into Analyzer loop; fires alerts and stores signals
│   ├── database.py              ← SQLite CRUD for saved user strategies
│   ├── keywords.py              ← Operator synonyms, indicator map, shorthand conditions
│   └── groups.py                ← Stock group → ticker list resolver
│
├── Dependencies/
│   ├── Features/
│   │   ├── Database.py          ← MongoDB signal store/fetch/clear with market-hours guard
│   │   ├── Initializer.py       ← SignalState dedup tracker, Daily_Data one-shot downloader
│   │   ├── Messages.py          ← WhatsApp / Telegram notification dispatch
│   │   └── Tax.py  Url.py  P&L_Plot.py
│   └── Utils/
│       ├── Loggings.py          ← Custom log levels (BUY/SELL/THREAD/CYCLE/INVALID/VALID), colour formatter
│       ├── RollingSignal.py     ← Per-ticker rolling momentum tracker (last-3 value scoring)
│       ├── Smooth.py  Angle.py  Fluctuation.py  Percent.py  Xval.py
│       └── Sleep.py  Write.py  Unique.py
│
├── Dashboard/
│   ├── App.py                   ← Streamlit entry point (streamlit run Dashboard/App.py)
│   ├── pages/
│   │   ├── 1_📈_Graph.py        ← Live candlestick chart with market-hours auto-refresh
│   │   ├── 2_📋_Signals.py      ← Searchable, filterable signal feed (auto-refreshes every 3s)
│   │   └── 3_⚙️_Strategy_Builder.py  ← Plain-English strategy builder UI
│   ├── Features/
│   │   ├── render_dashboard.py  ← Plotly chart builder: candles, EMA, swing zones, PDH/PDL, trendlines
│   │   ├── market_structure.py  ← Swing points, S/R levels, trendline fitting (R² scored), FVG zones
│   │   ├── fetch_clean_data.py  ← Cached yfinance fetch with IST conversion + market-hours filter
│   │   └── UI.py                ← Sidebar controls (ticker input, interval, period, indicators)
│   └── Utils/
│       └── signals.py           ← Signal file parser
│
└── UserApp/                     ← Multi-user web application (see UserApp/README.md)
    ├── backend/
    │   ├── main.py              ← FastAPI server (port 8000)
    │   ├── runner.py            ← Multi-user strategy runner (called from Analyzer.py)
    │   ├── core/                ← JWT auth, password hashing, WhatsApp OTP
    │   ├── db/                  ← SQLite CRUD (users, strategies, signals)
    │   └── routes/              ← REST API endpoints
    └── frontend/
        ├── src/                 ← React app (Vite + Tailwind)
        ├── pages/               ← Login, Register, Builder, Strategies, Feed, Profile
        └── components/          ← UI components
```

---

## ⚙️ Technical Concepts Implemented

**Market Structure**
- Swing high / low detection with rolling window
- Confirmed swings requiring ≥1% follow-through before recording
- Support & resistance zones built from swing candles with breakout tracking
- Trendline fitting using `sklearn.LinearRegression` with R² quality filter (≥0.85)

**Demand & Supply Zones**
- Base detection: tight consolidation (low body/range ratio) just before a strong impulsive move
- Zone validation: only zones that have been re-entered ≥ 2 times are kept
- Mitigation tracking: zones marked as violated when price closes fully through them
- Multi-timeframe: scanned across `1d`, `4h`, and `15m`

**Fair Value Gaps (FVG)**
- Vectorised numpy detection of bullish and bearish gaps (3-candle pattern)
- Mitigation tracking: marks gaps as filled when price closes back inside

**Pattern Similarity (DTW)**
- `Dictionary/Structure/Simmilar.py` uses DTW-based distance to compare price patterns
- Used by the `smooth_dist` indicator in the Strategy Engine

**Data Pipeline**
- Multi-interval download: `1m`, `15m`, `1h`, `1d`
- 4h candles resampled from 1h data using NSE-accurate session windows (09:15–13:14, 13:15–15:30)
- Candle-close guard: returns `df[:-1]` when the last candle hasn't closed yet
- IST timezone handling throughout (UTC localize → Asia/Kolkata convert)
- Ticker registry migrated to `tickers.json`: each entry carries `{symbol, batch, active}` — batches auto-discovered at startup, no manual mod_*.py files needed

**Signal Deduplication**
- `SignalState` class prevents the same signal firing on consecutive candles for the same ticker
- `RollingSignal` scores momentum from the last 3 readings (mean diff + threshold checks)

**User-Defined Strategy Engine**
- Tier 1 (rule-based): offline, zero-cost parser maps plain-English fragments to structured `{indicator, operator, value}` dicts using keyword maps and regex
- Tier 2 (LLM fallback): unresolved conditions are sent to Gemini 1.5 Flash to extract a structured condition — only failed fragments are sent, minimising API cost
- 20+ supported indicators: `r2`, `volume_ratio`, `rsi`, `vwap`, `ema_5/9/21`, `ema_cross`, `candle_direction`, `price_vs_pdh`, `price_vs_4h_resistance`, `session_time`, and more
- Special operators: `in_zone`, `above_zone`, `broke_above`, `broke_below`, `swept`, `bounced`, `rejected`, `retested`, `near_level`
- AND / OR condition logic; per-strategy WhatsApp alert toggle; stock group scoping

**Concurrency**
- `Main.py` auto-discovers active batch numbers from `tickers.json` — no hardcoded list
- `subprocess.Popen` launches one `worker.py` per batch with `PYTHONPATH` propagated

**Logging**
- Custom `logging` levels: `BUY (25)`, `SELL (26)`, `THREAD (27)`, `CYCLE (28)`, `INVALID (29)`, `VALID (30)`
- ANSI colour formatter in console; structured `%(asctime)s | %(levelname)s | %(message)s` to `Logs/Main.log`

---

## 🖥️ Dashboard Features

**Graph Page (`1_📈_Graph.py`)**
- Plotly dark-theme candlestick / line chart
- Toggleable overlays: EMA 9/21, swing highs/lows, support/resistance lines, trendlines, swing zones, PDH/PDL
- Click a candle → shows OHLC detail (open, high, low, close, delta) inline
- Auto-refresh only during market hours (09:15–15:15 IST), pauses when market is closed
- Manual refresh button that clears the data cache

**Signals Page (`2_📋_Signals.py`)**
- Reads all `.txt` log files from `Signals/` directory
- Filters: free-text search, BUY/SELL filter, per-file filter, row limit
- Auto-refreshes every 3 seconds
- Parses multiple log formats (Buy/Sell, Smooth, Regression, Valid, Count, Invalid)

**Strategy Builder Page (`3_⚙️_Strategy_Builder.py`)**
- Type a strategy in plain English (e.g. `"r2 above 0.90 and volume spike, buy"`)
- Live parse preview: shows what the parser understood per condition with pass/fail icons
- Tier badge: rule-based ⚡ / AI-assisted 🤖 / partial ⚠️
- Stock group selector (NIFTY 50, NIFTY 100, Midcap, All, or custom comma-separated list)
- WhatsApp alert toggle per strategy
- Manage saved strategies: enable/disable, delete, view conditions inline
- Test Now tab: runs a saved strategy immediately against live data with a per-ticker progress bar

---

## 🚀 Getting Started

### Prerequisites

```bash
pip install -r requirements.txt
```

### Environment Setup

Create a `.env` file in the project root:

```env
# MongoDB (for signal storage)
MONGO_URI=mongodb+srv://<user>:<password>@<cluster>.mongodb.net/

# Gemini API (optional — only needed for LLM fallback in Strategy Builder)
# Get a free API key at https://aistudio.google.com/
GEMINI_API_KEY=your_gemini_api_key_here

# Twilio (for WhatsApp alerts)
SID=your_twilio_account_sid
TOKEN=your_twilio_auth_token

# JWT Auth (required for UserApp)
JWT_SECRET=your-long-random-string-at-least-32-characters
```

### Run the Analyzer (market hours)

```bash
python Main.py
```

Auto-discovers all active batches from `tickers.json` and spawns one subprocess worker per batch. Each worker downloads data and runs strategy logic on every closed 15-minute candle.

### Run the Dashboard

```bash
streamlit run Dashboard/App.py
```

Navigate to `http://localhost:8501` in your browser.

### Run the UserApp (Multi-User Web Platform)

See **[UserApp/README.md](UserApp/README.md)** for detailed setup instructions.

**Quick start:**
```bash
# Backend (FastAPI)
python -m uvicorn UserApp.backend.main:app --reload --port 8000

# Frontend (React + Vite)
cd UserApp/frontend
npm install
npm run dev
```

Then visit `http://localhost:5173` to register and build your personal strategies.

### Trail / Integration Tests

```bash
# Full StrategyEngine system test (parse → DB → evaluate → runner)
python Trail/trail_strategy_engine.py

# Parser unit test
python StrategyEngine/parser.py

# Evaluator unit test
python StrategyEngine/evaluator.py
```

---

## 📁 Data & Logs

| Path | Contents |
|---|---|
| `Signals/` | Flat-file signal logs written by each strategy (`Buy.txt`, `Sell.txt`, `Smooth.txt`, etc.) |
| `Logs/Main.log` | Structured application log (all levels) |
| `Data_Sets/breakout_data.db` | SQLite: breakout pattern storage |
| `Data_Sets/signals.db` | SQLite: built-in and user-strategy signal history |
| `Data_Sets/user_strategies.db` | SQLite: saved user-defined strategies |
| `Data_Sets/snapshots.db` | SQLite: data snapshots |
| `Data_Manager/tickers.json` | JSON registry of all 1000+ tickers with batch and active metadata |

---

## 🛠️ Tech Stack

| Category | Library |
|---|---|
| Data | `yfinance`, `pandas`, `numpy` |
| ML / Stats | `scikit-learn` (LinearRegression for trendlines), `dtaidistance` (DTW pattern matching), `hmmlearn` |
| LLM | `google-generativeai` (Gemini 1.5 Flash — Tier 2 strategy parser fallback) |
| Database | `pymongo` (MongoDB Atlas), `sqlite3` |
| Dashboard | `streamlit`, `plotly` |
| Alerts | `twilio` (WhatsApp), `requests` (Telegram) |
| Concurrency | `subprocess`, Python standard library |
| Config | `python-dotenv` |

---

## 📈 Ticker Universe

Covers **1000+ NSE-listed stocks** across large-cap, mid-cap, and small-cap segments including NIFTY 50 components (RELIANCE, TCS, INFY, SBIN, HDFC), sectoral picks (IRCTC, CGPOWER, SUZLON, ADANIGREEN), and high-liquidity small-caps — stored in `tickers.json` with batch assignments for parallel processing. Batches are auto-discovered at startup; adding a ticker is a one-line JSON edit.

---

## 🌐 Multi-User Web Platform (UserApp)

The **UserApp** is a production-ready multi-tenant web application that allows traders to:

- **Register & Authenticate**: Secure JWT-based authentication with bcrypt password hashing
- **Build Personal Strategies**: Define strategies in plain English with live parse preview
- **WhatsApp Integration**: OTP-based phone verification and personalized alerts (sub-30-second latency)
- **Signal History**: View personal alert feed with search and filter capabilities
- **Zero Server Access**: Users never need SSH or database access — everything through the web UI

**Tech Stack**: React 18 + Vite + Tailwind CSS (frontend), FastAPI + SQLite (backend)

**See [UserApp/README.md](UserApp/README.md) for complete documentation.**

---

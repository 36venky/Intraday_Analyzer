"""
StrategyEngine/runner.py
=========================
Plugs user-defined strategies into the Analyzer loop.

Called once per 15-minute cycle (same cadence as Regression, FiveEMA, etc.)
Loads all active strategies from DB, evaluates each against the relevant
tickers, fires WhatsApp alerts and stores signals on matches.

Usage in Analyzer.py
---------------------
    from StrategyEngine import run_user_strategies
    ...
    run_user_strategies()   # add this at the end of the Analyzer() function
"""

import logging
from datetime import datetime, time as dtime

import sys, os
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from .database   import load_strategies, update_last_triggered
from .evaluator  import evaluate
from .groups     import get_tickers_for_group

from Dependencies.Features.Messages  import send
from Dependencies.Features.Database  import store_signal
from Dependencies.Utils.Unique       import state

# =========================================================
# MARKET HOURS GUARD
# =========================================================

_MARKET_OPEN  = dtime(9, 15)
_MARKET_CLOSE = dtime(15, 15)

def _in_market_hours() -> bool:
    now = datetime.now()
    return now.weekday() <= 4 and _MARKET_OPEN <= now.time() <= _MARKET_CLOSE


# =========================================================
# ALERT FORMATTER
# =========================================================

def _format_alert(result: dict, strategy: dict) -> str:
    """
    Build a clear WhatsApp alert message from an evaluation result.

    Example output:
        🚨 Strategy Alert
        📌 My R² Strategy
        📈 IRCTC.NS → BUY
        ─────────────────
        ✅ r2 >= 0.90  (computed: 0.93)
        ✅ volume_ratio >= 1.5  (computed: 1.84)
        ─────────────────
        ⏰ 10:32  |  Group: NIFTY50
    """
    lines = [
        "🚨 *Strategy Alert*",
        f"📌 {strategy.get('name', 'User Strategy')}",
        f"{'📈' if result['signal'] == 'BUY' else '📉'} "
        f"*{result['ticker']}* → *{result['signal']}*",
        "─────────────────",
    ]

    for r in result.get("results", []):
        if r["passed"] is None:
            continue
        icon = "✅" if r["passed"] else "❌"
        computed_str = (
            f"{r['computed']:.4f}" if isinstance(r["computed"], float)
            else str(r["computed"])
        )
        lines.append(
            f"{icon} {r['indicator']} {r['operator']} {r['value']}  "
            f"(got: {computed_str})"
        )

    lines.append("─────────────────")
    lines.append(
        f"⏰ {datetime.now().strftime('%H:%M')}  |  "
        f"Group: {strategy.get('stock_group', 'ALL')}"
    )

    return "\n".join(lines)


# =========================================================
# PUBLIC API
# =========================================================

def run_user_strategies(tickers: list[str] = None) -> list[dict]:
    """
    Main entry point — evaluates all active user-defined strategies.

    Parameters
    ----------
    tickers : optional override ticker list; if None, each strategy
              uses its own stock_group to resolve tickers.

    Returns
    -------
    List of fired signal dicts (useful for logging / testing).
    """
    if not _in_market_hours():
        logging.debug("[Runner] Outside market hours — skipping user strategies.")
        return []

    strategies = load_strategies(active_only=True)

    if not strategies:
        logging.debug("[Runner] No active user strategies found.")
        return []

    fired: list[dict] = []

    for strategy_row in strategies:
        strategy_id   = strategy_row["id"]
        strategy_json = strategy_row["strategy_json"]
        strategy_name = strategy_row["name"]
        stock_group   = strategy_row.get("stock_group", "ALL")
        alert_ws      = bool(strategy_row.get("alert_whatsapp", 1))

        # Resolve tickers for this strategy
        scan_tickers = tickers if tickers else get_tickers_for_group(stock_group)

        logging.info(
            f"[Runner] Strategy '{strategy_name}' | "
            f"group={stock_group} | tickers={len(scan_tickers)}"
        )

        for ticker in scan_tickers:

            # Deduplication — one alert per strategy per ticker per session
            dedup_key = f"user_{strategy_id}"
            if state.has_fired(dedup_key, ticker, "FIRED"):
                continue

            try:
                result = evaluate(strategy_json, ticker)
            except Exception as e:
                logging.error(
                    f"[Runner] evaluate() failed for {ticker} / "
                    f"'{strategy_name}': {e}",
                    exc_info=True,
                )
                continue

            if not result["triggered"] or not result["signal"]:
                continue

            # ── Signal fired ──────────────────────────────
            state.record(dedup_key, ticker, "FIRED")
            update_last_triggered(strategy_id)

            # Store in signals DB (same table as built-in strategies)
            store_signal(
                strategy = f"user_{strategy_id}",
                ticker   = ticker,
                signal   = result["signal"],
                strategy_name = strategy_name,
                group    = stock_group,
                reason   = result["reason"],
            )

            # WhatsApp alert
            if alert_ws:
                message = _format_alert(result, {
                    **strategy_json,
                    "name"        : strategy_name,
                    "stock_group" : stock_group,
                })
                send(message)
                logging.info(
                    f"[Runner] 📤 WhatsApp sent | "
                    f"'{strategy_name}' | {ticker} → {result['signal']}"
                )

            fired.append({
                "strategy"  : strategy_name,
                "ticker"    : ticker,
                "signal"    : result["signal"],
                "timestamp" : datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            })

            logging.info(
                f"[Runner] ✅ FIRED | '{strategy_name}' | "
                f"{ticker} → {result['signal']} | {result['reason']}"
            )

    if fired:
        logging.info(f"[Runner] Total signals fired this cycle: {len(fired)}")

    return fired


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    from Data_Manager import Download, download_daily_all

    tickers = ["IRCTC.NS", "TCS.NS", "INFY.NS"]
    print(f"Downloading data for {tickers}...")
    download_daily_all(tickers)
    Download(tickers)

    # Insert a test strategy directly for the trail run
    from .database import save_strategy
    from .parser   import parse_strategy

    raw   = "r2 above 0.80 and volume ratio greater than 1.2, buy"
    parsed = parse_strategy(raw, name="Trail Run Strategy", auto_fallback=False)

    sid = save_strategy(
        name          = "Trail Run Strategy",
        raw_text      = raw,
        strategy_json = parsed,
        stock_group   = "CUSTOM",
        alert_whatsapp= False,   # don't send real WhatsApp in trail run
    )
    print(f"Inserted test strategy id={sid}")

    fired = run_user_strategies(tickers=tickers)
    print(f"\nFired signals: {len(fired)}")
    for f in fired:
        print(f"  {f['ticker']} → {f['signal']} ({f['strategy']})")

    # Cleanup
    from .database import delete_strategy
    delete_strategy(sid)
    print("Cleaned up test strategy.")

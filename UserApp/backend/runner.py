"""
UserApp/backend/runner.py
===========================
Multi-user strategy runner.

Called from Analyzer.py at the end of each 15-minute cycle
(same place as the legacy run_user_strategies()).

For every active user strategy:
  1. Evaluates it against the relevant tickers
  2. If triggered → records signal in user_signals.db
  3. If alert_whatsapp=1 and user has a verified number → sends WhatsApp

This runner is INDEPENDENT of the legacy StrategyEngine/runner.py.
Both can coexist — the legacy runner handles strategies saved via the
old Streamlit dashboard, this one handles multi-user web app strategies.
"""

import logging
import sys
import os
from datetime import datetime, time as dtime

_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from StrategyEngine.evaluator import evaluate
from StrategyEngine.groups    import get_tickers_for_group
from Dependencies.Utils.Unique import state

from .db.strategies import load_all_active, update_last_triggered
from .db.signals    import record_signal
from .db.users      import get_user_by_id
from .core.whatsapp import send_whatsapp

# ── Market hours guard ────────────────────────────────────
_OPEN  = dtime(9, 15)
_CLOSE = dtime(15, 15)

def _in_market_hours() -> bool:
    now = datetime.now()
    return now.weekday() <= 4 and _OPEN <= now.time() <= _CLOSE


# ── Alert formatter ───────────────────────────────────────
def _format_alert(result: dict, strategy_name: str, stock_group: str) -> str:
    lines = [
        "🚨 *Strategy Alert — Intraday Analyzer*",
        f"📌 {strategy_name}",
        f"{'📈' if result['signal'] == 'BUY' else '📉'} "
        f"*{result['ticker']}* → *{result['signal']}*",
        "─────────────────",
    ]
    for r in result.get("results", []):
        if r["passed"] is None:
            continue
        icon = "✅" if r["passed"] else "❌"
        comp = f"{r['computed']:.4f}" if isinstance(r["computed"], float) else str(r["computed"])
        lines.append(f"{icon} {r['indicator']} {r['operator']} {r['value']}  (got: {comp})")

    lines += [
        "─────────────────",
        f"⏰ {datetime.now().strftime('%H:%M')}  |  Group: {stock_group}",
    ]
    return "\n".join(lines)


# ── Public API ────────────────────────────────────────────
def run_user_app_strategies(tickers: list[str] = None) -> list[dict]:
    """
    Evaluate all active user-app strategies.
    Called once per 15-minute candle from Analyzer.py.

    Parameters
    ----------
    tickers : optional override — if None each strategy uses its own group

    Returns list of fired signal dicts (for logging).
    """
    if not _in_market_hours():
        logging.debug("[UserRunner] Outside market hours — skipped.")
        return []

    strategies = load_all_active()
    if not strategies:
        return []

    fired: list[dict] = []

    for strat in strategies:
        strat_id    = strat["id"]
        user_id     = strat["user_id"]
        strat_name  = strat["name"]
        strat_json  = strat["strategy_json"]
        stock_group = strat.get("stock_group", "ALL")
        alert_ws    = bool(strat.get("alert_whatsapp", 1))

        scan_tickers = tickers or get_tickers_for_group(stock_group)

        # Fetch user once (for WhatsApp number)
        user = get_user_by_id(user_id)
        if not user:
            continue
        wa_number   = user.get("whatsapp_number")
        wa_verified = bool(user.get("is_verified", 0))

        for ticker in scan_tickers:
            dedup_key = f"userapp_{strat_id}"
            if state.has_fired(dedup_key, ticker, "FIRED"):
                continue

            try:
                result = evaluate(strat_json, ticker)
            except Exception as e:
                logging.error(f"[UserRunner] evaluate failed {ticker}/{strat_name}: {e}")
                continue

            if not result["triggered"] or not result["signal"]:
                continue

            # ── Signal fired ──────────────────────────────
            state.record(dedup_key, ticker, "FIRED")
            update_last_triggered(strat_id)

            record_signal(
                user_id       = user_id,
                strategy_id   = strat_id,
                strategy_name = strat_name,
                ticker        = ticker,
                signal        = result["signal"],
                reason        = result["reason"],
            )

            if alert_ws and wa_number and wa_verified:
                msg = _format_alert(result, strat_name, stock_group)
                send_whatsapp(wa_number, msg)

            fired.append({
                "user_id"  : user_id,
                "strategy" : strat_name,
                "ticker"   : ticker,
                "signal"   : result["signal"],
            })
            logging.info(
                f"[UserRunner] FIRED | user={user_id} | "
                f"'{strat_name}' | {ticker} → {result['signal']}"
            )

    return fired

"""
StrategyEngine/evaluator.py
============================
Evaluates a parsed strategy JSON against a live ticker at runtime.

For each condition in the strategy, computes the indicator value from
MARKET_DATA and checks it against the operator + value from the condition.
Combines all results using the strategy's condition_logic (AND / OR).

This module is pure computation — no file I/O, no DB, no alerts.
All side effects (writing signals, sending WhatsApp) happen in runner.py.

Indicator → function mapping
-----------------------------
Each indicator name maps to a function in this module that:
  - Takes a ticker string
  - Returns a float, bool, or string
  - Returns None if data is unavailable

Adding new indicators: add a function below and register it in
_INDICATOR_REGISTRY at the bottom of the file.
"""

import logging
import math
from datetime import datetime
from typing import Optional, Any

# =========================================================
# PROJECT IMPORTS
# =========================================================

import sys, os
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from Data_Manager                     import get_data
from Dictionary.Indicators.EMA        import EMA
from Dictionary.Indicators.VWAP       import VWAP
from Dictionary.Indicators.Volume     import volume_ratio
from Dictionary.Structure.Highs_Lows  import (
    get_confirmed_swings, get_common_ranges,
    build_swing_zones, previous_day_levels,
)
from Dependencies.Utils.Fluctuation   import is_fluctuation
from Dependencies.Utils.Smooth        import smooth
from Dependencies.Utils.Percent       import candle_breakdown

try:
    from Dictionary.Indicators.RSI import RSI
    _HAS_RSI = True
except ImportError:
    _HAS_RSI = False

# =========================================================
# INDICATOR COMPUTE FUNCTIONS
# =========================================================

def _get_r2(ticker: str) -> Optional[float]:
    return is_fluctuation(ticker)


def _get_volume_ratio(ticker: str) -> Optional[float]:
    vol = volume_ratio(ticker)
    return float(vol[0]) if vol is not None else None


def _get_smooth_dist(ticker: str) -> Optional[float]:
    dist = smooth(ticker)
    return float(dist) if dist else None


def _get_rsi(ticker: str) -> Optional[float]:
    if not _HAS_RSI:
        return None
    s = RSI(ticker, 14, "15m")
    if s is None or s.empty:
        return None
    return float(s.iloc[-1])


def _get_ema(ticker: str, length: int) -> Optional[float]:
    s = EMA(ticker, length, "15m")
    if s is None or s.empty:
        return None
    return float(s.iloc[-1])


def _get_vwap(ticker: str) -> Optional[float]:
    s = VWAP(ticker, "15m")
    if s is None or s.empty:
        return None
    return float(s.iloc[-1])


def _get_price(ticker: str) -> Optional[float]:
    df = get_data(ticker, "15m")
    if df is None or df.empty:
        return None
    return float(df["Close"].iloc[-1])


def _get_price_vs_vwap(ticker: str) -> Optional[float]:
    """Returns price - vwap. Positive = above VWAP, negative = below."""
    price = _get_price(ticker)
    vwap  = _get_vwap(ticker)
    if price is None or vwap is None:
        return None
    return price - vwap


def _get_ema5_vs_vwap(ticker: str) -> Optional[float]:
    """Returns ema5 - vwap. Positive = EMA above VWAP."""
    ema5 = _get_ema(ticker, 5)
    vwap = _get_vwap(ticker)
    if ema5 is None or vwap is None:
        return None
    return ema5 - vwap


def _get_price_vs_pdh(ticker: str) -> Optional[float]:
    """Returns (price - PDH) / PDH as percentage distance."""
    pdh, _ = previous_day_levels(ticker)
    price  = _get_price(ticker)
    if pdh is None or price is None:
        return None
    return (price - pdh) / pdh * 100


def _get_price_vs_pdl(ticker: str) -> Optional[float]:
    """Returns (price - PDL) / PDL as percentage distance."""
    _, pdl = previous_day_levels(ticker)
    price  = _get_price(ticker)
    if pdl is None or price is None:
        return None
    return (price - pdl) / pdl * 100


def _get_price_vs_4h_level(ticker: str, level_type: str) -> Optional[float]:
    """
    Returns % distance from price to nearest 4h resistance or support.
    Positive = above the level, negative = below.
    level_type: "resistance" or "support"
    """
    df = get_data(ticker, "4h")
    if df is None or df.empty:
        return None

    price = _get_price(ticker)
    if price is None:
        return None

    swings = get_confirmed_swings(df, window=3, significance=0.005, confirm_pct=0.01)
    if not swings:
        return None

    ranges = get_common_ranges(swings)
    levels = ranges.get("highs" if level_type == "resistance" else "lows", [])
    if not levels:
        return None

    nearest = min(levels, key=lambda l: abs(l - price))
    return (price - nearest) / nearest * 100


def _get_candle_body_pct(ticker: str) -> Optional[float]:
    df = get_data(ticker, "15m")
    if df is None or df.empty:
        return None
    row = df.iloc[-1]
    bd  = candle_breakdown(row["Open"], row["High"], row["Low"], row["Close"])
    return bd.body_pct


def _get_candle_upper_wick(ticker: str) -> Optional[float]:
    df = get_data(ticker, "15m")
    if df is None or df.empty:
        return None
    row = df.iloc[-1]
    bd  = candle_breakdown(row["Open"], row["High"], row["Low"], row["Close"])
    return bd.upper_wick_pct


def _get_candle_lower_wick(ticker: str) -> Optional[float]:
    df = get_data(ticker, "15m")
    if df is None or df.empty:
        return None
    row = df.iloc[-1]
    bd  = candle_breakdown(row["Open"], row["High"], row["Low"], row["Close"])
    return bd.lower_wick_pct


def _get_candle_direction(ticker: str) -> Optional[str]:
    df = get_data(ticker, "15m")
    if df is None or df.empty:
        return None
    row = df.iloc[-1]
    return "bullish" if float(row["Close"]) > float(row["Open"]) else "bearish"


def _get_ema_cross(ticker: str) -> Optional[str]:
    """
    Detects EMA5/EMA21 crossover on 15m.
    Returns 'bullish', 'bearish', or 'none'.
    """
    df = get_data(ticker, "15m")
    if df is None or len(df) < 3:
        return None

    ema5  = EMA(ticker, 5,  "15m")
    ema21 = EMA(ticker, 21, "15m")
    if ema5.empty or ema21.empty or len(ema5) < 2 or len(ema21) < 2:
        return None

    prev_above = float(ema5.iloc[-2]) > float(ema21.iloc[-2])
    curr_above = float(ema5.iloc[-1]) > float(ema21.iloc[-1])

    if not prev_above and curr_above:
        return "bullish"
    if prev_above and not curr_above:
        return "bearish"
    return "none"


def _get_session_time(ticker: str) -> Optional[str]:
    """Returns current time as HH:MM string for session-time conditions."""
    return datetime.now().strftime("%H:%M")


# =========================================================
# SPECIAL OPERATOR HANDLERS
# =========================================================

def _eval_zone(ticker: str, condition: dict) -> Optional[bool]:
    """
    Checks if price is inside / above / below a swing zone on 15m.
    operator: in_zone | above_zone | below_zone
    """
    df = get_data(ticker, "15m")
    if df is None or df.empty:
        return None

    price  = float(df["Close"].iloc[-1])
    swings = get_confirmed_swings(df, window=3, significance=0.005, confirm_pct=0.01)
    zones  = build_swing_zones(df, swings)

    # Use the most recent unbroken zone
    active_zones = [z for z in zones if not z["broken"]]
    if not active_zones:
        return None

    zone = active_zones[-1]
    op   = condition["operator"]

    if op == "in_zone":
        return zone["bottom"] <= price <= zone["top"]
    if op == "above_zone":
        return price > zone["top"]
    if op == "below_zone":
        return price < zone["bottom"]

    return None


def _eval_near_level(ticker: str, condition: dict) -> Optional[bool]:
    """
    Checks if price is within 0.3% of the nearest 4h swing level.
    """
    df = get_data(ticker, "4h")
    if df is None or df.empty:
        return None

    price = _get_price(ticker)
    if price is None:
        return None

    swings = get_confirmed_swings(df, window=3, significance=0.005, confirm_pct=0.01)
    ranges = get_common_ranges(swings)
    all_levels = ranges.get("highs", []) + ranges.get("lows", [])
    if not all_levels:
        return None

    nearest   = min(all_levels, key=lambda l: abs(l - price))
    proximity = abs(price - nearest) / nearest
    return proximity <= 0.003     # 0.3% threshold


def _eval_line_interaction(ticker: str, condition: dict) -> Optional[bool]:
    """
    Handles: broke_above, broke_below, crossed_above, crossed_below,
             swept, bounced, rejected, held, retested
    Uses the most recent relevant level (PDH/PDL or 4h swings).
    """
    df = get_data(ticker, "15m")
    if df is None or len(df) < 2:
        return None

    curr_close = float(df["Close"].iloc[-1])
    prev_close = float(df["Close"].iloc[-2])
    curr_high  = float(df["High"].iloc[-1])
    curr_low   = float(df["Low"].iloc[-1])
    op         = condition["operator"]

    # Get the reference level
    pdh, pdl = previous_day_levels(ticker)

    # Determine which level to use based on condition indicator
    indicator = condition.get("indicator", "price_level")
    if "pdh" in indicator or "resistance" in indicator:
        level = pdh
    elif "pdl" in indicator or "support" in indicator:
        level = pdl
    else:
        # Use the nearest 4h level
        df_4h  = get_data(ticker, "4h")
        level  = None
        if df_4h is not None and not df_4h.empty:
            swings = get_confirmed_swings(df_4h, window=3, significance=0.005, confirm_pct=0.01)
            ranges = get_common_ranges(swings)
            all_levels = ranges.get("highs", []) + ranges.get("lows", [])
            if all_levels:
                level = min(all_levels, key=lambda l: abs(l - curr_close))

    if level is None:
        return None

    if op == "broke_above":
        return prev_close <= level < curr_close

    if op == "broke_below":
        return prev_close >= level > curr_close

    if op == "crossed_above":
        return prev_close < level <= curr_close

    if op == "crossed_below":
        return prev_close > level >= curr_close

    if op == "swept":
        # Wick crossed but close stayed on the same side
        swept_up   = curr_high > level and curr_close < level
        swept_down = curr_low  < level and curr_close > level
        return swept_up or swept_down

    if op == "bounced":
        near    = abs(curr_low - level) / level <= 0.003
        bullish = curr_close > float(df["Open"].iloc[-1])
        return near and bullish

    if op == "rejected":
        near    = abs(curr_high - level) / level <= 0.003
        bearish = curr_close < float(df["Open"].iloc[-1])
        return near and bearish

    if op == "held":
        near   = abs(curr_close - level) / level <= 0.003
        return near

    if op == "retested":
        # Previously broke the level — now back near it
        near = abs(curr_close - level) / level <= 0.005
        return near

    return None


def _eval_session_time(condition: dict) -> Optional[bool]:
    """Evaluate session_time condition against current time."""
    now_str = datetime.now().strftime("%H:%M")
    op      = condition.get("operator")
    val     = condition.get("value", "")

    if op == "<=" :
        return now_str <= str(val)
    if op == ">=" :
        return now_str >= str(val)
    if op == "<"  :
        return now_str < str(val)
    if op == ">"  :
        return now_str > str(val)
    if op == "==" :
        return now_str == str(val)

    return None


# =========================================================
# INDICATOR REGISTRY
# =========================================================

_INDICATOR_REGISTRY: dict[str, callable] = {
    "r2"                       : _get_r2,
    "volume_ratio"             : _get_volume_ratio,
    "smooth_dist"              : _get_smooth_dist,
    "rsi"                      : _get_rsi,
    "ema_5"                    : lambda t: _get_ema(t, 5),
    "ema_9"                    : lambda t: _get_ema(t, 9),
    "ema_21"                   : lambda t: _get_ema(t, 21),
    "vwap"                     : _get_vwap,
    "price_vs_vwap"            : _get_price_vs_vwap,
    "ema5_vs_vwap"             : _get_ema5_vs_vwap,
    "price_vs_pdh"             : _get_price_vs_pdh,
    "price_vs_pdl"             : _get_price_vs_pdl,
    "price_vs_4h_resistance"   : lambda t: _get_price_vs_4h_level(t, "resistance"),
    "price_vs_4h_support"      : lambda t: _get_price_vs_4h_level(t, "support"),
    "candle_body_pct"          : _get_candle_body_pct,
    "candle_upper_wick"        : _get_candle_upper_wick,
    "candle_lower_wick"        : _get_candle_lower_wick,
    "candle_direction"         : _get_candle_direction,
    "ema_cross"                : _get_ema_cross,
    "price"                    : _get_price,
    "session_time"             : _get_session_time,
}

# Operators that require special handling (not simple numeric compare)
_SPECIAL_OPERATORS = {
    "in_zone", "above_zone", "below_zone",
    "near_level",
    "broke_above", "broke_below",
    "crossed_above", "crossed_below",
    "swept", "bounced", "rejected", "retested", "held",
}


# =========================================================
# SINGLE CONDITION EVALUATOR
# =========================================================

def _eval_condition(ticker: str, condition: dict) -> Optional[bool]:
    """
    Evaluate one condition against the live ticker.
    Returns True / False / None (None = data unavailable).
    """
    indicator = condition.get("indicator")
    operator  = condition.get("operator")
    value     = condition.get("value")

    if not indicator or not operator:
        logging.warning(f"[Evaluator] Incomplete condition: {condition}")
        return None

    # ── Special operators ─────────────────────────────────
    if operator in {"in_zone", "above_zone", "below_zone"}:
        return _eval_zone(ticker, condition)

    if operator == "near_level":
        return _eval_near_level(ticker, condition)

    if operator in {
        "broke_above", "broke_below", "crossed_above", "crossed_below",
        "swept", "bounced", "rejected", "retested", "held",
    }:
        return _eval_line_interaction(ticker, condition)

    if indicator == "session_time":
        return _eval_session_time(condition)

    # ── Numeric / string comparison ───────────────────────
    compute_fn = _INDICATOR_REGISTRY.get(indicator)
    if compute_fn is None:
        logging.warning(f"[Evaluator] Unknown indicator: '{indicator}'")
        return None

    computed = compute_fn(ticker)
    if computed is None:
        logging.debug(f"[Evaluator] {ticker}: '{indicator}' returned None (no data).")
        return None

    # String comparison (e.g. candle_direction == "bullish")
    if isinstance(computed, str):
        return computed == str(value)

    # Numeric comparison
    try:
        val = float(value)
    except (TypeError, ValueError):
        logging.warning(f"[Evaluator] Non-numeric value '{value}' for '{indicator}'")
        return None

    if math.isnan(float(computed)):
        return None

    computed = float(computed)

    if operator == ">":   return computed >  val
    if operator == "<":   return computed <  val
    if operator == ">=":  return computed >= val
    if operator == "<=":  return computed <= val
    if operator == "==":  return computed == val

    logging.warning(f"[Evaluator] Unknown operator: '{operator}'")
    return None


# =========================================================
# PUBLIC API
# =========================================================

def evaluate(strategy: dict, ticker: str) -> dict:
    """
    Evaluate a parsed strategy dict against a live ticker.

    Parameters
    ----------
    strategy : output of parse_strategy() or a saved strategy from DB
    ticker   : NSE symbol e.g. "IRCTC.NS"

    Returns
    -------
    {
        "ticker"    : str,
        "strategy"  : str,          # strategy name
        "signal"    : str | None,   # "BUY" | "SELL" | None
        "triggered" : bool,         # True if all/any conditions met
        "results"   : [             # per-condition breakdown
            {
                "indicator" : str,
                "operator"  : str,
                "value"     : any,
                "computed"  : any,  # actual value from data
                "passed"    : bool | None,
            }
        ],
        "reason"    : str,          # human-readable summary
    }
    """
    conditions = [
        c for c in strategy.get("conditions", [])
        if c.get("status") in ("parsed", "llm_fixed")
    ]
    logic  = strategy.get("condition_logic", "AND")
    signal = strategy.get("signal")

    if not conditions:
        return {
            "ticker"    : ticker,
            "strategy"  : strategy.get("name", "?"),
            "signal"    : signal,
            "triggered" : False,
            "results"   : [],
            "reason"    : "No valid conditions to evaluate.",
        }

    results = []
    for condition in conditions:
        passed   = _eval_condition(ticker, condition)
        computed = None

        # Re-fetch computed value for reporting
        ind = condition.get("indicator")
        if ind and ind in _INDICATOR_REGISTRY:
            try:
                computed = _INDICATOR_REGISTRY[ind](ticker)
            except Exception:
                pass

        results.append({
            "indicator" : ind,
            "operator"  : condition.get("operator"),
            "value"     : condition.get("value"),
            "computed"  : computed,
            "passed"    : passed,
        })

    # Filter out None (data unavailable) for logic evaluation
    definite = [r for r in results if r["passed"] is not None]

    if not definite:
        triggered = False
        reason    = "Insufficient data for all conditions."
    elif logic == "AND":
        triggered = all(r["passed"] for r in definite)
        passed_n  = sum(1 for r in definite if r["passed"])
        reason    = f"{passed_n}/{len(definite)} conditions met (AND logic)."
    else:  # OR
        triggered = any(r["passed"] for r in definite)
        passed_n  = sum(1 for r in definite if r["passed"])
        reason    = f"{passed_n}/{len(definite)} conditions met (OR logic)."

    logging.info(
        f"[Evaluator] {ticker} | '{strategy.get('name')}' | "
        f"triggered={triggered} | signal={signal} | {reason}"
    )

    return {
        "ticker"    : ticker,
        "strategy"  : strategy.get("name", "?"),
        "signal"    : signal if triggered else None,
        "triggered" : triggered,
        "results"   : results,
        "reason"    : reason,
    }


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    from Data_Manager import Download, download_daily_all

    tickers = ["IRCTC.NS", "TCS.NS"]
    Download(tickers)
    download_daily_all(tickers)

    test_strategy = {
        "name"            : "Test Strategy",
        "condition_logic" : "AND",
        "signal"          : "BUY",
        "conditions"      : [
            {"indicator": "r2",           "operator": ">=", "value": 0.80, "status": "parsed"},
            {"indicator": "volume_ratio", "operator": ">=", "value": 1.2,  "status": "parsed"},
        ],
    }

    for ticker in tickers:
        result = evaluate(test_strategy, ticker)
        icon   = "🟢" if result["triggered"] else "🔴"
        print(f"\n{icon} {ticker} | triggered={result['triggered']} | signal={result['signal']}")
        print(f"   {result['reason']}")
        for r in result["results"]:
            ok = "✅" if r["passed"] else ("⚠️" if r["passed"] is None else "❌")
            print(f"   {ok}  {r['indicator']} {r['operator']} {r['value']}  "
                  f"(computed: {r['computed']})")

"""
Strategy/Liquid.py
==================
Liquidity/Momentum Strategy

Detects significant intraday moves (5%+ from previous day close) with strong trends.

Signal Conditions:
1. Latest 15m candle close is ≥5% away from previous day close (bull or bear)
2. R² > 0.5 (strong trend confirmation)

Signals:
- BUY: Close 5%+ above previous day close (bullish momentum)
- SELL: Close 5%+ below previous day close (bearish momentum)
"""

import logging
import os
import sys
from datetime import datetime, date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from Data_Manager import get_data
from Data_Manager.data import MARKET_DATA
from Dependencies.Utils.Fluctuation import is_fluctuation
from Dependencies.Utils.SignalFormatter import format_signal_line, format_signal_meta
from Dependencies.Features import store_signal, state
from Dependencies.Utils import write

_STRATEGY = "liquid"

# =========================================================
# HELPERS
# =========================================================

def _get_previous_day_close(ticker: str) -> float | None:
    """
    Get yesterday's 1d candle close price.
    
    Returns
    -------
    float | None
        Previous day close price, or None if unavailable
    """
    try:
        # Get 1d data
        df_1d = get_data(ticker, "1d")
        
        if df_1d is None or df_1d.empty or len(df_1d) < 2:
            logging.debug(f"[{_STRATEGY}] {ticker}: Insufficient 1d data for prev day close")
            return None
        
        # Get yesterday's close (second-to-last candle)
        prev_close = float(df_1d["Close"].iloc[-2])
        
        logging.debug(f"[{_STRATEGY}] {ticker}: Previous day close = {prev_close:.2f}")
        return prev_close
    
    except Exception as e:
        logging.error(f"[{_STRATEGY}] {ticker}: Error getting prev day close: {e}")
        return None


def _check_liquid_move(current_close: float, prev_day_close: float, threshold: float = 0.05) -> tuple[bool, str, float]:
    """
    Check if current close has moved ≥5% from previous day close.
    
    Parameters
    ----------
    current_close   : Latest 15m candle close
    prev_day_close  : Yesterday's 1d close
    threshold       : Percentage threshold (default 0.05 = 5%)
    
    Returns
    -------
    (signal_triggered, signal_type, gain_pct)
        signal_triggered: True if ≥5% move detected
        signal_type: "BUY" (up 5%+) or "SELL" (down 5%+) or None
        gain_pct: Actual percentage change
    """
    # Calculate percentage change
    change_pct = (current_close - prev_day_close) / prev_day_close
    
    # Check if move is ≥5% in either direction
    if change_pct >= threshold:
        return True, "BUY", change_pct
    elif change_pct <= -threshold:
        return True, "SELL", change_pct
    else:
        return False, None, change_pct


# =========================================================
# MAIN STRATEGY FUNCTION
# =========================================================

def Liquid(ticker: str) -> None:
    """
    Liquidity/Momentum Strategy
    
    Detects when 15m candle closes ≥5% away from previous day close
    with strong trend confirmation (R² > 0.5).
    
    Logic
    -----
    1. Get yesterday's 1d close
    2. Get latest 15m close
    3. Calculate % change
    4. If |change| ≥ 5% AND R² > 0.5:
       - Generate BUY signal (up 5%+)
       - Generate SELL signal (down 5%+)
    
    One signal per ticker per day (deduplication via state).
    """
    # ── Deduplication early exit ──────────────────────────
    if state.has_fired(_STRATEGY, ticker, "BUY") or \
       state.has_fired(_STRATEGY, ticker, "SELL"):
        return
    
    # ── R² filter: Check trend strength ───────────────────
    r2 = is_fluctuation(ticker)
    
    if r2 is None or r2 == 0 or r2 == 1 or r2 <= 0.50:
        logging.debug(
            f"[{_STRATEGY}] {ticker}: R² check failed (r2={r2}) — skip."
        )
        return
    
    # ── Get previous day close ────────────────────────────
    prev_day_close = _get_previous_day_close(ticker)
    
    if prev_day_close is None:
        return
    
    # ── Get today's 15m data ──────────────────────────────
    df_15m = get_data(ticker, "15m")
    
    if df_15m is None or df_15m.empty:
        logging.debug(f"[{_STRATEGY}] {ticker}: No 15m data — skip.")
        return
    
    # Filter to today's candles only
    today = date.today()
    df_today = df_15m[df_15m.index.date == today]
    
    if df_today.empty:
        logging.debug(f"[{_STRATEGY}] {ticker}: No 15m data for today — skip.")
        return
    
    # Get latest candle
    latest_candle = df_today.iloc[-1]
    current_close = float(latest_candle["Close"])
    candle_time = latest_candle.name.strftime("%Y-%m-%d %H:%M:%S")
    
    # ── Check for 5% move ─────────────────────────────────
    triggered, signal, gain_pct = _check_liquid_move(current_close, prev_day_close)
    
    if not triggered:
        logging.debug(
            f"[{_STRATEGY}] {ticker}: Move too small "
            f"({gain_pct:.2%}) — threshold is ±5%."
        )
        return
    
    # ── Signal confirmed ──────────────────────────────────
    state.record(_STRATEGY, ticker, signal)
    
    # Prepare signal data
    strategy_data = (
        f"{signal},"
        f"prev_close={prev_day_close:.2f},"
        f"current_close={current_close:.2f},"
        f"gain_pct={gain_pct:.2%}"
    )
    
    # Write to file (with standard format: ticker at end)
    line = format_signal_line(ticker, candle_time, strategy_data)
    write("Liquid.txt", line)
    
    # Store in database
    meta = format_signal_meta(
        ticker,
        {
            "signal": signal,
            "prev_day_close": prev_day_close,
            "current_close": current_close,
            "gain_pct": round(gain_pct * 100, 2),  # Store as percentage
            "candle_time": candle_time
        }
    )
    
    store_signal(_STRATEGY, ticker, signal, **meta)
    
    logging.info(
        f"[{_STRATEGY}] {ticker} | {signal} signal | "
        f"prev={prev_day_close:.2f} → curr={current_close:.2f} "
        f"({gain_pct:+.2%}) | R²={r2:.2f}"
    )


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    from Data_Manager import Download, download_daily_all, get_ticker
    from Dependencies.Utils.Write import _write_queue
    
    # Test with a few tickers
    tickers = get_ticker(10)
    print(f"Testing Liquid strategy with {len(tickers)} tickers...")
    
    # Download data
    print("\nDownloading data...")
    download_daily_all(tickers)  # For prev day close
    Download(tickers)            # For 15m data
    print("✅ Data downloaded\n")
    
    # Run strategy
    print("Running Liquid strategy...")
    print("-" * 70)
    
    signals_found = 0
    for ticker in tickers:
        Liquid(ticker)
        if state.has_fired(_STRATEGY, ticker, "BUY") or \
           state.has_fired(_STRATEGY, ticker, "SELL"):
            signals_found += 1
    
    # Wait for async writes
    _write_queue.join()
    
    print("-" * 70)
    print(f"\n✅ Done! {signals_found} signal(s) found.")
    print("Check Signals/Liquid.txt for results.")

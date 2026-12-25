import logging
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from Data_Manager import get_data
from Dictionary.Structure.Highs_Lows import previous_day_levels
from Dictionary.Structure.Simmilar import is_sweeping
from Dependencies.Features import store_signal
from Dependencies.Utils import write, state
from Dependencies.Utils.SignalFormatter import get_standard_metrics, format_signal_line, format_signal_meta

_STRATEGY = "opening_sweep"

# =========================================================
# HELPERS
# =========================================================

def _check_opening_condition(df_today, pdh: float, pdl: float) -> tuple[bool, float]:
    """
    Check if first candle of the day opens between PDH and PDL.
    
    Returns
    -------
    (condition_met, first_open)
        condition_met: True if PDL < first_open < PDH
        first_open: The open price of first candle
    """
    if df_today.empty:
        return False, 0.0
    
    first_candle = df_today.iloc[0]
    first_open = float(first_candle["Open"])
    
    # Check if open is trapped between PDL and PDH
    condition_met = pdl < first_open < pdh
    
    logging.debug(
        f"[OpeningSweep] First candle open={first_open:.2f} | "
        f"PDL={pdl:.2f} < open < PDH={pdh:.2f} ? {condition_met}"
    )
    
    return condition_met, first_open


def _scan_for_sweeps(df_today, pdh: float, pdl: float) -> dict | None:
    """
    Scan all today's 15m candles for sweeps of PDH or PDL.
    
    Returns
    -------
    dict with sweep details or None if no sweep found:
        {
            "sweep_type": "PDH" or "PDL",
            "signal": "SELL" or "BUY",
            "level": float,
            "candle_idx": int,
            "candle_time": str,
            "breakout_high": float,
            "breakout_low": float,
            "breakout_close": float,
        }
    """
    if df_today.empty or len(df_today) < 2:
        return None
    
    # Scan each candle for potential sweep
    for i in range(len(df_today) - 1):  # -1 because is_sweeping needs next candle
        candle = df_today.iloc[i]
        high = float(candle["High"])
        low = float(candle["Low"])
        close = float(candle["Close"])
        
        # Check for PDH sweep (high broken above)
        if high > pdh:
            if is_sweeping(level=pdh, breakout_candle_idx=i, df=df_today):
                candle_time = candle.name.strftime("%H:%M")
                logging.info(
                    f"[OpeningSweep] PDH SWEEP detected at {candle_time} | "
                    f"PDH={pdh:.2f} high={high:.2f}"
                )
                return {
                    "sweep_type": "PDH",
                    "signal": "SELL",  # Bearish - failed breakout above
                    "level": pdh,
                    "candle_idx": i,
                    "candle_time": candle_time,
                    "breakout_high": high,
                    "breakout_low": low,
                    "breakout_close": close,
                }
        
        # Check for PDL sweep (low broken below)
        if low < pdl:
            if is_sweeping(level=pdl, breakout_candle_idx=i, df=df_today):
                candle_time = candle.name.strftime("%H:%M")
                logging.info(
                    f"[OpeningSweep] PDL SWEEP detected at {candle_time} | "
                    f"PDL={pdl:.2f} low={low:.2f}"
                )
                return {
                    "sweep_type": "PDL",
                    "signal": "BUY",  # Bullish - failed breakout below
                    "level": pdl,
                    "candle_idx": i,
                    "candle_time": candle_time,
                    "breakout_high": high,
                    "breakout_low": low,
                    "breakout_close": close,
                }
    
    return None


# =========================================================
# PUBLIC API
# =========================================================

def OpeningSweep(ticker: str) -> None:
    """
    Opening Sweep strategy — detects liquidity sweeps of previous day levels
    when price opens trapped between PDH and PDL.
    
    Logic
    -----
    1. Get Previous Day High (PDH) and Previous Day Low (PDL)
    2. Check if first 15m candle opens between PDL < open < PDH
    3. If yes, scan all 15m candles during the day for sweeps
    4. Generate signals:
       - PDH sweep (failed breakout above) → SELL signal
       - PDL sweep (failed breakout below) → BUY signal
    
    Uses is_sweeping() from Simmilar.py to confirm sweep:
    - Breakout candle pierces the level
    - Next candle closes back on opposite side (liquidity grab confirmation)
    
    One signal per ticker per day (deduplication via state).
    """
    # ── Deduplication early exit ──────────────────────────
    if state.has_fired(_STRATEGY, ticker, "BUY") or \
       state.has_fired(_STRATEGY, ticker, "SELL"):
        return
    
    # ── Get PDH/PDL ───────────────────────────────────────
    pdh, pdl = previous_day_levels(ticker)
    
    if pdh is None or pdl is None:
        logging.debug(f"[OpeningSweep] {ticker}: PDH/PDL unavailable — skip.")
        return
    
    if pdh <= pdl:
        logging.warning(f"[OpeningSweep] {ticker}: Invalid PDH={pdh:.2f} <= PDL={pdl:.2f} — skip.")
        return
    
    # ── Fetch 15m data ────────────────────────────────────
    df = get_data(ticker, "15m")
    if df is None or df.empty:
        logging.debug(f"[OpeningSweep] {ticker}: No 15m data — skip.")
        return
    
    # ── Restrict to today's session ──────────────────────
    from datetime import date
    today = date.today()
    df_today = df[df.index.date == today]
    
    if df_today.empty or len(df_today) < 2:
        logging.debug(f"[OpeningSweep] {ticker}: Insufficient today's data — skip.")
        return
    
    # ── Phase 1: Check opening condition ──────────────────
    opens_between, first_open = _check_opening_condition(df_today, pdh, pdl)
    
    if not opens_between:
        logging.debug(
            f"[OpeningSweep] {ticker}: First candle open {first_open:.2f} "
            f"not between PDL {pdl:.2f} and PDH {pdh:.2f} — skip."
        )
        return
    
    # ── Phase 2: Scan for sweeps ──────────────────────────
    sweep = _scan_for_sweeps(df_today, pdh, pdl)
    
    if sweep is None:
        logging.debug(f"[OpeningSweep] {ticker}: No sweep detected yet.")
        return
    
    # ── Signal confirmed ──────────────────────────────────
    signal = sweep["signal"]
    state.record(_STRATEGY, ticker, signal)
    
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # ── Standard metrics (r2, vol_ratio, smooth_val) ──────
    # Note: get_standard_metrics is called inside format_signal_line
    
    strategy_data = (
        f"{signal},{sweep['sweep_type']},"
        f"first_open={first_open:.2f},"
        f"PDH={pdh:.2f},PDL={pdl:.2f},"
        f"level={sweep['level']:.2f},"
        f"brk_high={sweep['breakout_high']:.2f},"
        f"brk_low={sweep['breakout_low']:.2f},"
        f"brk_close={sweep['breakout_close']:.2f}"
    )
    
    # ── Write to text file ────────────────────────────────
    candle_timestamp = sweep["candle_time"]  # Format: "HH:MM" or full timestamp
    line = format_signal_line(ticker, candle_timestamp, strategy_data)
    
    write("opening_sweep.txt", line)
    
    # ── Store in database ─────────────────────────────────
    from Dependencies.Utils.SignalFormatter import get_standard_metrics
    metrics = get_standard_metrics(ticker)
    
    meta = format_signal_meta(
        ticker,
        {
            "r2": metrics["r2"],
            "vol_ratio": metrics["vol_ratio"],
            "smooth_val": metrics["smooth_val"],
            "signal": signal,
            "sweep_type": sweep["sweep_type"],
            "first_open": first_open,
            "pdh": pdh,
            "pdl": pdl,
            "swept_level": sweep["level"],
            "breakout_high": sweep["breakout_high"],
            "breakout_low": sweep["breakout_low"],
            "breakout_close": sweep["breakout_close"],
            "candle_time": sweep["candle_time"],
        }
    )
    
    store_signal(_STRATEGY, ticker, signal, **meta)
    
    # Get metrics for logging
    metrics = get_standard_metrics(ticker)
    
    logging.info(
        f"[OpeningSweep] {ticker} | {signal} signal | {sweep['sweep_type']} sweep "
        f"at {sweep['candle_time']} | level={sweep['level']:.2f} | "
        f"first_open={first_open:.2f} | PDH={pdh:.2f} PDL={pdl:.2f} | "
        f"r2={metrics['r2']:.2f} | vol={metrics['vol_ratio']:.2f} | "
        f"smooth={metrics['smooth_val']:.4f}"
    )


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    from Data_Manager import Download, get_all_tickers
    from Dependencies.Utils.Write import _write_queue

    tickers = get_all_tickers()
    print(f"Downloading 15m data for {len(tickers)} tickers...")
    Download(tickers)

    print("Scanning for opening sweep setups...\n")
    hits = 0
    for ticker in tickers:
        OpeningSweep(ticker)
        if state.has_fired(_STRATEGY, ticker, "BUY") or \
           state.has_fired(_STRATEGY, ticker, "SELL"):
            hits += 1

    _write_queue.join()   # flush async writer before exit
    print(f"\n✅ Done — {hits} opening sweep signal(s) found. Check Signals/opening_sweep.txt")

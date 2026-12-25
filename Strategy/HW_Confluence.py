"""
Strategy/HW_Confluence.py
==========================
High-Weight Confluence Strategy

Monitors HW confluence levels (2+ swings with weight > 5% within 0.5%) for:
1. SWEEP signals - price sweeps level but closes back (liquidity grab)
2. BREAK+FVG signals - price breaks level with Fair Value Gap (breakout)

HW levels are computed at startup and stored globally for fast access.
"""

import os
import sys
import logging
from datetime import datetime
import pandas as pd

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from Data_Manager import get_data
from Data_Manager.hw_confluence import get_hw_confluence
from Dictionary.Structure.Simmilar import is_sweeping
from Dictionary.Structure.FVG import detect_fvg
from Dependencies.Features import store_signal, state
from Dependencies.Utils import write
from Dependencies.Utils.SignalFormatter import format_signal_line, format_signal_meta

_STRATEGY = "hw_confluence"

# =========================================================
# SWEEP DETECTION
# =========================================================

def _detect_hw_sweep(ticker: str, interval: str, df) -> list[dict]:
    """
    Detect sweeps of HW confluence levels.
    
    A sweep occurs when:
    - Price crosses the level (wick touches)
    - Next candle closes back on original side
    - Indicates liquidity grab + rejection
    
    Returns list of sweep signals found.
    """
    hw_levels = get_hw_confluence(ticker, interval)
    
    if not hw_levels or (not hw_levels.get("highs") and not hw_levels.get("lows")):
        return []
    
    # ── Restrict to latest trading session (last date in data) ────
    if df.empty:
        return []
    
    # Use the last date with actual data instead of date.today()
    # This allows strategy to work with historical/downloaded data
    last_date = df.index.date[-1]
    df_today = df[df.index.date == last_date]
    
    if df_today.empty or len(df_today) < 2:
        return []
    
    signals = []
    n = len(df_today)
    
    # Check all today's candles for sweeps (need at least 2 for is_sweeping)
    lookback_start = 0
    
    # Check HIGH sweeps
    for level_price in hw_levels.get("highs", []):
        for i in range(lookback_start, n - 1):  # Need next candle to confirm
            if is_sweeping(level_price, i, df_today):
                # Sweep confirmed - get the 15min close time of the sweep candle
                sweep_candle_timestamp = df_today.index[i]
                
                # For 15min candles, the close time is the timestamp + 15 minutes - 1 second
                # But pandas DatetimeIndex already represents the period start, so we use it directly
                # The close happens at the END of this 15-min period
                
                signals.append({
                    "ticker": ticker,
                    "interval": interval,
                    "signal_type": "sweep",
                    "level_type": "high",
                    "level_price": level_price,
                    "bar_idx": i,
                    "timestamp": sweep_candle_timestamp,  # This is the 15min period start
                    "direction": "short",  # Sweep high → fade → short
                    "entry_price": float(df_today["Close"].iloc[i + 1]),  # Next candle close
                    "current_price": float(df_today["Close"].iloc[-1])
                })
                break  # One signal per level per scan
    
    # Check LOW sweeps
    for level_price in hw_levels.get("lows", []):
        for i in range(lookback_start, n - 1):
            if is_sweeping(level_price, i, df_today):
                # Sweep confirmed - get the 15min close time of the sweep candle
                sweep_candle_timestamp = df_today.index[i]
                
                signals.append({
                    "ticker": ticker,
                    "interval": interval,
                    "signal_type": "sweep",
                    "level_type": "low",
                    "level_price": level_price,
                    "bar_idx": i,
                    "timestamp": sweep_candle_timestamp,  # This is the 15min period start
                    "direction": "long",  # Sweep low → fade → long
                    "entry_price": float(df_today["Close"].iloc[i + 1]),
                    "current_price": float(df_today["Close"].iloc[-1])
                })
                break
    
    return signals


# =========================================================
# BREAK WITH FVG DETECTION
# =========================================================

def _detect_hw_break_with_fvg(ticker: str, interval: str, df) -> list[dict]:
    """
    Detect breaks of HW levels accompanied by Fair Value Gap.
    
    A break+FVG signal occurs when:
    - Price closes beyond HW level (break)
    - FVG forms at the breakout candle
    - Level now acts as support (if broken above) or resistance (if broken below)
    
    Returns list of break signals found.
    """
    hw_levels = get_hw_confluence(ticker, interval)
    
    if not hw_levels or (not hw_levels.get("highs") and not hw_levels.get("lows")):
        return []
    
    # ── Restrict to latest trading session (last date in data) ────
    if df.empty:
        return []
    
    # Use the last date with actual data instead of date.today()
    # This allows strategy to work with historical/downloaded data
    last_date = df.index.date[-1]
    df_today = df[df.index.date == last_date]
    
    if df_today.empty or len(df_today) < 3:  # Need at least 3 candles for FVG
        return []
    
    signals = []
    
    # Detect FVGs in today's candles only
    try:
        fvg_df = detect_fvg(df_today, mitigated=False)
        
        if fvg_df.empty:
            return signals
        
        # Get latest FVG from today
        latest_fvg = fvg_df.iloc[-1]
        fvg_timestamp = latest_fvg["Timestamp"]
        
        # Find the FVG candle in today's df
        try:
            fvg_idx = df_today.index.get_loc(fvg_timestamp)
        except KeyError:
            return signals
        
        close_at_fvg = float(df_today["Close"].iloc[fvg_idx])
        current_price = float(df_today["Close"].iloc[-1])
        
        # Check if FVG candle broke any HIGH level
        for level_price in hw_levels.get("highs", []):
            if close_at_fvg > level_price:
                # Broke above - level now acts as support
                signals.append({
                    "ticker": ticker,
                    "interval": interval,
                    "signal_type": "break",
                    "level_type": "high",
                    "level_price": level_price,
                    "bar_idx": fvg_idx,
                    "timestamp": fvg_timestamp,
                    "direction": "long",  # Break above → long
                    "entry_price": close_at_fvg,
                    "current_price": current_price,
                    "fvg_present": True,
                    "fvg_direction": latest_fvg["Direction"],
                    "level_now": "support",  # Was resistance, now support
                    "fvg_top": float(latest_fvg["Top"]),
                    "fvg_bottom": float(latest_fvg["Bottom"])
                })
        
        # Check if FVG candle broke any LOW level
        for level_price in hw_levels.get("lows", []):
            if close_at_fvg < level_price:
                # Broke below - level now acts as resistance
                signals.append({
                    "ticker": ticker,
                    "interval": interval,
                    "signal_type": "break",
                    "level_type": "low",
                    "level_price": level_price,
                    "bar_idx": fvg_idx,
                    "timestamp": fvg_timestamp,
                    "direction": "short",  # Break below → short
                    "entry_price": close_at_fvg,
                    "current_price": current_price,
                    "fvg_present": True,
                    "fvg_direction": latest_fvg["Direction"],
                    "level_now": "resistance",  # Was support, now resistance
                    "fvg_top": float(latest_fvg["Top"]),
                    "fvg_bottom": float(latest_fvg["Bottom"])
                })
    
    except Exception as e:
        logging.error(
            f"[{_STRATEGY}] Break+FVG detection error for {ticker} {interval}: {e}",
            exc_info=True
        )
    
    return signals


# =========================================================
# TICKER SCANNER
# =========================================================

def _scan_ticker(ticker: str) -> list[dict]:
    """
    Scan one ticker across all intervals (1d, 4h, 1h) for signals.
    
    Returns
    -------
    List of all signals found for this ticker
    """
    all_signals = []
    
    for interval in ["1d", "4h", "1h"]:
        try:
            df = get_data(ticker, interval)
            
            if df is None or df.empty or len(df) < 10:
                continue
            
            # Check for sweeps
            sweep_signals = _detect_hw_sweep(ticker, interval, df)
            all_signals.extend(sweep_signals)
            
            # Check for breaks with FVG
            break_signals = _detect_hw_break_with_fvg(ticker, interval, df)
            all_signals.extend(break_signals)
        
        except Exception as e:
            logging.error(
                f"[{_STRATEGY}] Scan error for {ticker} {interval}: {e}",
                exc_info=True
            )
    
    return all_signals


# =========================================================
# MAIN STRATEGY FUNCTION (called by Analyzer.py)
# =========================================================

def HW_Confluence(ticker: str):
    """
    Main strategy function called by Analyzer.py.
    
    Scans ticker for HW confluence sweep and break+FVG signals across
    all timeframes (1d, 4h, 1h).
    
    Quality Filter: Only generates signals when:
    - r2 > 0.30 (moderate trend, lowered from 0.50)
    - r2 != 0 and r2 != 1 (valid data)
    
    Stores signals in signals.db and writes to log files.
    """
    try:
        # ── Quality filter: Check R² before scanning ──────
        from Dependencies.Utils.Fluctuation import is_fluctuation
        
        r2 = is_fluctuation(ticker)
        
        # Filter conditions - relaxed R² threshold
        if r2 is None or r2 == 0 or r2 == 1 or r2 <= 0.30:
            logging.debug(
                f"[{_STRATEGY}] {ticker}: R² quality check failed "
                f"(r2={r2 if r2 is not None else 'None'}) — skip."
            )
            return
        
        # R² check passed - proceed with scanning
        signals = _scan_ticker(ticker)
        
        if not signals:
            return
        
        ts = datetime.now().strftime("%H:%M:%S")
        
        for sig in signals:
            # Create signal identifier
            signal_type = sig["signal_type"].upper()
            level_type = sig["level_type"].upper()
            signal_id = f"{signal_type}_{level_type}_{sig['interval']}"
            
            # Check if already fired this session
            if state.has_fired(_STRATEGY, ticker, signal_id):
                continue
            
            # Record as fired
            state.record(_STRATEGY, ticker, signal_id)
            
            # Prepare signal label
            if sig["signal_type"] == "sweep":
                signal_label = f"SWEEP_{level_type}"
                file_name = f"HW_Sweep_{level_type}.txt"
            else:  # break
                signal_label = f"BREAK_{level_type}_FVG"
                file_name = f"HW_Break_{level_type}_FVG.txt"
            
            # Write to log file with standard format
            candle_time = sig["timestamp"].strftime("%Y-%m-%d %H:%M:%S")
            
            strategy_data = (
                f"{sig['interval']},"
                f"level={sig['level_price']:.2f},"
                f"entry={sig['entry_price']:.2f},"
                f"current={sig['current_price']:.2f},"
                f"direction={sig['direction']}"
            )
            
            if sig["signal_type"] == "break":
                strategy_data += (
                    f",fvg={sig['fvg_direction']},"
                    f"level_now={sig['level_now']}"
                )
            
            log_line = format_signal_line(ticker, candle_time, strategy_data)
            write(file_name, log_line)
            
            # Store in database with standard metrics
            strategy_meta = {
                "interval": sig["interval"],
                "signal_type": sig["signal_type"],
                "level_type": sig["level_type"],
                "level_price": sig["level_price"],
                "entry_price": sig["entry_price"],
                "current_price": sig["current_price"],
                "direction": sig["direction"]
            }
            
            if sig["signal_type"] == "break":
                strategy_meta.update({
                    "fvg_present": sig["fvg_present"],
                    "fvg_direction": sig["fvg_direction"],
                    "level_now": sig["level_now"],
                    "fvg_top": sig.get("fvg_top"),
                    "fvg_bottom": sig.get("fvg_bottom")
                })
            
            # Add standard metrics (r2, vol_ratio, smooth)
            complete_meta = format_signal_meta(ticker, strategy_meta)
            
            store_signal(_STRATEGY, ticker, signal_label, **complete_meta)
            
            logging.info(
                f"[{_STRATEGY}] {ticker} {sig['interval']} - {signal_label} "
                f"at {sig['level_price']:.2f} → {sig['direction']}"
            )
    
    except Exception as e:
        logging.error(
            f"[{_STRATEGY}] Strategy execution error for {ticker}: {e}",
            exc_info=True
        )


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    from Data_Manager import Download, download_daily_all
    from Data_Manager.hw_confluence import compute_all_hw_confluence
    
    # Test with one ticker
    tickers = ["OMNI.NS"]
    
    print("Downloading data...")
    Download(tickers, "7d")
    download_daily_all(tickers)
    
    print("\nComputing HW confluence levels...")
    compute_all_hw_confluence(tickers)
    
    print("\nRunning HW Confluence strategy...")
    for ticker in tickers:
        HW_Confluence(ticker)
    
    print("\nDone! Check HW_Sweep_*.txt and HW_Break_*_FVG.txt files for signals.")

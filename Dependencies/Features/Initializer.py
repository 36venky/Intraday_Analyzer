import os
import sys
import logging

from Data_Manager import *

# =========================================================
# SIGNAL STATE
# =========================================================

class SignalState:
    """
    Tracks last-fired signal per ticker per strategy.
    Prevents duplicate signals from firing on consecutive candles.
    """

    def __init__(self):
        # { strategy_name: { ticker: last_signal } }
        self._state = {}

    def has_fired(self, strategy: str, ticker: str, signal: str) -> bool:
        """Returns True if this exact signal already fired for this ticker."""
        return self._state.get(strategy, {}).get(ticker) == signal

    def record(self, strategy: str, ticker: str, signal: str):
        """Record that a signal fired."""
        if strategy not in self._state:
            self._state[strategy] = {}
        self._state[strategy][ticker] = signal

    def reset(self, strategy: str, ticker: str):
        """Clear signal state for a ticker (e.g. on new candle or exit)."""
        if strategy in self._state:
            self._state[strategy].pop(ticker, None)

    def reset_all(self):
        """Clear everything — called at market open."""
        self._state.clear()
        logging.info("SignalState reset.")


# Single global instance shared across all strategies
state = SignalState()

# =========================================================
# MARKET OPEN INITIALIZER
# =========================================================

_initialized = False   # ensures it runs only once per session

def Daily_Data(tickers):
    """
    Runs once when execution starts between 9:30 and 9:45.
    Downloads 1d data for all tickers and computes HW confluence levels.
    Call reset_session() before this to wipe previous state.
    """
    global _initialized

    if _initialized:
        logging.info("Daily_Data already ran. Skipping.")
        return

    logging.info("🔄 Daily_Data running...")

    download_daily_all(tickers)
    
    # Download 4h and 1h data needed for HW confluence
    try:
        logging.info("🔄 Downloading 4h and 1h data for HW confluence...")
        from Data_Manager.data import MARKET_DATA
        import yfinance as yf
        import pandas as pd
        
        for ticker in tickers:
            try:
                # Download 4h data (last 60 days)
                stock_4h = yf.Ticker(ticker)
                df_4h = stock_4h.history(period="60d", interval="1h")
                if not df_4h.empty:
                    # Resample to 4h
                    df_4h_resampled = df_4h.resample('4h').agg({
                        'Open': 'first',
                        'High': 'max',
                        'Low': 'min',
                        'Close': 'last',
                        'Volume': 'sum'
                    }).dropna()
                    MARKET_DATA[ticker]["4h"] = df_4h_resampled
                
                # Download 1h data (last 30 days)
                df_1h = stock_4h.history(period="30d", interval="1h")
                if not df_1h.empty:
                    MARKET_DATA[ticker]["1h"] = df_1h
                    
            except Exception as e:
                logging.warning(f"Failed to download 4h/1h for {ticker}: {e}")
                continue
        
        logging.info("✅ 4h and 1h data downloaded.")
    except Exception as e:
        logging.error(f"❌ 4h/1h download failed: {e}", exc_info=True)
    
    # Compute HW confluence levels for all tickers
    try:
        from Data_Manager.hw_confluence import compute_all_hw_confluence
        logging.info("🔄 Computing HW confluence levels...")
        compute_all_hw_confluence(tickers)
        logging.info("✅ HW confluence levels computed.")
    except Exception as e:
        logging.error(f"❌ HW confluence computation failed: {e}", exc_info=True)
    
    # Scan for consolidating stocks
    try:
        from Dependencies.Utils.Consolidation import scan_consolidation
        logging.info("🔄 Scanning for consolidating stocks...")
        consolidating = scan_consolidation(tickers)
        logging.info(f"✅ Found {len(consolidating)} consolidating stocks.")
        if consolidating:
            tickers_list = [c['ticker'] for c in consolidating]
            logging.info(f"   Consolidating tickers: {', '.join(tickers_list)}")
    except Exception as e:
        logging.error(f"❌ Consolidation scan failed: {e}", exc_info=True)

    _initialized = True
    logging.info("✅ Daily_Data complete.")


def reset_session():
    """
    Wipes signal state and re-arms Daily_Data for the next run.
    Call this at startup or EOD.
    """
    global _initialized
    _initialized = False
    state.reset_all()
    
    # Reset consolidation strategy state
    try:
        from Dependencies.Utils.Consolidation import reset_consolidation
        from Strategy.ConsolidationBreakout import reset_consolidation_breakout
        reset_consolidation()
        reset_consolidation_breakout()
    except Exception as e:
        logging.error(f"Failed to reset consolidation strategies: {e}")
    
    logging.info("Session reset. Ready for next market open.")

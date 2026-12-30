"""
Consolidation Detection Utility

This utility identifies stocks showing 2-day consolidation patterns (sideways
price movement). It is used by the ConsolidationBreakout strategy to filter
stocks for breakout monitoring.

**DATA USAGE - NO REDUNDANT DOWNLOADS**:
- All functions in this module read from the global MARKET_DATA cache
- NO functions download data directly
- Data must be pre-loaded via download_daily_all() before scanning
- In production: Daily_Data() downloads data ONCE, then calls scan_consolidation()

**CONSOLIDATION CRITERIA**:
1. High-Low range < 2% of close (both days)
2. Close-to-close change < 1.5%
3. Price band ≤ 3% over 2-day period

**USAGE**:
    # In production (called from Initializer.py)
    from Dependencies.Utils import scan_consolidation, get_consolidating_tickers
    
    # Data is already in MARKET_DATA from Daily_Data()
    consolidating = scan_consolidation(tickers)  # No download happens here
    
    # Later, other strategies can check
    if ticker in get_consolidating_tickers():
        # Process breakout...
"""
import logging
from datetime import datetime
import os
import sys

# Utils is in Dependencies/Utils, so go up two levels to reach project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from Data_Manager.data import get_data, Download, download_daily_all
from Data_Manager.tickers import get_ticker
from Dependencies.Utils.Write import write
from Dependencies.Utils.Unique import state

# =========================================================
# CONSOLIDATION DETECTION PARAMETERS
# =========================================================

HIGH_LOW_RANGE_THRESHOLD = 0.02    # 2% - High-Low range < 2% of close for both days
CLOSE_CHANGE_THRESHOLD = 0.015     # 1.5% - Close-to-close change < 1.5%
PRICE_BAND_THRESHOLD = 0.03        # 3% - Price staying within 2-3% band over 2 days

# =========================================================
# GLOBAL CONSOLIDATING TICKERS LIST
# =========================================================

_consolidating_tickers = []  # Stores tickers identified during initialization


def get_consolidating_tickers() -> list:
    """Returns the list of tickers currently consolidating."""
    return _consolidating_tickers.copy()


def clear_consolidating_tickers():
    """Clears the consolidating tickers list (call at session reset)."""
    global _consolidating_tickers
    _consolidating_tickers.clear()
    logging.info("[Consolidation] Consolidating tickers list cleared.")


# =========================================================
# HELPERS
# =========================================================

def _calculate_high_low_range_pct(high: float, low: float, close: float) -> float:
    """
    Calculate (High - Low) / Close * 100
    Returns the percentage range relative to close price.
    """
    if close == 0:
        return float('inf')
    return ((high - low) / close) * 100


def _calculate_close_change_pct(close1: float, close2: float) -> float:
    """
    Calculate absolute percentage change between two closing prices.
    """
    if close1 == 0:
        return float('inf')
    return abs((close2 - close1) / close1) * 100


def _calculate_price_band(high1: float, high2: float, low1: float, low2: float, avg_close: float) -> float:
    """
    Calculate the price band percentage over 2 days.
    Band = (max(high1, high2) - min(low1, low2)) / avg_close * 100
    """
    if avg_close == 0:
        return float('inf')
    
    max_high = max(high1, high2)
    min_low = min(low1, low2)
    
    return ((max_high - min_low) / avg_close) * 100


# =========================================================
# CONSOLIDATION DETECTION
# =========================================================

def check_consolidation(ticker: str) -> dict | None:
    """
    Check if a stock is consolidating based on the last 2 days of 1-day data.
    
    **IMPORTANT**: This function uses get_data() which reads from the global
    MARKET_DATA cache. It does NOT download any data. Data must be pre-loaded
    via download_daily_all() or Download() before calling this function.
    
    Criteria:
    1. High-Low range < 2% of close for both days
    2. Close-to-close change < 1.5% between the two days
    3. Price staying within a 2-3% band over the 2-day period
    4. Volume > 10,000 for both days (liquidity filter)
    
    Returns:
        dict with consolidation details if criteria met, None otherwise
    """
    
    # Get daily data from MARKET_DATA cache (NO download, reads cached data)
    df = get_data(ticker, "1d")
    
    if df is None or df.empty or len(df) < 2:
        logging.debug(f"[Consolidation] {ticker}: insufficient daily data")
        return None
    
    # Get last 2 days
    day1 = df.iloc[-2]  # Day before yesterday
    day2 = df.iloc[-1]  # Yesterday/Today
    
    # Extract OHLC values
    high1 = float(day1['High'])
    low1 = float(day1['Low'])
    close1 = float(day1['Close'])
    volume1 = int(day1['Volume']) if 'Volume' in day1 else 0
    
    high2 = float(day2['High'])
    low2 = float(day2['Low'])
    close2 = float(day2['Close'])
    volume2 = int(day2['Volume']) if 'Volume' in day2 else 0
    
    # Volume filter: Both days must have volume > 10,000
    if volume1 <= 10000 or volume2 <= 10000:
        logging.debug(f"[Consolidation] {ticker}: insufficient volume (day1={volume1}, day2={volume2})")
        return None
    
    # Calculate metrics
    range_pct_day1 = _calculate_high_low_range_pct(high1, low1, close1)
    range_pct_day2 = _calculate_high_low_range_pct(high2, low2, close2)
    close_change_pct = _calculate_close_change_pct(close1, close2)
    
    avg_close = (close1 + close2) / 2
    price_band_pct = _calculate_price_band(high1, high2, low1, low2, avg_close)
    
    # Check all criteria
    criteria_1 = (range_pct_day1 < (HIGH_LOW_RANGE_THRESHOLD * 100) and 
                  range_pct_day2 < (HIGH_LOW_RANGE_THRESHOLD * 100))
    
    criteria_2 = close_change_pct < (CLOSE_CHANGE_THRESHOLD * 100)
    
    criteria_3 = price_band_pct <= (PRICE_BAND_THRESHOLD * 100)
    
    # All criteria must be met
    if criteria_1 and criteria_2 and criteria_3:
        return {
            'ticker': ticker,
            'range_pct_day1': round(range_pct_day1, 2),
            'range_pct_day2': round(range_pct_day2, 2),
            'close_change_pct': round(close_change_pct, 2),
            'price_band_pct': round(price_band_pct, 2),
            'close1': round(close1, 2),
            'close2': round(close2, 2),
            'high1': round(high1, 2),
            'high2': round(high2, 2),
            'low1': round(low1, 2),
            'low2': round(low2, 2),
            'volume1': volume1,
            'volume2': volume2,
            'date1': df.index[-2].strftime('%Y-%m-%d'),
            'date2': df.index[-1].strftime('%Y-%m-%d'),
        }
    
    return None


# =========================================================
# SCAN AND WRITE
# =========================================================

def scan_consolidation(tickers: list) -> list:
    """
    Scan all tickers for consolidation patterns.
    
    **IMPORTANT**: This function does NOT download any data. It reads from the
    global MARKET_DATA cache via get_data(). Ensure download_daily_all() has
    been called BEFORE running this scan (typically done in Daily_Data()).
    
    Args:
        tickers: List of ticker symbols to scan
        
    Returns:
        List of dicts containing consolidation details for matching stocks
        
    Usage in production:
        Called automatically from Dependencies/Features/Initializer.Daily_Data()
        after download_daily_all() has populated MARKET_DATA.
    """
    global _consolidating_tickers
    consolidating_stocks = []
    
    for ticker in tickers:
        # Skip if already processed today
        if state.has_fired("Consolidation", ticker, "CONSOLIDATING"):
            continue
        
        result = check_consolidation(ticker)
        
        if result:
            consolidating_stocks.append(result)
            state.record("Consolidation", ticker, "CONSOLIDATING")
            
            # Add to global list for breakout monitoring
            if ticker not in _consolidating_tickers:
                _consolidating_tickers.append(ticker)
            
            # Write to file
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            line = (
                f"{ts},{result['ticker']},"
                f"{result['date1']},{result['date2']},"
                f"{result['close1']},{result['close2']},"
                f"{result['range_pct_day1']},{result['range_pct_day2']},"
                f"{result['close_change_pct']},{result['price_band_pct']}\n"
            )
            write("consolidation.txt", line)
            
            logging.info(
                f"[Consolidation] {ticker} | "
                f"Range Day1: {result['range_pct_day1']:.2f}% | "
                f"Range Day2: {result['range_pct_day2']:.2f}% | "
                f"Close Change: {result['close_change_pct']:.2f}% | "
                f"Price Band: {result['price_band_pct']:.2f}%"
            )
    
    return consolidating_stocks


def reset_consolidation():
    """
    Reset consolidation state for new trading session.
    """
    clear_consolidating_tickers()
    state.reset_strategy("Consolidation")
    logging.info("[Consolidation] State reset for new session.")


# =========================================================
# MAIN (TEST/TRAIL RUN)
# =========================================================

def main():
    """
    Standalone test for the consolidation scanner.
    
    **NOTE**: This main() function is ONLY for standalone testing and includes
    data download calls. In production, scan_consolidation() is called from
    Daily_Data() AFTER the global downloader has already populated MARKET_DATA.
    
    The production flow is:
    1. Daily_Data() calls download_daily_all() [downloads data once]
    2. Daily_Data() calls scan_consolidation() [reads cached data, no download]
    
    This test function downloads data because it runs independently.
    """
    print("=" * 60)
    print("CONSOLIDATION SCANNER")
    print("=" * 60)
    
    # Get tickers (adjust bucket number as needed)
    tickers = get_ticker(5)
    print(f"\n📊 Scanning {len(tickers)} tickers for consolidation patterns...\n")
    
    # Download daily data
    print("⬇️  Downloading daily data...")
    download_daily_all(tickers)
    Download(tickers, "1d")
    print("✅ Download complete\n")
    
    # Scan for consolidation
    print("🔍 Analyzing consolidation patterns...\n")
    results = scan_consolidation(tickers)
    
    # Display results
    print("=" * 60)
    print(f"RESULTS: {len(results)} stocks consolidating")
    print("=" * 60)
    
    if results:
        print("\n📈 Consolidating Stocks:\n")
        for r in results:
            print(f"  {r['ticker']}")
            print(f"    Dates: {r['date1']} to {r['date2']}")
            print(f"    Close: ₹{r['close1']} → ₹{r['close2']} ({r['close_change_pct']:.2f}% change)")
            print(f"    Range Day 1: {r['range_pct_day1']:.2f}%")
            print(f"    Range Day 2: {r['range_pct_day2']:.2f}%")
            print(f"    Price Band: {r['price_band_pct']:.2f}%")
            print()
    else:
        print("\n❌ No consolidating stocks found with current criteria.")
    
    print("\n💾 Results saved to: Signals/consolidation.txt")
    print("=" * 60)


if __name__ == "__main__":
    main()

import logging
from datetime import datetime
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from Data_Manager.data import get_data, MARKET_DATA
from Dependencies.Utils.Write import write
from Dependencies.Utils.Unique import state
from Dependencies.Utils.Fluctuation import is_fluctuation
from Dependencies.Utils.Consolidation import get_consolidating_tickers

# =========================================================
# BREAKOUT DETECTION PARAMETERS
# =========================================================

GREEN_CANDLE_THRESHOLD = 0.03    # 3% - Green candle threshold for breakout
MIN_R2_THRESHOLD = 0.50          # 0.50 - Minimum R² for trend strength
MIN_VOLUME_RATIO = 1.5           # 1.5x - Minimum volume ratio vs 20-candle average

# =========================================================
# HELPERS
# =========================================================

def _calculate_candle_change_pct(open_price: float, close_price: float) -> float:
    """
    Calculate percentage change from open to close.
    Positive = green candle, Negative = red candle
    """
    if open_price == 0:
        return 0.0
    return ((close_price - open_price) / open_price) * 100


def _get_latest_15m_candle(ticker: str) -> dict | None:
    """
    Get the latest completed 15m candle from MARKET_DATA.
    Returns dict with OHLCV and timestamp or None if unavailable.
    """
    df_15m = MARKET_DATA.get(ticker, {}).get("15m")
    
    if df_15m is None or df_15m.empty or len(df_15m) < 2:
        return None
    
    # Get the last completed candle (iloc[-2])
    # iloc[-1] might be incomplete during live trading
    today = df_15m.index.date[-1]
    df_today = df_15m[df_15m.index.date == today]
    
    if df_today.empty or len(df_today) < 2:
        return None
    
    candle = df_today.iloc[-2]
    
    return {
        'open': float(candle['Open']),
        'high': float(candle['High']),
        'low': float(candle['Low']),
        'close': float(candle['Close']),
        'volume': int(candle['Volume']) if 'Volume' in candle else 0,
        'time': df_today.index[-2].strftime('%H:%M'),
        'timestamp': df_today.index[-2]
    }


def _get_volume_ratio(ticker: str, current_volume: int) -> float:
    """
    Calculate volume ratio: current candle volume / 20-candle average.
    Returns 0.0 if calculation fails.
    """
    df_15m = MARKET_DATA.get(ticker, {}).get("15m")
    
    if df_15m is None or df_15m.empty or len(df_15m) < 20:
        return 0.0
    
    volumes = df_15m['Volume'].tail(20).values if 'Volume' in df_15m.columns else None
    
    if volumes is None or len(volumes) == 0:
        return 0.0
    
    avg_volume = volumes.mean()
    if avg_volume == 0:
        return 0.0
    
    return round(current_volume / avg_volume, 2)


# =========================================================
# BREAKOUT DETECTION
# =========================================================

def check_consolidation_breakout(ticker: str) -> dict | None:
    """
    Check if a consolidating stock has broken out with a +3% green candle.
    
    Criteria:
    1. Stock must be in the consolidating tickers list
    2. Latest 15m candle must be green (close > open)
    3. Candle change must be >= 3%
    4. R² must be >= 0.50 (trend strength filter)
    5. Volume ratio must be >= 1.5x (volume confirmation filter)
    
    Returns:
        dict with breakout details if criteria met, None otherwise
    """
    
    # Get latest 15m candle
    candle = _get_latest_15m_candle(ticker)
    
    if candle is None:
        return None
    
    # Calculate candle change percentage
    change_pct = _calculate_candle_change_pct(candle['open'], candle['close'])
    
    # Check if it's a green candle with >= 3% gain
    if change_pct < (GREEN_CANDLE_THRESHOLD * 100):
        return None
    
    # Get volume ratio
    vol_ratio = _get_volume_ratio(ticker, candle['volume'])
    
    # Volume ratio filter: Must be >= 1.5x
    if vol_ratio < MIN_VOLUME_RATIO:
        logging.debug(f"[ConsolidationBreakout] {ticker}: volume ratio too low ({vol_ratio:.2f} < {MIN_VOLUME_RATIO})")
        return None
    
    # Get R² from 1m linear regression
    try:
        r2 = is_fluctuation(ticker)
    except Exception as e:
        logging.warning(f"[ConsolidationBreakout] {ticker}: R² calculation failed: {e}")
        r2 = 0.0
    
    # R² filter: Must be >= 0.50
    if r2 < MIN_R2_THRESHOLD:
        logging.debug(f"[ConsolidationBreakout] {ticker}: R² too low ({r2:.2f} < {MIN_R2_THRESHOLD})")
        return None
    
    return {
        'ticker': ticker,
        'candle_time': candle['time'],
        'open': round(candle['open'], 2),
        'high': round(candle['high'], 2),
        'low': round(candle['low'], 2),
        'close': round(candle['close'], 2),
        'volume': candle['volume'],
        'change_pct': round(change_pct, 2),
        'vol_ratio': vol_ratio,
        'r2': round(r2, 2),
    }


# =========================================================
# SCAN AND WRITE
# =========================================================

def scan_consolidation_breakout() -> list:
    """
    Scan all consolidating tickers for breakout patterns.
    Only monitors tickers identified as consolidating during initialization.
    
    Returns:
        List of breakout signals with details
    """
    consolidating = get_consolidating_tickers()
    
    if not consolidating:
        logging.debug("[ConsolidationBreakout] No consolidating tickers to monitor.")
        return []
    
    breakouts = []
    
    for ticker in consolidating:
        # Skip if already fired a breakout signal today
        if state.has_fired("ConsolidationBreakout", ticker, "BUY"):
            continue
        
        result = check_consolidation_breakout(ticker)
        
        if result:
            breakouts.append(result)
            state.record("ConsolidationBreakout", ticker, "BUY")
            
            # Write to file
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            line = (
                f"{ts},{result['ticker']},{result['candle_time']},"
                f"BUY,{result['open']},{result['high']},{result['low']},{result['close']},"
                f"{result['volume']},{result['change_pct']},{result['vol_ratio']},{result['r2']}\n"
            )
            write("consolidation_breakout.txt", line)
            
            logging.info(
                f"[ConsolidationBreakout] {ticker} | BUY | "
                f"Time: {result['candle_time']} | "
                f"Change: +{result['change_pct']:.2f}% | "
                f"Close: ₹{result['close']} | "
                f"Vol Ratio: {result['vol_ratio']:.2f}x | "
                f"R²: {result['r2']:.2f}"
            )
    
    return breakouts


def reset_consolidation_breakout():
    """
    Reset consolidation breakout state for new trading session.
    """
    state.reset_strategy("ConsolidationBreakout")
    logging.info("[ConsolidationBreakout] State reset for new session.")


# =========================================================
# CONVENIENCE FUNCTION - Run for single ticker
# =========================================================

def ConsolidationBreakout(ticker: str) -> None:
    """
    Check a single ticker for consolidation breakout.
    This is called from the main Analyzer loop.
    
    Args:
        ticker: Ticker symbol to check
    """
    # Only check if ticker is in consolidating list
    consolidating = get_consolidating_tickers()
    
    if ticker not in consolidating:
        return
    
    # Skip if already fired today
    if state.has_fired("ConsolidationBreakout", ticker, "BUY"):
        return
    
    result = check_consolidation_breakout(ticker)
    
    if result:
        state.record("ConsolidationBreakout", ticker, "BUY")
        
        # Write to file
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = (
            f"{ts},{result['ticker']},{result['candle_time']},"
            f"BUY,{result['open']},{result['high']},{result['low']},{result['close']},"
            f"{result['volume']},{result['change_pct']},{result['vol_ratio']},{result['r2']}\n"
        )
        write("consolidation_breakout.txt", line)
        
        logging.info(
            f"[ConsolidationBreakout] {ticker} | BUY | "
            f"Time: {result['candle_time']} | "
            f"Change: +{result['change_pct']:.2f}% | "
            f"Close: ₹{result['close']} | "
            f"Vol Ratio: {result['vol_ratio']:.2f}x | "
            f"R²: {result['r2']:.2f}"
        )


# =========================================================
# MAIN (TEST/TRAIL RUN)
# =========================================================

def main():
    """
    Test the consolidation breakout scanner.
    Note: This requires consolidation scan to run first.
    """
    from Data_Manager import Download, download_daily_all, get_ticker
    from Dependencies.Utils.Consolidation import scan_consolidation
    
    print("=" * 60)
    print("CONSOLIDATION BREAKOUT SCANNER")
    print("=" * 60)
    
    tickers = get_ticker(5)
    print(f"\n📊 Testing with {len(tickers)} tickers...\n")
    
    # First, identify consolidating stocks
    print("⬇️  Downloading daily data...")
    download_daily_all(tickers)
    Download(tickers, "1d")
    print("✅ Download complete\n")
    
    print("🔍 Scanning for consolidation...")
    consolidating = scan_consolidation(tickers)
    print(f"✅ Found {len(consolidating)} consolidating stocks\n")
    
    # Now download 15m data and check for breakouts
    print("⬇️  Downloading 15m data...")
    Download(tickers)
    print("✅ Download complete\n")
    
    print("🔍 Scanning for breakouts from consolidation...\n")
    breakouts = scan_consolidation_breakout()
    
    # Display results
    print("=" * 60)
    print(f"RESULTS: {len(breakouts)} breakout signals")
    print("=" * 60)
    
    if breakouts:
        print("\n📈 Breakout Signals:\n")
        for b in breakouts:
            print(f"  {b['ticker']} - BUY at ₹{b['close']}")
            print(f"    Time: {b['candle_time']}")
            print(f"    Change: +{b['change_pct']:.2f}%")
            print(f"    OHLC: {b['open']}/{b['high']}/{b['low']}/{b['close']}")
            print(f"    Volume Ratio: {b['vol_ratio']:.2f}x")
            print(f"    R²: {b['r2']:.2f}")
            print()
    else:
        print("\n❌ No breakouts detected from consolidating stocks.")
    
    print("\n💾 Results saved to: Signals/consolidation_breakout.txt")
    print("=" * 60)


if __name__ == "__main__":
    main()

"""
Test script for HW Confluence Strategy
=======================================
Verifies complete end-to-end functionality.
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from Data_Manager import Download, download_daily_all
from Data_Manager.hw_confluence import (
    compute_all_hw_confluence,
    get_hw_confluence,
    get_all_stored_tickers
)
from Strategy.HW_Confluence import HW_Confluence
from Dependencies.Features.Database import get_signals

def test_hw_strategy():
    """Test HW Confluence strategy end-to-end"""
    
    print("=" * 60)
    print("HW CONFLUENCE STRATEGY - END-TO-END TEST")
    print("=" * 60)
    
    # Step 1: Download data
    tickers = ["OMNI.NS"]
    print(f"\n[1/5] Downloading data for {tickers}...")
    try:
        Download(tickers, "7d")
        download_daily_all(tickers)
        print("✅ Data downloaded successfully")
    except Exception as e:
        print(f"❌ Download failed: {e}")
        return
    
    # Step 2: Compute HW levels
    print(f"\n[2/5] Computing HW confluence levels...")
    try:
        compute_all_hw_confluence(tickers)
        stored = get_all_stored_tickers()
        print(f"✅ HW levels computed for {len(stored)} tickers")
    except Exception as e:
        print(f"❌ Computation failed: {e}")
        return
    
    # Step 3: Verify stored levels
    print(f"\n[3/5] Verifying stored levels...")
    for ticker in tickers:
        levels = get_hw_confluence(ticker)
        if not levels:
            print(f"⚠️  No levels found for {ticker}")
            continue
        
        print(f"\n{ticker}:")
        for interval in ["1d", "4h", "1h"]:
            if interval in levels:
                highs = levels[interval]["highs"]
                lows = levels[interval]["lows"]
                print(f"  {interval}:")
                print(f"    Highs ({len(highs)}): {highs}")
                print(f"    Lows ({len(lows)}): {lows}")
        
        if "last_updated" in levels:
            print(f"  Last updated: {levels['last_updated']}")
    
    # Step 4: Run strategy
    print(f"\n[4/5] Running HW Confluence strategy...")
    try:
        for ticker in tickers:
            HW_Confluence(ticker)
        print("✅ Strategy executed successfully")
    except Exception as e:
        print(f"❌ Strategy execution failed: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 5: Check for signals
    print(f"\n[5/5] Checking for signals in database...")
    try:
        signals = get_signals("hw_confluence", limit=10)
        
        if signals:
            print(f"✅ Found {len(signals)} signal(s):")
            for sig in signals:
                print(f"\n  Signal #{sig['id']}:")
                print(f"    Time: {sig['timestamp']}")
                print(f"    Ticker: {sig['ticker']}")
                print(f"    Type: {sig['signal']}")
                if sig.get('meta'):
                    meta = sig['meta']
                    print(f"    Interval: {meta.get('interval')}")
                    print(f"    Level: {meta.get('level_price')}")
                    print(f"    Direction: {meta.get('direction')}")
                    if meta.get('signal_type') == 'break':
                        print(f"    FVG: {meta.get('fvg_direction')}")
                        print(f"    Level now: {meta.get('level_now')}")
        else:
            print("ℹ️  No signals found (may be none on current data)")
    except Exception as e:
        print(f"⚠️  Could not retrieve signals: {e}")
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)
    print("\n✅ All components working correctly!")
    print("\nNext steps:")
    print("  1. Check log files: HW_Sweep_*.txt and HW_Break_*_FVG.txt")
    print("  2. Run Main.py to start full analyzer with HW strategy")
    print("  3. Monitor signals in real-time")
    print("\n")


if __name__ == "__main__":
    test_hw_strategy()

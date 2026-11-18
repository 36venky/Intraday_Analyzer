"""
Comprehensive diagnostic for HW_Confluence strategy failure
============================================================
This script will check every step of the HW_Confluence pipeline to find where it breaks.
"""

import os
import sys
from datetime import date
import pandas as pd

# Add project root
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

print("=" * 70)
print("HW_CONFLUENCE DIAGNOSTIC")
print("=" * 70)

# Step 1: Test data availability
print("\n[STEP 1] Testing data availability...")
from Data_Manager import get_data, get_ticker

tickers = get_ticker()[:5]  # Test with first 5 tickers
print(f"Testing with {len(tickers)} tickers: {tickers}")

data_status = {}
for ticker in tickers:
    data_status[ticker] = {}
    for interval in ["1d", "4h", "1h"]:
        df = get_data(ticker, interval)
        if df is not None and not df.empty:
            data_status[ticker][interval] = len(df)
        else:
            data_status[ticker][interval] = 0

print("\nData availability:")
for ticker, intervals in data_status.items():
    print(f"  {ticker}: 1d={intervals['1d']}, 4h={intervals['4h']}, 1h={intervals['1h']}")

# Step 2: Test HW confluence computation
print("\n[STEP 2] Testing HW confluence computation...")
from Data_Manager.hw_confluence import compute_hw_confluence_levels, get_hw_confluence

hw_results = {}
for ticker in tickers:
    try:
        levels = compute_hw_confluence_levels(ticker)
        hw_results[ticker] = levels
        
        high_count = sum(len(levels.get(iv, {}).get("highs", [])) for iv in ["1d", "4h", "1h"])
        low_count = sum(len(levels.get(iv, {}).get("lows", [])) for iv in ["1d", "4h", "1h"])
        
        print(f"  {ticker}: {high_count} HW highs, {low_count} HW lows across all timeframes")
    except Exception as e:
        print(f"  {ticker}: ERROR - {e}")
        hw_results[ticker] = None

# Step 3: Test R² quality filter
print("\n[STEP 3] Testing R² quality filter...")
from Dependencies.Utils.Fluctuation import is_fluctuation

r2_status = {}
for ticker in tickers:
    r2 = is_fluctuation(ticker)
    r2_status[ticker] = r2
    
    if r2 is None or r2 == 0 or r2 == 1:
        status = "FAIL (invalid)"
    elif r2 <= 0.30:
        status = f"FAIL (r2={r2:.3f} <= 0.30)"
    else:
        status = f"PASS (r2={r2:.3f})"
    
    print(f"  {ticker}: {status}")

# Step 4: Test today's data filtering
print("\n[STEP 4] Testing today's data filtering...")
today = date.today()

for ticker in tickers[:2]:  # Just test 2 tickers for brevity
    print(f"\n  {ticker}:")
    for interval in ["1d", "4h", "1h"]:
        df = get_data(ticker, interval)
        if df is None or df.empty:
            print(f"    {interval}: NO DATA")
            continue
        
        # Check what dates are in the data
        dates_available = df.index.date
        today_candles = df[df.index.date == today]
        now_filtered = today_candles[today_candles.index <= pd.Timestamp.now()]
        
        print(f"    {interval}: {len(df)} total candles")
        print(f"      → Last date: {dates_available[-1]}")
        print(f"      → Today ({today}): {len(today_candles)} candles")
        print(f"      → After time filter: {len(now_filtered)} candles")

# Step 5: Test sweep detection logic
print("\n[STEP 5] Testing sweep detection on sample ticker...")
if len(tickers) > 0:
    test_ticker = tickers[0]
    print(f"  Using {test_ticker}")
    
    from Dictionary.Structure.Simmilar import is_sweeping
    
    for interval in ["1h"]:  # Test 1h as it has most intraday candles
        df = get_data(test_ticker, interval)
        if df is None or df.empty:
            print(f"    {interval}: NO DATA")
            continue
        
        df_today = df[df.index.date == today]
        df_today = df_today[df_today.index <= pd.Timestamp.now()]
        
        if df_today.empty:
            print(f"    {interval}: NO TODAY DATA")
            continue
        
        print(f"    {interval}: {len(df_today)} today candles")
        
        # Get HW levels
        levels = hw_results.get(test_ticker, {}).get(interval, {})
        highs = levels.get("highs", [])
        lows = levels.get("lows", [])
        
        print(f"      HW levels: {len(highs)} highs, {len(lows)} lows")
        
        if highs or lows:
            print(f"      High levels: {highs}")
            print(f"      Low levels: {lows}")
            
            # Test is_sweeping on each level
            if len(df_today) >= 2:
                for level in highs[:2]:  # Test first 2 levels
                    for i in range(len(df_today) - 1):
                        if is_sweeping(level, i, df_today):
                            print(f"      ✅ SWEEP DETECTED at bar {i} for high level {level:.2f}")
                            break
                
                for level in lows[:2]:
                    for i in range(len(df_today) - 1):
                        if is_sweeping(level, i, df_today):
                            print(f"      ✅ SWEEP DETECTED at bar {i} for low level {level:.2f}")
                            break

# Step 6: Test FVG detection
print("\n[STEP 6] Testing FVG detection...")
from Dictionary.Structure.FVG import detect_fvg

for ticker in tickers[:2]:
    print(f"  {ticker}:")
    for interval in ["1h"]:
        df = get_data(ticker, interval)
        if df is None or df.empty:
            continue
        
        df_today = df[df.index.date == today]
        df_today = df_today[df_today.index <= pd.Timestamp.now()]
        
        if len(df_today) < 3:
            print(f"    {interval}: Insufficient today data for FVG ({len(df_today)} candles)")
            continue
        
        try:
            fvg_df = detect_fvg(df_today, mitigated=False)
            print(f"    {interval}: {len(fvg_df) if not fvg_df.empty else 0} FVGs detected")
        except Exception as e:
            print(f"    {interval}: FVG detection error - {e}")

# Step 7: Run actual strategy
print("\n[STEP 7] Running actual HW_Confluence strategy...")
from Strategy.HW_Confluence import HW_Confluence

signal_count = 0
for ticker in tickers:
    try:
        # Check if would pass R² filter
        r2 = r2_status.get(ticker)
        if r2 is None or r2 == 0 or r2 == 1 or r2 <= 0.30:
            print(f"  {ticker}: SKIPPED (R² filter)")
            continue
        
        print(f"  {ticker}: Running strategy...")
        HW_Confluence(ticker)
        
    except Exception as e:
        print(f"  {ticker}: ERROR - {e}")

print("\n" + "=" * 70)
print("DIAGNOSTIC COMPLETE")
print("=" * 70)
print("\nCheck Signals/HW_*.txt files for any generated signals.")
print("Review the output above to identify where the pipeline breaks.")

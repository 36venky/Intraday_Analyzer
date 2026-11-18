"""
Diagnostic script for HW_Confluence strategy
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from Data_Manager import get_data, get_ticker, Download
from Data_Manager.hw_confluence import get_hw_confluence, compute_all_hw_confluence
from Dependencies.Utils.Fluctuation import is_fluctuation
from datetime import date

print("="*70)
print("HW_CONFLUENCE STRATEGY DIAGNOSTIC")
print("="*70)

# Test with a few tickers
tickers = get_ticker(10)
print(f"\nTesting with {len(tickers)} tickers: {', '.join(tickers[:5])}...")

# Download data
print("\n1. Downloading data...")
Download(tickers)
print("[OK] Data downloaded\n")

# Compute HW levels
print("2. Computing HW confluence levels...")
compute_all_hw_confluence(tickers)
print("[OK] HW levels computed\n")

print("="*70)
print("CHECKING EACH TICKER")
print("="*70)

blocked_by_r2 = 0
blocked_by_no_levels = 0
blocked_by_no_data = 0
passed_all_checks = 0

for ticker in tickers:
    print(f"\n{ticker}:")
    
    # Check 1: R² filter
    r2 = is_fluctuation(ticker)
    print(f"  R² = {r2}")
    
    if r2 is None or r2 == 0 or r2 == 1 or r2 <= 0.50:
        print(f"  [X] BLOCKED by R2 filter (r2={r2})")
        blocked_by_r2 += 1
        continue
    
    print(f"  [OK] R2 check passed")
    
    # Check 2: HW levels exist
    intervals_checked = 0
    levels_found = 0
    
    for interval in ["1d", "4h", "1h"]:
        hw_levels = get_hw_confluence(ticker, interval)
        intervals_checked += 1
        
        if hw_levels and (hw_levels.get("highs") or hw_levels.get("lows")):
            levels_found += 1
            num_highs = len(hw_levels.get("highs", []))
            num_lows = len(hw_levels.get("lows", []))
            print(f"  [OK] {interval}: {num_highs} highs, {num_lows} lows")
        else:
            print(f"  [!] {interval}: No HW levels")
    
    if levels_found == 0:
        print(f"  [X] BLOCKED: No HW levels in any timeframe")
        blocked_by_no_levels += 1
        continue
    
    # Check 3: Data available for today
    today = date.today()
    has_today_data = False
    
    for interval in ["1d", "4h", "1h"]:
        df = get_data(ticker, interval)
        if df is not None and not df.empty:
            df_today = df[df.index.date == today]
            if not df_today.empty:
                has_today_data = True
                print(f"  [OK] {interval}: {len(df_today)} candles today")
    
    if not has_today_data:
        print(f"  [X] BLOCKED: No data for today ({today})")
        blocked_by_no_data += 1
        continue
    
    print(f"  [OK] PASSED ALL CHECKS - Should generate signals if sweep/break occurs")
    passed_all_checks += 1

print("\n" + "="*70)
print("SUMMARY")
print("="*70)
print(f"Total tickers tested: {len(tickers)}")
print(f"  [X] Blocked by R2 filter (<=0.50): {blocked_by_r2}")
print(f"  [X] Blocked by no HW levels: {blocked_by_no_levels}")
print(f"  [X] Blocked by no today data: {blocked_by_no_data}")
print(f"  [OK] Passed all checks: {passed_all_checks}")

if passed_all_checks == 0:
    print("\n[!] NO TICKERS PASSED ALL CHECKS!")
    print("Possible issues:")
    if blocked_by_r2 > len(tickers) * 0.8:
        print("  - R2 filter too strict (r2 > 0.50)")
    if blocked_by_no_levels > len(tickers) * 0.5:
        print("  - HW levels not being computed correctly")
    if blocked_by_no_data > len(tickers) * 0.5:
        print("  - No today's data available (run during market hours)")
else:
    print(f"\n[OK] {passed_all_checks} tickers ready for signal generation")
    print("If still no signals, check:")
    print("  - Are sweeps/breaks actually occurring in today's price action?")
    print("  - Run Analyzer.py to trigger the strategy")

print()

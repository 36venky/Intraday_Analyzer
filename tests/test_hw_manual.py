"""
Manual HW_Confluence test - step by step
"""
import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

print("=" * 70)
print("MANUAL HW_CONFLUENCE TEST")
print("=" * 70)

# Step 1: Get a ticker
print("\n[1] Getting tickers...")
from Data_Manager.tickers import get_all_tickers
tickers = get_all_tickers()[:5]
print(f"Testing with: {tickers}")

# Step 2: Download data
print("\n[2] Downloading data...")
from Data_Manager import Download, download_daily_all
Download(tickers, "7d")
print("✅ Intraday data downloaded")

# Download 4h and 1h manually
print("\n[3] Downloading 4h and 1h data...")
import yfinance as yf
from Data_Manager.data import MARKET_DATA

for ticker in tickers:
    print(f"  {ticker}...")
    try:
        stock = yf.Ticker(ticker)
        
        # 4h
        df_4h = stock.history(period="60d", interval="1h")
        if not df_4h.empty:
            df_4h_resampled = df_4h.resample('4h').agg({
                'Open': 'first',
                'High': 'max',
                'Low': 'min',
                'Close': 'last',
                'Volume': 'sum'
            }).dropna()
            MARKET_DATA[ticker]["4h"] = df_4h_resampled
            print(f"    4h: {len(df_4h_resampled)} candles")
        
        # 1h
        df_1h = stock.history(period="30d", interval="1h")
        if not df_1h.empty:
            MARKET_DATA[ticker]["1h"] = df_1h
            print(f"    1h: {len(df_1h)} candles")
            
    except Exception as e:
        print(f"    ERROR: {e}")

download_daily_all(tickers)
print("✅ All data downloaded")

# Step 3: Compute HW levels
print("\n[4] Computing HW confluence levels...")
from Data_Manager.hw_confluence import compute_all_hw_confluence, get_hw_confluence
compute_all_hw_confluence(tickers)
print("✅ HW levels computed")

# Step 4: Check what levels were found
print("\n[5] Checking computed levels...")
for ticker in tickers:
    levels = get_hw_confluence(ticker)
    print(f"\n  {ticker}:")
    for interval in ["1d", "4h", "1h"]:
        if interval in levels:
            highs = levels[interval].get("highs", [])
            lows = levels[interval].get("lows", [])
            print(f"    {interval}: {len(highs)} highs, {len(lows)} lows")
            if highs:
                print(f"      Highs: {highs}")
            if lows:
                print(f"      Lows: {lows}")

# Step 5: Check R² for these tickers
print("\n[6] Checking R² values...")
from Dependencies.Utils.Fluctuation import is_fluctuation

for ticker in tickers:
    r2 = is_fluctuation(ticker)
    if r2 is None or r2 == 0 or r2 == 1:
        status = "❌ FAIL (invalid)"
    elif r2 <= 0.30:
        status = f"❌ FAIL (r2={r2:.3f} <= 0.30)"
    else:
        status = f"✅ PASS (r2={r2:.3f})"
    
    print(f"  {ticker}: {status}")

# Step 6: Run the strategy
print("\n[7] Running HW_Confluence strategy...")
from Strategy.HW_Confluence import HW_Confluence

for ticker in tickers:
    print(f"  Processing {ticker}...")
    try:
        HW_Confluence(ticker)
        print(f"    ✅ Completed")
    except Exception as e:
        print(f"    ❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

print("\n" + "=" * 70)
print("TEST COMPLETE")
print("=" * 70)
print("\nCheck Signals/ folder for HW_*.txt files")

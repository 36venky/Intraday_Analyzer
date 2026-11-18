"""
Test script for Liquid strategy
"""
import sys
import os

# Add project root to path (parent of tests folder)
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from Data_Manager import Download, download_daily_all, get_ticker
from Strategy.Liquid import Liquid
from Dependencies.Utils.Write import _write_queue
from Dependencies.Features import state

print("="*70)
print("LIQUID STRATEGY TEST")
print("="*70)

# Test with 10 tickers
tickers = get_ticker(1)
print(f"\nTesting with {len(tickers)} tickers: {', '.join(tickers[:5])}...")

# Download data
print("\n1. Downloading data...")
download_daily_all(tickers)  # For prev day close
Download(tickers)            # For 15m data
print("   [OK] Data downloaded")

# Run strategy
print("\n2. Running Liquid strategy...")
print("-" * 70)

signals = {"BUY": [], "SELL": []}

for ticker in tickers:
    Liquid(ticker)
    
    if state.has_fired("liquid", ticker, "BUY"):
        signals["BUY"].append(ticker)
        print(f"   [BUY]  {ticker}")
    elif state.has_fired("liquid", ticker, "SELL"):
        signals["SELL"].append(ticker)
        print(f"   [SELL] {ticker}")

# Wait for writes
_write_queue.join()

# Summary
print("-" * 70)
print("\n" + "="*70)
print("SUMMARY")
print("="*70)
print(f"Total tickers tested: {len(tickers)}")
print(f"  BUY signals:  {len(signals['BUY'])}")
print(f"  SELL signals: {len(signals['SELL'])}")
print(f"  Total signals: {len(signals['BUY']) + len(signals['SELL'])}")

if signals["BUY"]:
    print(f"\nBUY (5%+ gain): {', '.join(signals['BUY'])}")
if signals["SELL"]:
    print(f"\nSELL (5%+ loss): {', '.join(signals['SELL'])}")

print("\n[OK] Check Signals/Liquid.txt for details")
print()

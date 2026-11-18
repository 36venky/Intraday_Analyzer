"""Test HW weight calculation"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from Data_Manager import get_data, get_ticker, Download
from Dictionary.Structure.Highs_Lows import get_confirmed_swings, get_high_weight_confluence

# Get a known good ticker
ticker = "RELIANCE.NS"
tickers = [ticker]
print(f"Testing {ticker}...\n")

# Download
print("Downloading data...")
Download(tickers)

# Test each interval
for interval in ["1d", "4h", "1h"]:
    print(f"\n{interval} INTERVAL")
    print("="*60)
    
    df = get_data(ticker, interval)
    if df is None or df.empty:
        print("  No data!")
        continue
    
    # Get swings
    swings = get_confirmed_swings(df, window=3, significance=0.005, confirm_pct=0.01)
    print(f"  Total swings: {len(swings)}")
    
    if not swings:
        print("  No swings detected!")
        continue
    
    # Check weights
    highs = [s for s in swings if s["type"] == "high"]
    lows = [s for s in swings if s["type"] == "low"]
    
    print(f"  High swings: {len(highs)}")
    print(f"  Low swings: {len(lows)}")
    
    # Show weight distribution
    high_weights = [s.get("weight", 0) for s in highs]
    low_weights = [s.get("weight", 0) for s in lows]
    
    if high_weights:
        print(f"  High weights: min={min(high_weights):.1f}%, max={max(high_weights):.1f}%, avg={sum(high_weights)/len(high_weights):.1f}%")
        heavy_highs = [w for w in high_weights if w > 3.0]
        print(f"  Highs with weight > 3%: {len(heavy_highs)} out of {len(high_weights)}")
    
    if low_weights:
        print(f"  Low weights: min={min(low_weights):.1f}%, max={max(low_weights):.1f}%, avg={sum(low_weights)/len(low_weights):.1f}%")
        heavy_lows = [w for w in low_weights if w > 3.0]
        print(f"  Lows with weight > 3%: {len(heavy_lows)} out of {len(low_weights)}")
    
    # Try HW confluence
    hw_conf = get_high_weight_confluence(swings, min_weight=3.0, tolerance=0.01)
    print(f"\n  HW CONFLUENCE RESULT:")
    print(f"    Highs: {len(hw_conf['highs'])} levels - {hw_conf['highs']}")
    print(f"    Lows: {len(hw_conf['lows'])} levels - {hw_conf['lows']}")

print("\n" + "="*60)
print("DONE")

"""
Quick test to verify weight calculation works
"""
import sys
sys.path.insert(0, r"c:\Users\91702\OneDrive\Desktop\Intraday_Analyzer")

from Dictionary.Structure.Highs_Lows import get_confirmed_swings, build_swing_zones, plot_swing_zones
from Data_Manager import Download, download_daily_all, get_data

if __name__ == "__main__":
    tickers = ["OMNI.NS"]
    
    print("Downloading data...")
    Download(tickers, "7d")
    download_daily_all(tickers)
    
    for ticker in tickers:
        print(f"\nProcessing {ticker}")
        print('='*60)
        
        df = get_data(ticker, "1h")
        if df is None or df.empty:
            print(f"{ticker} — no data available.")
            continue
        
        # Get confirmed swings with weights
        swings = get_confirmed_swings(df)
        
        print(f"\nFound {len(swings)} confirmed swings:\n")
        print(f"{'Type':<8} {'Index':<8} {'Price':<12} {'Weight (%)':<12}")
        print('-' * 50)
        for s in swings:
            print(f"{s['type']:<8} {s['index']:<8} {s['price']:<12.2f} {s.get('weight', 0):<12.2f}")
        
        # Show strong swings
        strong = [s for s in swings if s.get('weight', 0) > 3.0]
        print(f"\n\nStrong swings (weight > 3%):")
        print('-' * 50)
        for s in strong:
            print(f"{s['type'].upper():<8} at {s['price']:<10.2f} → {s['weight']:.2f}% move")
        
        # Build zones and plot
        zones = build_swing_zones(df, swings)
        print(f"\n\nTotal zones: {len(zones)}")
        
        # Get high-weight confluence levels
        from Dictionary.Structure.Highs_Lows import get_high_weight_confluence
        hw_conf = get_high_weight_confluence(swings, min_weight=5.0, tolerance=0.005)
        
        print(f"\nHigh-Weight Confluence Levels (weight > 5%, within 0.5%):")
        print(f"  High levels: {len(hw_conf['highs'])}")
        for h in hw_conf['highs']:
            print(f"    - {h:.2f}")
        print(f"  Low levels: {len(hw_conf['lows'])}")
        for l in hw_conf['lows']:
            print(f"    - {l:.2f}")
        
        print("\nGenerating plot with weights and high-weight confluence lines...")
        plot_swing_zones(df, ticker=ticker, swings=swings, zones=zones, 
                        show_ranges=False, show_high_weight_confluence=True)

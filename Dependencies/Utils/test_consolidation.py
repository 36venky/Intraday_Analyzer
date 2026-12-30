"""
Standalone test for Consolidation utility.
Can be run directly to test consolidation detection.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from Data_Manager import Download, download_daily_all, get_ticker
from Dependencies.Utils.Consolidation import (
    scan_consolidation,
    get_consolidating_tickers,
    clear_consolidating_tickers
)

def main():
    """
    Test the consolidation scanner with sample tickers.
    """
    print("=" * 60)
    print("CONSOLIDATION UTILITY TEST")
    print("=" * 60)
    
    # Get tickers (adjust bucket number as needed)
    tickers = get_ticker(5)
    print(f"\nScanning {len(tickers)} tickers for consolidation patterns...\n")
    
    # Download daily data
    print("Downloading daily data...")
    download_daily_all(tickers)
    Download(tickers, "1d")
    print("Download complete\n")
    
    # Scan for consolidation
    print("Analyzing consolidation patterns...\n")
    results = scan_consolidation(tickers)
    
    # Display results
    print("=" * 60)
    print(f"RESULTS: {len(results)} stocks consolidating")
    print("=" * 60)
    
    if results:
        print("\nConsolidating Stocks:\n")
        for r in results:
            print(f"  {r['ticker']}")
            print(f"    Dates: {r['date1']} to {r['date2']}")
            print(f"    Close: Rs.{r['close1']} -> Rs.{r['close2']} ({r['close_change_pct']:.2f}% change)")
            print(f"    Range Day 1: {r['range_pct_day1']:.2f}%")
            print(f"    Range Day 2: {r['range_pct_day2']:.2f}%")
            print(f"    Price Band: {r['price_band_pct']:.2f}%")
            print(f"    Volume Day 1: {r['volume1']:,}")
            print(f"    Volume Day 2: {r['volume2']:,}")
            print()
    else:
        print("\nNo consolidating stocks found with current criteria.")
    
    # Test getter function
    print("\nTesting get_consolidating_tickers()...")
    consolidating = get_consolidating_tickers()
    print(f"   Stored in memory: {consolidating}")
    
    print("\nResults saved to: Signals/consolidation.txt")
    print("=" * 60)


if __name__ == "__main__":
    main()

"""
Test script for HW Confluence Chart Plotting
=============================================

This script demonstrates how to use the plot_hw_confluence_chart function.

The function now AUTO-COMPUTES HW levels if they're not found in storage,
so you can call it directly without manual computation steps!

Usage:
    python test_plot_hw.py <TICKER>
    
Example:
    python test_plot_hw.py OMNI.NS
"""

import sys
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

from Dependencies.Features import plot_hw_confluence_chart


def test_plot_simple(ticker: str):
    """
    Simple test - just call the function!
    
    The function will automatically:
    1. Download daily data (1d, 1h, 4h) if HW levels not in storage
    2. Compute HW confluence levels if not already computed
    3. Display the 7-day 15min chart with HW levels
    """
    
    print(f"\n{'='*60}")
    print(f"Testing HW Confluence Chart for {ticker}")
    print(f"{'='*60}\n")
    
    print("Calling plot_hw_confluence_chart()...")
    print("(Will auto-compute HW levels if not found)\n")
    
    try:
        plot_hw_confluence_chart(ticker, days=7, show_volume=True)
        print("\n✓ Chart displayed successfully")
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
    
    print(f"\n{'='*60}")
    print("Test completed!")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ticker = sys.argv[1]
    else:
        print("Usage: python test_plot_hw.py <TICKER>")
        print("\nExample: python test_plot_hw.py OMNI.NS")
        print("\nUsing default ticker: OMNI.NS\n")
        ticker = "OMNI.NS"
    
    test_plot_simple(ticker)

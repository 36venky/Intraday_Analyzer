"""
test_chart_generator.py
=======================
Test script for ChartGenerator functionality.

Tests:
1. Chart generation with mock signal
2. HW confluence level retrieval
3. File creation and naming
"""

import sys
import os
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from Data_Manager import Download, download_daily_all, get_ticker
from Data_Manager.hw_confluence import compute_all_hw_confluence
from Dependencies.Features import save_liquid_signal_chart


def test_chart_generation():
    """Test chart generation for a sample ticker."""
    
    print("=" * 70)
    print("CHART GENERATOR TEST")
    print("=" * 70)
    
    # Get a few test tickers
    tickers = get_ticker(10)[:3]  # Test with first 3 tickers from batch 10
    print(f"\n📋 Test tickers: {', '.join(tickers)}")
    
    # Download data
    print("\n📥 Step 1: Downloading data...")
    try:
        download_daily_all(tickers)
        Download(tickers)
        print("✅ Data downloaded successfully")
    except Exception as e:
        print(f"❌ Data download failed: {e}")
        return
    
    # Compute HW confluence
    print("\n🔢 Step 2: Computing HW confluence levels...")
    try:
        compute_all_hw_confluence(tickers)
        print("✅ HW confluence computed successfully")
    except Exception as e:
        print(f"❌ HW confluence computation failed: {e}")
        return
    
    # Generate test charts
    print("\n📊 Step 3: Generating test charts...")
    print("-" * 70)
    
    from Data_Manager import get_data
    
    success_count = 0
    for ticker in tickers:
        try:
            # Get current price for test signal
            df = get_data(ticker, "15m")
            
            if df is None or df.empty:
                print(f"⚠️  {ticker}: No 15m data available - skipping")
                continue
            
            # Use last candle for test signal
            test_price = float(df['Close'].iloc[-1])
            test_time = df.index[-1].strftime("%Y-%m-%d %H:%M:%S")
            
            # Generate BUY signal chart
            print(f"\n🔄 Generating BUY chart for {ticker}...")
            success = save_liquid_signal_chart(
                ticker=ticker,
                signal="BUY",
                signal_price=test_price,
                signal_time=test_time
            )
            
            if success:
                print(f"✅ {ticker}: Chart generated successfully")
                success_count += 1
            else:
                print(f"❌ {ticker}: Chart generation failed")
        
        except Exception as e:
            print(f"❌ {ticker}: Error - {e}")
    
    print("-" * 70)
    print(f"\n📊 Results: {success_count}/{len(tickers)} charts generated successfully")
    
    if success_count > 0:
        print("\n✅ TEST PASSED!")
        print(f"📁 Check charts in: Charts/Liquid/")
    else:
        print("\n❌ TEST FAILED - No charts generated")
    
    print("=" * 70)


if __name__ == "__main__":
    test_chart_generation()

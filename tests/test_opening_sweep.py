"""
Test script for OpeningSweep strategy
"""
import sys
import os
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from Data_Manager import Download, get_ticker
from Strategy.OpeningSweep import OpeningSweep
from Dependencies.Utils.Write import _write_queue
from Dependencies.Features.Database import get_signals

def test_opening_sweep():
    """
    Test the OpeningSweep strategy with a small set of tickers
    """
    print("=" * 70)
    print("OPENING SWEEP STRATEGY TEST")
    print("=" * 70)
    print()
    
    # Test with a small set of tickers
    tickers = get_ticker(5)
    print(f"Testing with {len(tickers)} tickers: {', '.join(tickers)}")
    print()
    
    # Download required data
    print("📥 Downloading 15m data...")
    Download(tickers)
    print("✅ Data downloaded\n")
    
    # Test the strategy
    print("🔍 Running OpeningSweep strategy...")
    print("-" * 70)
    
    signals_found = []
    
    for ticker in tickers:
        print(f"\nProcessing {ticker}...")
        
        try:
            # Get PDH/PDL for info
            from Dictionary.Structure.Highs_Lows import previous_day_levels
            pdh, pdl = previous_day_levels(ticker)
            
            if pdh and pdl:
                print(f"  PDH: {pdh:.2f} | PDL: {pdl:.2f}")
                
                # Get first candle info
                from Data_Manager import get_data
                df = get_data(ticker, "15m")
                if df is not None and not df.empty:
                    today = df.index.date[-1]
                    df_today = df[df.index.date == today]
                    
                    if not df_today.empty:
                        first_open = float(df_today.iloc[0]["Open"])
                        opens_between = pdl < first_open < pdh
                        print(f"  First open: {first_open:.2f} | Opens between? {opens_between}")
            
            # Run the strategy
            OpeningSweep(ticker)
            
            # Check if signal was generated
            from Dependencies.Utils.Unique import state
            if state.has_fired("opening_sweep", ticker, "BUY"):
                print(f"  ✅ BUY signal generated!")
                signals_found.append((ticker, "BUY"))
            elif state.has_fired("opening_sweep", ticker, "SELL"):
                print(f"  ✅ SELL signal generated!")
                signals_found.append((ticker, "SELL"))
            else:
                print(f"  ⏸️  No signal (conditions not met)")
                
        except Exception as e:
            print(f"  ❌ Error: {e}")
    
    # Wait for async writes to complete
    _write_queue.join()
    
    # Summary
    print()
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Signals found: {len(signals_found)}")
    
    if signals_found:
        print("\nSignals generated:")
        for ticker, signal in signals_found:
            print(f"  • {ticker}: {signal}")
        
        print("\n📄 Check output file: Signals/opening_sweep.txt")
        
        # Try to read database
        try:
            db_signals = get_signals("opening_sweep")
            if db_signals:
                print(f"\n💾 Database records: {len(db_signals)}")
                print("\nLatest signals from database:")
                for sig in db_signals[-3:]:  # Show last 3
                    print(f"  • {sig.get('ticker')}: {sig.get('signal')} at {sig.get('candle_time')} "
                          f"| r2={sig.get('r2', 0):.2f} vol={sig.get('vol_ratio', 0):.2f}")
        except Exception as e:
            print(f"\n⚠️  Could not read database: {e}")
    else:
        print("  No signals generated (opening conditions not met)")
        print("\nThis is normal if:")
        print("  - First candles didn't open between PDH/PDL")
        print("  - No sweeps occurred during the day")
        print("  - Testing outside market hours with stale data")
    
    print()
    print("✅ Test complete!")
    print()


if __name__ == "__main__":
    test_opening_sweep()

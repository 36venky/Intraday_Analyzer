"""Test interactive chart generation with Plotly"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 70)
print("INTERACTIVE CHART TEST (JPG + HTML)")
print("=" * 70)

try:
    print("\n1. Importing modules...")
    from Data_Manager import Download, download_daily_all, get_data
    from Data_Manager.hw_confluence import compute_all_hw_confluence
    from Strategy.Liquid import _get_previous_day_close
    from Dependencies.Features.ChartGenerator import save_liquid_signal_chart
    print("✅ Imports successful")
    
    print("\n2. Testing with RELIANCE.NS...")
    test_ticker = "RELIANCE.NS"
    
    print("\n3. Downloading data...")
    download_daily_all([test_ticker])
    Download([test_ticker])
    print("✅ Data downloaded")
    
    print("\n4. Computing HW confluence...")
    compute_all_hw_confluence([test_ticker])
    print("✅ HW confluence computed")
    
    print("\n5. Getting 15m data...")
    df = get_data(test_ticker, "15m")
    
    if df is None or df.empty:
        print(f"❌ No 15m data available")
        sys.exit(1)
    
    test_price = float(df['Close'].iloc[-1])
    test_time = df.index[-1].strftime("%Y-%m-%d %H:%M:%S")
    print(f"✅ Current price: {test_price:.2f}, time: {test_time}")
    
    print("\n6. Getting previous day close...")
    prev_close = _get_previous_day_close(test_ticker)
    
    if prev_close is None:
        print(f"❌ Cannot get previous day close")
        sys.exit(1)
    
    print(f"✅ Prev day close: {prev_close:.2f}")
    print(f"   📊 20% filter range: {prev_close * 0.80:.2f} - {prev_close * 1.20:.2f}")
    
    print("\n7. Generating BOTH chart formats...")
    print("   📄 Static JPG (Charts/Liquid/)")
    print("   🌐 Interactive HTML (Charts/Liquid_Interactive/)")
    
    success = save_liquid_signal_chart(
        test_ticker, 
        "BUY", 
        test_price,
        test_time,
        prev_close
    )
    
    if success:
        print(f"\n✅ SUCCESS! Charts generated!")
        print(f"\n📁 Output locations:")
        print(f"   JPG:  Charts/Liquid/")
        print(f"   HTML: Charts/Liquid_Interactive/")
        print(f"\n🔍 Interactive features:")
        print(f"   ✓ Zoom & Pan")
        print(f"   ✓ Hover tooltips (OHLCV)")
        print(f"   ✓ Toggle traces on/off")
        print(f"   ✓ Range selector")
        print(f"   ✓ Volume synced with price chart")
    else:
        print(f"\n❌ Chart generation failed")
        
except Exception as e:
    print(f"\n❌ ERROR: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 70)

"""
Check actual dates in downloaded data vs "today"
"""
import os
import sys
from datetime import date

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from Data_Manager.tickers import get_all_tickers
from Data_Manager import get_data, Download

print("=" * 70)
print("DATE MISMATCH CHECK")
print("=" * 70)

tickers = get_all_tickers()[:3]
print(f"\nSystem date.today(): {date.today()}")
print(f"Testing with: {tickers}\n")

# Download fresh data
Download(tickers, "7d")

for ticker in tickers:
    print(f"{ticker}:")
    for interval in ["1h", "15m"]:
        df = get_data(ticker, interval)
        if df is None or df.empty:
            print(f"  {interval}: NO DATA")
            continue
        
        # Get all unique dates
        all_dates = sorted(set(df.index.date))
        
        print(f"  {interval}:")
        print(f"    Total candles: {len(df)}")
        print(f"    Date range: {all_dates[0]} to {all_dates[-1]}")
        print(f"    Last 5 dates: {all_dates[-5:]}")
        
        # Check how many candles on last date
        last_date = all_dates[-1]
        df_last = df[df.index.date == last_date]
        print(f"    Candles on {last_date}: {len(df_last)}")
        
        # Check "today" filter
        today = date.today()
        df_today = df[df.index.date == today]
        print(f"    Candles on TODAY ({today}): {len(df_today)}")

print("\n" + "=" * 70)
print("ISSUE: System date != Last data date")
print("=" * 70)

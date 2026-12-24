import sys
from pathlib import Path
import pandas as pd
import yfinance as yf

# Import existing Data_Manager modules
from Dashboard.Features.fetch_clean_data import fetch_clean_data

class DataService:
    """
    Service to fetch stock data.
    Reuses existing Dashboard/Features/fetch_clean_data.py logic.
    """
    
    def fetch_data_with_volume(self, ticker: str, interval: str, period: str) -> pd.DataFrame:
        """
        Fetch OHLCV data WITH Volume column for indicator calculations.
        Separate from fetch_clean_data which only returns OHLC.
        """
        try:
            _IST = "Asia/Kolkata"
            
            # Direct yfinance fetch with Volume
            df = yf.download(
                ticker, interval=interval, period=period,
                progress=False, auto_adjust=True,
            )
            
            if df is None or df.empty:
                return None
            
            # Handle MultiIndex columns
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            
            # Keep all OHLCV columns
            required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
            df = df[[col for col in required_cols if col in df.columns]].copy()
            
            # Timezone normalization
            try:
                if df.index.tz is None:
                    df.index = df.index.tz_localize("UTC")
                df.index = df.index.tz_convert(_IST)
            except Exception:
                try:
                    df.index = df.index.tz_localize('UTC').tz_convert(_IST)
                except Exception:
                    pass
            
            # Filter to market hours
            df = df.between_time("09:15", "15:30")
            df = df.apply(pd.to_numeric, errors='coerce').dropna()
            
            return df if not df.empty else None
            
        except Exception as e:
            print(f"Error fetching data with volume for {ticker}: {e}")
            return None
    
    def fetch_stock_data(self, ticker: str, interval: str, period: str):
        """
        Fetch OHLCV data for a ticker using existing infrastructure.
        
        Returns:
            dict with structure:
            {
                "ticker": str,
                "interval": str,
                "period": str,
                "data": [{time, open, high, low, close, volume}, ...],
                "latest": float,
                "change": float,
                "changePercent": float
            }
        """
        try:
            # Fetch data using existing function
            df = fetch_clean_data(ticker, interval, period)
            
            if df is None or df.empty:
                return {
                    "ticker": ticker,
                    "interval": interval,
                    "period": period,
                    "data": [],
                    "latest": None,
                    "change": None,
                    "changePercent": None
                }
            
            # Convert DataFrame to lightweight-charts format
            data = []
            for idx, row in df.iterrows():
                data.append({
                    "time": int(idx.timestamp()),  # Unix timestamp
                    "open": float(row['Open']),
                    "high": float(row['High']),
                    "low": float(row['Low']),
                    "close": float(row['Close']),
                    "volume": int(row['Volume']) if 'Volume' in row else 0
                })
            
            # Calculate change
            latest = float(df['Close'].iloc[-1])
            first = float(df['Close'].iloc[0])
            change = latest - first
            change_percent = (change / first) * 100 if first != 0 else 0
            
            return {
                "ticker": ticker,
                "interval": interval,
                "period": period,
                "data": data,
                "latest": latest,
                "change": change,
                "changePercent": change_percent
            }
            
        except Exception as e:
            raise Exception(f"Error fetching data for {ticker}: {str(e)}")

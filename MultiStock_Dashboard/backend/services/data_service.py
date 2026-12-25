import sys
from pathlib import Path
import pandas as pd
import yfinance as yf

# Import Data_Manager directly (avoid Streamlit-dependent fetch_clean_data)
try:
    from Data_Manager.data import MARKET_DATA
except ImportError:
    MARKET_DATA = {}

class DataService:
    """
    Service to fetch stock data.
    Reuses Data_Manager.data.MARKET_DATA when available,
    falls back to yfinance. No Streamlit dependencies.
    """
    
    def _from_market_data(self, ticker: str, interval: str) -> pd.DataFrame:
        """
        Attempt to read from the in-process MARKET_DATA dict.
        Returns None if the data is unavailable.
        """
        try:
            df = MARKET_DATA.get(ticker, {}).get(interval)
            if df is not None and not df.empty:
                return df.copy()
        except Exception:
            pass
        return None

    def _from_yfinance(self, ticker: str, interval: str, period: str) -> pd.DataFrame:
        """Live fallback — fetches from Yahoo Finance and normalises."""
        _IST = "Asia/Kolkata"
        
        try:
            df = yf.download(
                ticker, interval=interval, period=period,
                progress=False, auto_adjust=True,
            )
        except Exception:
            return None

        if df is None or df.empty:
            return None

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        # Keep OHLCV columns
        required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
        df = df[[col for col in required_cols if col in df.columns]].copy()

        try:
            if df.index.tz is None:
                df.index = df.index.tz_localize("UTC")
            df.index = df.index.tz_convert(_IST)
        except Exception:
            try:
                df.index = df.index.tz_localize('UTC').tz_convert(_IST)
            except Exception:
                pass

        df = df.between_time("09:15", "15:30")
        df = df.apply(pd.to_numeric, errors='coerce').dropna()
        return df if not df.empty else None

    def fetch_stock_data(self, ticker: str, interval: str, period: str):
        """
        Fetch OHLCV data for a ticker.
        Priority: MARKET_DATA (shared with analyzer) → yfinance live fetch.
        No Streamlit dependencies - safe for FastAPI endpoints.
        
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
            # Try MARKET_DATA first, fallback to yfinance
            df = self._from_market_data(ticker, interval)
            if df is None:
                df = self._from_yfinance(ticker, interval, period)
            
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

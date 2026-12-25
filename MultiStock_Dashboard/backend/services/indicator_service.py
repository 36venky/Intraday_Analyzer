import sys
from pathlib import Path
import pandas as pd
import numpy as np

# Import existing modules
from services.data_service import DataService
from Dictionary.Structure.FVG import detect_fvg
from Dictionary.Structure.Highs_Lows import (
    previous_day_levels,
    get_confirmed_swings,
    build_swing_zones,
    get_trendlines
)

# For HW Levels
try:
    from Data_Manager.hw_confluence import get_hw_confluence, compute_hw_confluence_levels, store_hw_confluence
    HW_AVAILABLE = True
except ImportError:
    HW_AVAILABLE = False
    print("Warning: HW Confluence module not available")

class IndicatorService:
    """
    Service to calculate technical indicators.
    Reuses existing Dictionary/Indicators and Dictionary/Structure modules.
    """
    
    def __init__(self):
        self.data_service = DataService()
    
    def calculate_indicators(self, ticker: str, interval: str, period: str, indicators: list):
        """
        Calculate requested indicators for a ticker.
        
        Args:
            ticker: Stock symbol
            interval: Candle interval
            period: Time period
            indicators: List of indicator keys (e.g., ['ema9', 'ema21', 'rsi'])
        
        Returns:
            dict with structure:
            {
                "ema9": [{time, value}, ...],
                "ema21": [{time, value}, ...],
                "rsi": [{time, value}, ...],
                ...
            }
        """
        try:
            # Fetch data WITH Volume for VWAP and other volume-based indicators
            df = self.data_service._from_market_data(ticker, interval)
            if df is None:
                df = self.data_service._from_yfinance(ticker, interval, period)
            
            if df is None or df.empty:
                return {}
            
            result = {}
            
            # EMA indicators - calculate directly from df
            ema_periods = {
                'ema5': 5,
                'ema9': 9,
                'ema15': 15,
                'ema21': 21,
                'ema50': 50,
                'ema200': 200
            }
            
            for key, length in ema_periods.items():
                if key in indicators:
                    try:
                        # Calculate EMA using pandas ewm
                        ema_values = df['Close'].ewm(span=length, adjust=False).mean()
                        result[key] = self._format_line_data(df.index, ema_values)
                    except Exception as e:
                        print(f"Error calculating {key}: {e}")
            
            # VWAP - calculate from df WITH VOLUME
            if 'vwap' in indicators:
                try:
                    # Check if Volume column exists
                    if 'Volume' in df.columns and not df['Volume'].isna().all():
                        # Calculate VWAP
                        tp = (df['High'] + df['Low'] + df['Close']) / 3
                        
                        # Normalize on IST dates for proper daily reset
                        _IST = "Asia/Kolkata"
                        try:
                            ist_index = df.index.tz_convert(_IST)
                        except Exception:
                            ist_index = df.index.tz_localize("UTC").tz_convert(_IST)
                        
                        date_key = ist_index.normalize()
                        tp_vol = tp * df['Volume']
                        cumvol_by_day = df.groupby(date_key)['Volume'].cumsum()
                        cumtpvol_by_day = tp_vol.groupby(date_key).cumsum()
                        vwap_values = cumtpvol_by_day / cumvol_by_day
                        
                        result['vwap'] = self._format_line_data(df.index, vwap_values)
                    else:
                        print(f"VWAP: Volume data not available for {ticker}")
                except Exception as e:
                    print(f"Error calculating VWAP: {e}")
            
            # RSI
            if 'rsi' in indicators:
                try:
                    # Calculate RSI
                    close = df['Close'].copy()
                    delta = close.diff()
                    gain = delta.clip(lower=0)
                    loss = -delta.clip(upper=0)
                    
                    length = 14
                    avg_gain = gain.ewm(alpha=1 / length, min_periods=length).mean()
                    avg_loss = loss.ewm(alpha=1 / length, min_periods=length).mean()
                    
                    rs = avg_gain / avg_loss
                    rsi_values = 100 - (100 / (1 + rs))
                    
                    result['rsi'] = self._format_line_data(df.index, rsi_values)
                except Exception as e:
                    print(f"Error calculating RSI: {e}")
            
            # Fair Value Gaps - use existing function
            if 'fvg' in indicators:
                try:
                    fvg_df = detect_fvg(df, mitigated=True)
                    if not fvg_df.empty:
                        result['fvg'] = {
                            'bullish': [
                                {
                                    'time': int(row['Timestamp'].timestamp()),
                                    'top': row['Top'],
                                    'bottom': row['Bottom'],
                                    'mitigated': row.get('Mitigated', False)
                                }
                                for _, row in fvg_df[fvg_df['Direction'] == 'Bullish'].iterrows()
                            ],
                            'bearish': [
                                {
                                    'time': int(row['Timestamp'].timestamp()),
                                    'top': row['Top'],
                                    'bottom': row['Bottom'],
                                    'mitigated': row.get('Mitigated', False)
                                }
                                for _, row in fvg_df[fvg_df['Direction'] == 'Bearish'].iterrows()
                            ]
                        }
                except Exception as e:
                    print(f"Error detecting FVG: {e}")
            
            # PDH/PDL - use existing function
            if 'pdhPdl' in indicators:
                try:
                    pdh, pdl = previous_day_levels(ticker)
                    if pdh is not None and pdl is not None:
                        result['pdhPdl'] = {
                            'pdh': float(pdh),
                            'pdl': float(pdl)
                        }
                except Exception as e:
                    print(f"Error getting PDH/PDL: {e}")
            
            # HW Confluence Levels - ALL levels (no filter)
            if 'hwLevels' in indicators and HW_AVAILABLE:
                try:
                    hw_levels = get_hw_confluence(ticker)
                    
                    # If not in cache, compute them
                    if not hw_levels:
                        from Data_Manager import download_daily_all
                        download_daily_all([ticker])
                        hw_levels = compute_hw_confluence_levels(ticker)
                        if hw_levels:
                            store_hw_confluence(ticker, hw_levels)
                    
                    if hw_levels and df is not None and not df.empty:
                        # Filter: Show only levels within 15% of current price
                        current_price = float(df['Close'].iloc[-1])
                        upper_bound = current_price * 1.15  # 15% above
                        lower_bound = current_price * 0.85  # 15% below
                        
                        filtered_hw = {}
                        for timeframe in ['1h', '4h', '1d']:
                            if timeframe in hw_levels:
                                levels = hw_levels[timeframe]
                                # Filter resistance (highs) - keep those within range
                                filtered_highs = [
                                    h for h in levels.get('highs', [])
                                    if lower_bound <= h <= upper_bound
                                ]
                                # Filter support (lows) - keep those within range
                                filtered_lows = [
                                    l for l in levels.get('lows', [])
                                    if lower_bound <= l <= upper_bound
                                ]
                                
                                filtered_hw[timeframe] = {
                                    'highs': filtered_highs,
                                    'lows': filtered_lows
                                }
                        
                        result['hwLevels'] = filtered_hw
                except Exception as e:
                    print(f"Error getting HW Levels: {e}")
            
            # Swing High/Low Points - from Highs_Lows.py
            if 'swingHighLow' in indicators:
                try:
                    swings = get_confirmed_swings(df, window=3, significance=0.005, confirm_pct=0.01)
                    if swings:
                        result['swingHighLow'] = {
                            'highs': [
                                {'time': int(df.index[s['index']].timestamp()), 'price': s['price']}
                                for s in swings if s['type'] == 'high'
                            ],
                            'lows': [
                                {'time': int(df.index[s['index']].timestamp()), 'price': s['price']}
                                for s in swings if s['type'] == 'low'
                            ]
                        }
                except Exception as e:
                    print(f"Error detecting swing points: {e}")
            
            # Swing Zones - from Highs_Lows.py
            if 'swingZones' in indicators:
                try:
                    swings = get_confirmed_swings(df, window=3, significance=0.005, confirm_pct=0.01)
                    if swings:
                        zones = build_swing_zones(df, swings)
                        result['swingZones'] = [
                            {
                                'type': z['type'],
                                'top': z['top'],
                                'bottom': z['bottom'],
                                'left': int(df.index[z['left']].timestamp()),
                                'right': int(df.index[z['right']].timestamp()),
                                'broken': z.get('broken', False)
                            }
                            for z in zones
                        ]
                except Exception as e:
                    print(f"Error building swing zones: {e}")
            
            # Trendlines - from Highs_Lows.py (market_structure logic)
            if 'trendlines' in indicators:
                try:
                    trendlines = get_trendlines(df, swings=None, tol=0.004, min_points=3, r2_min=0.85)
                    
                    # Convert indices to timestamps for frontend
                    result['trendlines'] = {
                        'support': [
                            {
                                'slope': line['slope'],
                                'intercept': line['intercept'],
                                'start_time': int(df.index[line['start_index']].timestamp()),
                                'end_time': int(df.index[line['end_index']].timestamp()),
                                'start_price': line['start_price'],
                                'end_price': line['end_price'],
                                'r2': line['r2'],
                                'score': line['score']
                            }
                            for line in trendlines.get('support', [])
                        ],
                        'resistance': [
                            {
                                'slope': line['slope'],
                                'intercept': line['intercept'],
                                'start_time': int(df.index[line['start_index']].timestamp()),
                                'end_time': int(df.index[line['end_index']].timestamp()),
                                'start_price': line['start_price'],
                                'end_price': line['end_price'],
                                'r2': line['r2'],
                                'score': line['score']
                            }
                            for line in trendlines.get('resistance', [])
                        ]
                    }
                except Exception as e:
                    print(f"Error calculating trendlines: {e}")
            
            # Volume and Volume EMA
            if 'showVolume' in indicators or 'volumeEma' in indicators:
                if 'Volume' in df.columns and not df['Volume'].isna().all():
                    # Volume data
                    if 'showVolume' in indicators:
                        volume_data = []
                        for idx, row in df.iterrows():
                            volume_data.append({
                                'time': int(idx.timestamp()),
                                'value': float(row['Volume']),
                                'color': '#26a69a' if row['Close'] >= row['Open'] else '#ef5350'
                            })
                        result['volume'] = volume_data
                    
                    # Volume 20 EMA
                    if 'volumeEma' in indicators:
                        volume_ema = df['Volume'].ewm(span=20, adjust=False).mean()
                        result['volumeEma'] = self._format_line_data(df.index, volume_ema)
            
            return result
            
        except Exception as e:
            raise Exception(f"Error calculating indicators for {ticker}: {str(e)}")
    
    def _format_line_data(self, index, values):
        """Convert pandas data to lightweight-charts line format"""
        data = []
        for i, val in enumerate(values):
            if pd.notna(val):
                data.append({
                    "time": int(index[i].timestamp()),
                    "value": float(val)
                })
        return data

"""
SQLite database for dashboard state persistence
"""
import sqlite3
import json
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).parent / "dashboard_state.db"


def init_db():
    """Initialize the database with required tables"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS dashboard_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            tickers TEXT NOT NULL,
            interval TEXT NOT NULL,
            period TEXT NOT NULL,
            refresh_rate INTEGER NOT NULL,
            indicators TEXT NOT NULL,
            sidebar_open INTEGER NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Insert default state if table is empty
    cursor.execute("SELECT COUNT(*) FROM dashboard_state")
    if cursor.fetchone()[0] == 0:
        default_state = {
            "tickers": json.dumps(["RELIANCE.NS", "TCS.NS", "INFY.NS"]),
            "interval": "15m",
            "period": "1d",
            "refresh_rate": 30,
            "indicators": json.dumps({
                "ema5": False,
                "ema9": True,
                "ema21": True,
                "ema50": False,
                "ema200": False,
                "vwap": False,
                "swingHighLow": True,
                "swingZones": False,
                "supportResistance": False,
                "trendlines": False,
                "pdhPdl": False,
                "fvg": False,
                "demandSupply": False,
                "hwLevels": False,
                "candlestick": True,
            }),
            "sidebar_open": 1
        }
        
        cursor.execute("""
            INSERT INTO dashboard_state 
            (id, tickers, interval, period, refresh_rate, indicators, sidebar_open)
            VALUES (1, ?, ?, ?, ?, ?, ?)
        """, (
            default_state["tickers"],
            default_state["interval"],
            default_state["period"],
            default_state["refresh_rate"],
            default_state["indicators"],
            default_state["sidebar_open"]
        ))
    
    conn.commit()
    conn.close()


def get_dashboard_state() -> Optional[dict]:
    """Get the current dashboard state"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT tickers, interval, period, refresh_rate, indicators, sidebar_open
            FROM dashboard_state WHERE id = 1
        """)
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                "tickers": json.loads(row[0]),
                "interval": row[1],
                "period": row[2],
                "refreshRate": row[3],
                "indicators": json.loads(row[4]),
                "sidebarOpen": bool(row[5])
            }
        return None
    except Exception as e:
        print(f"Error getting dashboard state: {e}")
        return None


def save_dashboard_state(state: dict):
    """Save the dashboard state"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE dashboard_state
            SET tickers = ?,
                interval = ?,
                period = ?,
                refresh_rate = ?,
                indicators = ?,
                sidebar_open = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = 1
        """, (
            json.dumps(state.get("tickers", [])),
            state.get("interval", "15m"),
            state.get("period", "1d"),
            state.get("refreshRate", 30),
            json.dumps(state.get("indicators", {})),
            1 if state.get("sidebarOpen", True) else 0
        ))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error saving dashboard state: {e}")
        return False


def clear_dashboard_state():
    """Clear all tickers but keep other settings"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE dashboard_state
            SET tickers = '[]',
                updated_at = CURRENT_TIMESTAMP
            WHERE id = 1
        """)
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error clearing dashboard state: {e}")
        return False


# Initialize database on import
init_db()

"""
database.py
===========
SQLite database for storing user preferences (global indicator settings).
"""

import sqlite3
import json
import logging
from pathlib import Path

# Database path
DB_PATH = Path(__file__).parent.parent / "data" / "preferences.db"
DB_PATH.parent.mkdir(exist_ok=True)

def get_connection():
    """Get SQLite connection."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize database schema."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Global preferences table (single row for all settings)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS global_preferences (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            indicators TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Recent tickers table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS recent_tickers (
            ticker TEXT PRIMARY KEY,
            last_accessed TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    conn.close()
    logging.info("Database initialized")

def save_global_indicators(indicators: dict) -> bool:
    """Save global indicator preferences (applies to all stocks)."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        indicators_json = json.dumps(indicators)
        
        cursor.execute("""
            INSERT OR REPLACE INTO global_preferences (id, indicators, updated_at)
            VALUES (1, ?, CURRENT_TIMESTAMP)
        """, (indicators_json,))
        
        conn.commit()
        conn.close()
        logging.info("Saved global indicator preferences")
        return True
    except Exception as e:
        logging.error(f"Error saving global preferences: {e}")
        return False

def get_global_indicators() -> dict | None:
    """Get global indicator preferences."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT indicators FROM global_preferences WHERE id = 1
        """)
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return json.loads(row['indicators'])
        return None
    except Exception as e:
        logging.error(f"Error getting global preferences: {e}")
        return None

def update_recent_ticker(ticker: str):
    """Update recent ticker access time."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO recent_tickers (ticker, last_accessed)
            VALUES (?, CURRENT_TIMESTAMP)
        """, (ticker,))
        
        conn.commit()
        conn.close()
    except Exception as e:
        logging.error(f"Error updating recent ticker {ticker}: {e}")

def get_recent_tickers(limit: int = 20) -> list[str]:
    """Get recent tickers, ordered by last accessed."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT ticker FROM recent_tickers
            ORDER BY last_accessed DESC
            LIMIT ?
        """, (limit,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [row['ticker'] for row in rows]
    except Exception as e:
        logging.error(f"Error getting recent tickers: {e}")
        return []

def delete_recent_ticker(ticker: str):
    """Delete a ticker from recent list."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            DELETE FROM recent_tickers WHERE ticker = ?
        """, (ticker,))
        
        conn.commit()
        conn.close()
    except Exception as e:
        logging.error(f"Error deleting recent ticker {ticker}: {e}")

# Initialize database on import
init_db()

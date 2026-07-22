import sqlite3
import os
import logging
from datetime import datetime

logger = logging.getLogger("NetworkMonitor")

DB_FILE = "network_monitor.db"

def get_db_connection():
    """Establishes a thread-safe connection to the SQLite database."""
    conn = sqlite3.connect(DB_FILE, timeout=10)
    # Return rows as dictionaries for easier data access
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes database tables if they do not exist."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. History table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        upload_speed REAL,
        download_speed REAL,
        active_connections INTEGER,
        status TEXT
    )
    """)
    
    # 2. Alerts table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        type TEXT,
        message TEXT,
        severity TEXT
    )
    """)
    
    # 3. Settings table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )
    """)
    
    # Insert default settings if not exists
    default_settings = {
        "refresh_interval": "1.0",
        "download_threshold": "10.0",  # MB/s
        "upload_threshold": "5.0",     # MB/s
        "max_connections": "150",
        "auto_start": "1",
        "theme": "Dark",
        "sound_alerts": "1",
        "known_ips": "127.0.0.1,8.8.8.8,8.8.4.4"
    }
    
    for key, val in default_settings.items():
        cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, val))
        
    conn.commit()
    conn.close()
    logger.info("Database initialized successfully.")

# --- SETTINGS GETTERS / SETTERS ---

def get_setting(key: str, default: str = "") -> str:
    """Retrieves a setting value by key."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cursor.fetchone()
        conn.close()
        return row["value"] if row else default
    except Exception as e:
        logger.error(f"Error getting setting {key}: {e}")
        return default

def save_setting(key: str, value: str):
    """Saves a setting key-value pair."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Error saving setting {key}={value}: {e}")

# --- HISTORY METHODS ---

def save_history(upload_speed: float, download_speed: float, active_connections: int, status: str):
    """Inserts a network monitoring snapshot into the history table."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO history (upload_speed, download_speed, active_connections, status) VALUES (?, ?, ?, ?)",
            (upload_speed, download_speed, active_connections, status)
        )
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Error saving monitoring history: {e}")

def get_history(limit: int = 100) -> list:
    """Retrieves list of latest historical entries."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,))
        rows = cursor.fetchall()
        result = [dict(row) for row in rows]
        conn.close()
        return result
    except Exception as e:
        logger.error(f"Error retrieving history: {e}")
        return []

def clear_history():
    """Deletes all monitoring history and alerts."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM history")
        cursor.execute("DELETE FROM alerts")
        conn.commit()
        conn.close()
        logger.info("Database history and alerts cleared.")
    except Exception as e:
        logger.error(f"Error clearing history: {e}")

# --- ALERTS METHODS ---

def log_alert(alert_type: str, message: str, severity: str = "Warning"):
    """Logs a triggered network alert to the database."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO alerts (type, message, severity) VALUES (?, ?, ?)",
            (alert_type, message, severity)
        )
        conn.commit()
        conn.close()
        logger.warning(f"Alert logged [{severity}]: {message}")
    except Exception as e:
        logger.error(f"Error logging alert: {e}")

def get_alerts(limit: int = 50) -> list:
    """Retrieves list of latest logged alerts."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,))
        rows = cursor.fetchall()
        result = [dict(row) for row in rows]
        conn.close()
        return result
    except Exception as e:
        logger.error(f"Error retrieving alerts: {e}")
        return []

# --- STATISTICS METHODS ---

def get_statistics() -> dict:
    """Computes and returns monitoring stats based on stored history."""
    stats = {
        "max_download": 0.0,
        "max_upload": 0.0,
        "avg_download": 0.0,
        "avg_upload": 0.0,
        "peak_usage_time": "N/A",
        "total_records": 0,
        "total_data_sent_mb": 0.0,
        "total_data_recv_mb": 0.0
    }
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Today's max upload / download speeds (in KB/s)
        cursor.execute("""
            SELECT MAX(download_speed), MAX(upload_speed), AVG(download_speed), AVG(upload_speed), COUNT(*)
            FROM history 
            WHERE date(timestamp) = date('now', 'localtime')
        """)
        row = cursor.fetchone()
        if row and row[4] > 0:
            stats["max_download"] = row[0] or 0.0
            stats["max_upload"] = row[1] or 0.0
            stats["avg_download"] = row[2] or 0.0
            stats["avg_upload"] = row[3] or 0.0
            stats["total_records"] = row[4]
            
        # Total data approximation: (speed in KB/s) * 1 second refresh = total KB, / 1024 = MB
        # We query the total sum of speed records to estimate total volume
        cursor.execute("""
            SELECT SUM(download_speed), SUM(upload_speed)
            FROM history
        """)
        total_row = cursor.fetchone()
        if total_row:
            # We assume 1 second interval per record on average
            total_down_kb = total_row[0] or 0.0
            total_up_kb = total_row[1] or 0.0
            stats["total_data_recv_mb"] = total_down_kb / 1024.0
            stats["total_data_sent_mb"] = total_up_kb / 1024.0
            
        # Peak Usage Time (Hour of day with highest average download + upload speed today)
        cursor.execute("""
            SELECT strftime('%H:00', timestamp, 'localtime') as hr, AVG(download_speed + upload_speed) as avg_speed
            FROM history
            WHERE date(timestamp) = date('now', 'localtime')
            GROUP BY hr
            ORDER BY avg_speed DESC
            LIMIT 1
        """)
        peak_row = cursor.fetchone()
        if peak_row:
            stats["peak_usage_time"] = peak_row["hr"]
            
        conn.close()
    except Exception as e:
        logger.error(f"Error calculating database statistics: {e}")
        
    return stats

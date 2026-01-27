"""
SQLite Database Module for SHEIN Verse Product Monitor.

Handles storage of delivery results and seen products tracking.
"""
import sqlite3
from datetime import datetime, timedelta
from typing import List, Tuple, Optional
import config


def get_connection() -> sqlite3.Connection:
    """Get a database connection."""
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Initialize the database with required tables."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Table to track deliverable products
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS deliveries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_url TEXT NOT NULL,
            pincode TEXT NOT NULL,
            source_url TEXT NOT NULL,
            last_checked TIMESTAMP NOT NULL,
            notified INTEGER DEFAULT 0,
            UNIQUE(product_url, pincode, source_url)
        )
    """)
    
    # Table to track seen products (to avoid reprocessing)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS seen_products (
            product_url TEXT PRIMARY KEY,
            source_url TEXT NOT NULL,
            first_seen TIMESTAMP NOT NULL
        )
    """)
    
    # Index for faster queries
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_deliveries_notified 
        ON deliveries(notified)
    """)
    
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_deliveries_last_checked 
        ON deliveries(last_checked)
    """)
    
    conn.commit()
    conn.close()
    print("[DB] Database initialized successfully")


def save_result(product_url: str, pincode: str, source_url: str) -> bool:
    """
    Save a deliverable result to the database.
    Returns True if this is a NEW entry (should notify), False if it already exists.
    Uses explicit check to avoid SQLite UPSERT ambiguity.
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        # First check if this combination already exists
        cursor.execute("""
            SELECT id, notified FROM deliveries 
            WHERE product_url = ? AND pincode = ? AND source_url = ?
        """, (product_url, pincode, source_url))
        
        existing = cursor.fetchone()
        
        if existing is None:
            # New entry - insert with notified=0
            cursor.execute("""
                INSERT INTO deliveries (product_url, pincode, source_url, last_checked, notified)
                VALUES (?, ?, ?, ?, 0)
            """, (product_url, pincode, source_url, datetime.now()))
            conn.commit()
            print(f"[DB] New deliverable saved: {pincode}")
            return True  # This is new, should notify
        else:
            # Already exists - just update timestamp, don't change notified flag
            cursor.execute("""
                UPDATE deliveries SET last_checked = ?
                WHERE product_url = ? AND pincode = ? AND source_url = ?
            """, (datetime.now(), product_url, pincode, source_url))
            conn.commit()
            return False  # Already notified before
            
    except Exception as e:
        print(f"[DB] Error saving result: {e}")
        return False
    finally:
        conn.close()


def is_recent(product_url: str, pincode: str, source_url: str) -> bool:
    """
    Check if this product/pincode combination was recently checked.
    Returns True if checked within CACHE_EXPIRY_MINUTES.
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    expiry_time = datetime.now() - timedelta(minutes=config.CACHE_EXPIRY_MINUTES)
    
    cursor.execute("""
        SELECT 1 FROM deliveries 
        WHERE product_url = ? AND pincode = ? AND source_url = ? 
        AND last_checked > ?
    """, (product_url, pincode, source_url, expiry_time))
    
    result = cursor.fetchone() is not None
    conn.close()
    return result


def mark_seen(product_url: str, source_url: str) -> None:
    """Mark a product as seen (processed)."""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            INSERT OR IGNORE INTO seen_products (product_url, source_url, first_seen)
            VALUES (?, ?, ?)
        """, (product_url, source_url, datetime.now()))
        conn.commit()
    except Exception as e:
        print(f"[DB] Error marking seen: {e}")
    finally:
        conn.close()


def is_seen(product_url: str, source_url: str) -> bool:
    """Check if a product has already been seen/processed."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT 1 FROM seen_products 
        WHERE product_url = ? AND source_url = ?
    """, (product_url, source_url))
    
    result = cursor.fetchone() is not None
    conn.close()
    return result


def get_new_deliverables() -> List[Tuple[str, str]]:
    """
    Get all deliverable products that haven't been notified yet.
    Returns list of (product_url, pincode) tuples.
    Marks them as notified after retrieval.
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, product_url, pincode FROM deliveries 
        WHERE notified = 0
        ORDER BY last_checked DESC
    """)
    
    results = cursor.fetchall()
    deliverables = [(row['product_url'], row['pincode']) for row in results]
    
    # Mark all as notified
    if results:
        ids = [row['id'] for row in results]
        placeholders = ','.join('?' * len(ids))
        cursor.execute(f"""
            UPDATE deliveries SET notified = 1 
            WHERE id IN ({placeholders})
        """, ids)
        conn.commit()
    
    conn.close()
    return deliverables


def cleanup_old_entries(days: int = 7) -> int:
    """
    Remove entries older than specified days.
    Returns the number of entries removed.
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    cutoff_time = datetime.now() - timedelta(days=days)
    
    # Clean up old deliveries
    cursor.execute("""
        DELETE FROM deliveries WHERE last_checked < ?
    """, (cutoff_time,))
    deliveries_deleted = cursor.rowcount
    
    # Clean up old seen products
    cursor.execute("""
        DELETE FROM seen_products WHERE first_seen < ?
    """, (cutoff_time,))
    seen_deleted = cursor.rowcount
    
    conn.commit()
    conn.close()
    
    total_deleted = deliveries_deleted + seen_deleted
    if total_deleted > 0:
        print(f"[DB] Cleaned up {total_deleted} old entries")
    
    return total_deleted


def get_stats() -> dict:
    """Get database statistics for debugging."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) as count FROM seen_products")
    seen_count = cursor.fetchone()['count']
    
    cursor.execute("SELECT COUNT(*) as count FROM deliveries")
    delivery_count = cursor.fetchone()['count']
    
    cursor.execute("SELECT COUNT(*) as count FROM deliveries WHERE notified = 0")
    pending_count = cursor.fetchone()['count']
    
    conn.close()
    
    return {
        'seen_products': seen_count,
        'total_deliveries': delivery_count,
        'pending_notifications': pending_count
    }

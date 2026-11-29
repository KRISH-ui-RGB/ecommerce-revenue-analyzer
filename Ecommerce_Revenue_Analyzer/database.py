import sqlite3
from pathlib import Path
import pandas as pd

DB_PATH = Path(__file__).parent / "ecommerce.db"

def get_connection():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                order_date TEXT,
                customer_id TEXT,
                customer_segment TEXT,
                campaign_code TEXT,
                order_status TEXT,
                order_discount_pct REAL DEFAULT 0,
                refund_amount REAL DEFAULT 0,
                delivery_status TEXT
            )
        """)
        conn.commit()

def replace_orders(df):
    initialize_database()
    cols = ["order_id","order_date","customer_id","customer_segment","campaign_code",
            "order_status","order_discount_pct","refund_amount","delivery_status"]
    with get_connection() as conn:
        conn.execute("DELETE FROM orders")
        df[cols].to_sql("orders", conn, if_exists="append", index=False)

def get_orders():
    initialize_database()
    with get_connection() as conn:
        return pd.read_sql_query("SELECT * FROM orders ORDER BY order_date, order_id", conn)

def add_order(record):
    with get_connection() as conn:
        conn.execute("""INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                     tuple(record[k] for k in ["order_id","order_date","customer_id","customer_segment",
                                               "campaign_code","order_status","order_discount_pct",
                                               "refund_amount","delivery_status"]))
        conn.commit()

def update_order(order_id, record):
    with get_connection() as conn:
        conn.execute("""UPDATE orders SET order_date=?, customer_id=?, customer_segment=?,
                     campaign_code=?, order_status=?, order_discount_pct=?, refund_amount=?,
                     delivery_status=? WHERE order_id=?""",
                     (record["order_date"], record["customer_id"], record["customer_segment"],
                      record["campaign_code"], record["order_status"], record["order_discount_pct"],
                      record["refund_amount"], record["delivery_status"], order_id))
        conn.commit()

def delete_order(order_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM orders WHERE order_id=?", (order_id,))
        conn.commit()

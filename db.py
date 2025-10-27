import sqlite3
import json
from datetime import datetime

DATABASE = 'orders.db'

def get_db_connection():
    """Create a database connection"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize the database with tables"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_phone TEXT NOT NULL,
            customer_name TEXT,
            order_items TEXT NOT NULL,
            total_price REAL,
            status TEXT NOT NULL DEFAULT 'pending',
            approval_status TEXT NOT NULL DEFAULT 'pending_approval',
            action_type TEXT NOT NULL DEFAULT 'place_order',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    conn.commit()
    conn.close()
    print("Database initialized successfully!")

def create_order(customer_phone, order_items, customer_name=None, total_price=0):
    """Create a new order"""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Convert order items to JSON string
    items_json = json.dumps(order_items)

    cursor.execute('''
        INSERT INTO orders (customer_phone, customer_name, order_items, total_price, status)
        VALUES (?, ?, ?, ?, 'pending')
    ''', (customer_phone, customer_name, items_json, total_price))

    order_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return order_id

def get_order(order_id):
    """Get order by ID"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM orders WHERE id = ?', (order_id,))
    order = cursor.fetchone()
    conn.close()

    return dict(order) if order else None

def get_orders_by_phone(customer_phone, limit=5):
    """Get recent orders by customer phone number"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT * FROM orders
        WHERE customer_phone = ?
        ORDER BY created_at DESC
        LIMIT ?
    ''', (customer_phone, limit))

    orders = cursor.fetchall()
    conn.close()

    return [dict(order) for order in orders]

def update_order_status(order_id, new_status):
    """Update order status"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        UPDATE orders
        SET status = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    ''', (new_status, order_id))

    conn.commit()
    rows_affected = cursor.rowcount
    conn.close()

    return rows_affected > 0

def cancel_order(order_id):
    """Cancel an order"""
    return update_order_status(order_id, 'cancelled')

def get_latest_order_by_phone(customer_phone):
    """Get the most recent order for a customer"""
    orders = get_orders_by_phone(customer_phone, limit=1)
    return orders[0] if orders else None

def approve_order(order_id):
    """Approve an order"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        UPDATE orders
        SET approval_status = 'approved', updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    ''', (order_id,))

    conn.commit()
    rows_affected = cursor.rowcount
    conn.close()

    return rows_affected > 0

def decline_order(order_id):
    """Decline an order"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        UPDATE orders
        SET approval_status = 'declined', status = 'declined', updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    ''', (order_id,))

    conn.commit()
    rows_affected = cursor.rowcount
    conn.close()

    return rows_affected > 0

def get_pending_approvals():
    """Get all orders pending approval"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT * FROM orders
        WHERE approval_status = 'pending_approval'
        ORDER BY created_at DESC
    ''')

    orders = cursor.fetchall()
    conn.close()

    return [dict(order) for order in orders]

def create_action_request(customer_phone, action_type, order_id=None, order_items=None, customer_name=None, total_price=0):
    """Create an action request (place, cancel, modify) that needs approval"""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Convert order items to JSON string if provided
    items_json = json.dumps(order_items) if order_items else json.dumps([])

    cursor.execute('''
        INSERT INTO orders (customer_phone, customer_name, order_items, total_price, status, approval_status, action_type)
        VALUES (?, ?, ?, ?, 'pending', 'pending_approval', ?)
    ''', (customer_phone, customer_name, items_json, total_price, action_type))

    action_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return action_id

# Initialize database when module is imported
init_db()

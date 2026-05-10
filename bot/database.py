import asyncpg
from bot.config import get_db_params
from datetime import datetime, timedelta

async def get_connection():
    params = get_db_params()
    return await asyncpg.connect(**params)

async def init_db():
    conn = await get_connection()
    try:
        # Users Table
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id BIGINT PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                joined_at TIMESTAMP,
                is_trial_used BOOLEAN DEFAULT FALSE
            )
        """)
        # Subscriptions Table
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS subscriptions (
                user_id BIGINT PRIMARY KEY REFERENCES users(user_id),
                plan_type TEXT,
                expiry_date TIMESTAMP,
                status TEXT
            )
        """)
        # Payments Table (For manual verification)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id SERIAL PRIMARY KEY,
                user_id BIGINT REFERENCES users(user_id),
                file_id TEXT,
                plan_type TEXT,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Settings Table (Prices, Wallets, etc.)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        
        # Initial Settings if not exist
        await conn.execute("INSERT INTO settings (key, value) VALUES ('monthly_price', '10') ON CONFLICT DO NOTHING")
        await conn.execute("INSERT INTO settings (key, value) VALUES ('annual_price', '100') ON CONFLICT DO NOTHING")
        await conn.execute("INSERT INTO settings (key, value) VALUES ('wallets', 'Zain Cash: 07800000000\nAsiacell: 07700000000') ON CONFLICT DO NOTHING")
        await conn.execute("INSERT INTO settings (key, value) VALUES ('trial_days', '3') ON CONFLICT DO NOTHING")
        await conn.execute("INSERT INTO settings (key, value) VALUES ('trial_enabled', 'false') ON CONFLICT DO NOTHING")

    finally:
        await conn.close()

# --- User Management ---
async def add_user(user_id, username, full_name):
    conn = await get_connection()
    try:
        await conn.execute(
            "INSERT INTO users (user_id, username, full_name, joined_at) VALUES ($1, $2, $3, $4) ON CONFLICT (user_id) DO NOTHING",
            user_id, username, full_name, datetime.now()
        )
    finally:
        await conn.close()

async def get_all_users():
    conn = await get_connection()
    try:
        return await conn.fetch("SELECT user_id, username, full_name FROM users")
    finally:
        await conn.close()

# --- Subscription Management ---
async def get_subscription(user_id):
    conn = await get_connection()
    try:
        return await conn.fetchrow("SELECT plan_type, expiry_date, status FROM subscriptions WHERE user_id = $1", user_id)
    finally:
        await conn.close()

async def activate_subscription(user_id, plan_days, plan_type="manual"):
    expiry_date = datetime.now() + timedelta(days=plan_days)
    conn = await get_connection()
    try:
        await conn.execute(
            "INSERT INTO subscriptions (user_id, plan_type, expiry_date, status) VALUES ($1, $2, $3, $4) "
            "ON CONFLICT (user_id) DO UPDATE SET plan_type = $2, expiry_date = $3, status = $4",
            user_id, plan_type, expiry_date, "active"
        )
    finally:
        await conn.close()

async def cancel_subscription(user_id):
    conn = await get_connection()
    try:
        await conn.execute("UPDATE subscriptions SET status = 'cancelled' WHERE user_id = $1", user_id)
    finally:
        await conn.close()

async def is_subscribed(user_id):
    sub = await get_subscription(user_id)
    if not sub:
        return False
    status = sub['status']
    expiry_date = sub['expiry_date']
    return status == "active" and expiry_date > datetime.now()

# --- Settings Management ---
async def get_setting(key):
    conn = await get_connection()
    try:
        val = await conn.fetchval("SELECT value FROM settings WHERE key = $1", key)
        return val
    finally:
        await conn.close()

async def update_setting(key, value):
    conn = await get_connection()
    try:
        await conn.execute("INSERT INTO settings (key, value) VALUES ($1, $2) ON CONFLICT (key) DO UPDATE SET value = $2", key, str(value))
    finally:
        await conn.close()

# --- Payment Management ---
async def add_payment_request(user_id, file_id, plan_type):
    conn = await get_connection()
    try:
        return await conn.fetchval(
            "INSERT INTO payments (user_id, file_id, plan_type) VALUES ($1, $2, $3) RETURNING id",
            user_id, file_id, plan_type
        )
    finally:
        await conn.close()

async def update_payment_status(payment_id, status):
    conn = await get_connection()
    try:
        await conn.execute("UPDATE payments SET status = $1 WHERE id = $2", status, payment_id)
    finally:
        await conn.close()

async def get_payment(payment_id):
    conn = await get_connection()
    try:
        return await conn.fetchrow("SELECT * FROM payments WHERE id = $1", payment_id)
    finally:
        await conn.close()

"""PostgreSQL persistence helpers for Digital Shop Bot."""
import os, hashlib, uuid
from contextlib import asynccontextmanager
import asyncpg

_pool = None

async def init_db():
    global _pool
    dsn = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")
    if not dsn:
        raise RuntimeError("DATABASE_URL is required (Render PostgreSQL Internal Database URL).")
    _pool = await asyncpg.create_pool(dsn=dsn, min_size=1, max_size=int(os.getenv("DB_POOL_MAX","5")), command_timeout=30)
    async with _pool.acquire() as c:
        path = os.path.join(os.path.dirname(__file__), "digital_shop_schema.sql")
        with open(path, encoding="utf-8") as f:
            await c.execute(f.read())
    return _pool

def pool():
    if _pool is None: raise RuntimeError("Database is not initialized")
    return _pool

async def touch_user(user):
    async with pool().acquire() as c:
        await c.execute("""INSERT INTO shop_users(user_id,username,full_name) VALUES($1,$2,$3)
        ON CONFLICT(user_id) DO UPDATE SET username=EXCLUDED.username,full_name=EXCLUDED.full_name,last_seen_at=now()""",
        user.id, user.username, user.full_name or "")

async def list_products(category_id=None, query=None, limit=20, offset=0):
    async with pool().acquire() as c:
        if query:
            return await c.fetch("""SELECT * FROM products WHERE is_active AND name ILIKE $1
            ORDER BY is_featured DESC,id DESC LIMIT $2 OFFSET $3""", f"%{query}%", limit, offset)
        if category_id:
            return await c.fetch("""SELECT * FROM products WHERE is_active AND category_id=$1
            ORDER BY is_featured DESC,id DESC LIMIT $2 OFFSET $3""", category_id, limit, offset)
        return await c.fetch("SELECT * FROM products WHERE is_active ORDER BY is_featured DESC,id DESC LIMIT $1 OFFSET $2",limit,offset)

async def get_product(product_id):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM products WHERE id=$1 AND is_active",product_id)

async def create_order(user_id, product_id, quantity, idempotency_key):
    async with pool().acquire() as c:
        async with c.transaction():
            product = await c.fetchrow("SELECT * FROM products WHERE id=$1 AND is_active FOR UPDATE",product_id)
            if not product: raise ValueError("Product is unavailable.")
            if quantity < 1 or quantity > product["max_per_order"]: raise ValueError("Invalid quantity.")
            stock = await c.fetch("SELECT id,payload FROM stock_items WHERE product_id=$1 AND status='available' AND (expires_at IS NULL OR expires_at>now()) ORDER BY id FOR UPDATE SKIP LOCKED LIMIT $2",product_id,quantity)
            if len(stock) < quantity: raise ValueError("Insufficient stock.")
            wallet = await c.fetchrow("SELECT balance_paise,frozen FROM wallets WHERE user_id=$1 FOR UPDATE",user_id)
            total = int(product["price_paise"]) * quantity
            if not wallet or wallet["frozen"] or wallet["balance_paise"] < total: raise ValueError("Insufficient or frozen wallet.")
            order_id = uuid.uuid4()
            await c.execute("INSERT INTO orders(id,user_id,total_paise,status,idempotency_key) VALUES($1,$2,$3,'paid',$4)",order_id,user_id,total,idempotency_key)
            await c.execute("INSERT INTO order_items(order_id,product_id,quantity,unit_price_paise,delivered_at) VALUES($1,$2,$3,$4,now())",order_id,product_id,quantity,product["price_paise"])
            await c.execute("UPDATE stock_items SET status='delivered' WHERE id=ANY($1::bigint[])",[r["id"] for r in stock])
            await c.execute("UPDATE wallets SET balance_paise=balance_paise-$2,updated_at=now() WHERE user_id=$1",user_id,total)
            await c.execute("INSERT INTO wallet_ledger(user_id,amount_paise,direction,reason,reference) VALUES($1,$2,'debit','Digital product purchase',$3)",user_id,total,str(order_id))
            return order_id, total, [r["payload"] for r in stock]

async def wallet_balance(user_id):
    async with pool().acquire() as c:
        row=await c.fetchrow("SELECT balance_paise,frozen FROM wallets WHERE user_id=$1",user_id)
        return (row["balance_paise"],row["frozen"]) if row else (0,False)

def hash_payload(payload):
    return hashlib.sha256(payload.strip().encode()).hexdigest()

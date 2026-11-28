"""PostgreSQL persistence helpers for Digital Shop Bot."""
import os, hashlib, uuid
from contextlib import asynccontextmanager
import asyncpg

_pool = None

async def init_db():
    global _pool
    dsn = os.getenv("TEST_DATABASE_URL") if os.getenv("SHOP_TEST_MODE","0")=="1" else (os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL"))
    if os.getenv("SHOP_TEST_MODE","0")=="1" and (not dsn or dsn == os.getenv("DATABASE_URL") or dsn == os.getenv("POSTGRES_URL")):
        raise RuntimeError("Test mode requires a separate TEST_DATABASE_URL; refusing production DB.")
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
        await c.execute("INSERT INTO wallets(user_id) VALUES($1) ON CONFLICT DO NOTHING", user.id)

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
            existing = await c.fetchrow("SELECT id,total_paise FROM orders WHERE idempotency_key=$1",idempotency_key)
            if existing: raise ValueError("Duplicate purchase request.")
            product = await c.fetchrow("SELECT * FROM products WHERE id=$1 AND is_active FOR UPDATE",product_id)
            if not product: raise ValueError("Product is unavailable.")
            if quantity < 1 or quantity > product["max_per_order"]: raise ValueError("Invalid quantity.")
            stock = await c.fetch("SELECT id,payload FROM stock_items WHERE product_id=$1 AND status='available' AND (expires_at IS NULL OR expires_at>now()) ORDER BY id LIMIT $2 FOR UPDATE SKIP LOCKED",product_id,quantity)
            if len(stock) < quantity: raise ValueError("Insufficient stock.")
            wallet = await c.fetchrow("SELECT balance_paise,frozen FROM wallets WHERE user_id=$1 FOR UPDATE",user_id)
            base_total = int(product["price_paise"]) * quantity
            discount = await c.fetchval("SELECT discount_percent FROM bulk_discounts WHERE product_id=$1 AND min_quantity<=$2 AND is_active ORDER BY min_quantity DESC LIMIT 1", product_id, quantity) or 0
            total = max(0, base_total - int(base_total * float(discount) / 100))
            if not wallet or wallet["frozen"] or wallet["balance_paise"] < total: raise ValueError("Insufficient or frozen wallet.")
            order_id = uuid.uuid4()
            await c.execute("INSERT INTO orders(id,user_id,total_paise,status,idempotency_key) VALUES($1,$2,$3,'paid',$4)",order_id,user_id,total,idempotency_key)
            await c.execute("INSERT INTO order_items(order_id,product_id,quantity,unit_price_paise,delivered_at) VALUES($1,$2,$3,$4,now())",order_id,product_id,quantity,product["price_paise"])
            await c.execute("UPDATE stock_items SET status='delivered' WHERE id=ANY($1::bigint[])",[r["id"] for r in stock])
            await c.execute("UPDATE wallets SET balance_paise=balance_paise-$2,updated_at=now() WHERE user_id=$1",user_id,total)
            await c.execute("INSERT INTO wallet_ledger(user_id,amount_paise,direction,reason,reference) VALUES($1,$2,'debit','Digital product purchase',$3)",user_id,total,str(order_id))
            await c.execute("INSERT INTO daily_sales(day,orders_count,gross_paise) VALUES(current_date,1,$1) ON CONFLICT(day) DO UPDATE SET orders_count=daily_sales.orders_count+1,gross_paise=daily_sales.gross_paise+EXCLUDED.gross_paise", total)
            # One-time referral reward, credited only after the referred user's first paid order.
            referral = await c.fetchrow("UPDATE referrals SET reward_paise=500 WHERE referred_id=$1 AND reward_paise=0 RETURNING referrer_id", user_id)
            if referral:
                await c.execute("UPDATE wallets SET balance_paise=balance_paise+500,updated_at=now() WHERE user_id=$1", referral["referrer_id"])
                await c.execute("INSERT INTO wallet_ledger(user_id,amount_paise,direction,reason,reference) VALUES($1,500,'credit','Referral reward',$2) ON CONFLICT(reference) DO NOTHING", referral["referrer_id"], "referral:"+str(user_id))
            return order_id, total, [r["payload"] for r in stock]

async def wallet_balance(user_id):
    async with pool().acquire() as c:
        row=await c.fetchrow("SELECT balance_paise,frozen FROM wallets WHERE user_id=$1",user_id)
        return (row["balance_paise"],row["frozen"]) if row else (0,False)

def hash_payload(payload):
    return hashlib.sha256(payload.strip().encode()).hexdigest()


# Ordered trust-building features: refund/replacement, bulk discounts, referrals, reports.
async def request_refund(user_id, order_id, reason):
    import uuid
    async with pool().acquire() as conn:
        async with conn.transaction():
            order = await conn.fetchrow("SELECT total_paise FROM orders WHERE id=$1 AND user_id=$2 AND status='paid' FOR UPDATE", uuid.UUID(str(order_id)), user_id)
            if not order: raise ValueError("Paid order not found or not eligible.")
            return await conn.fetchrow("INSERT INTO refund_requests(order_id,user_id,reason,amount_paise) VALUES($1,$2,$3,$4) RETURNING id", uuid.UUID(str(order_id)), user_id, reason[:1000], order["total_paise"])

async def review_refund(request_id, admin_id, approve):
    async with pool().acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow("SELECT * FROM refund_requests WHERE id=$1 AND status='pending' FOR UPDATE", request_id)
            if not row: raise ValueError("Refund request is no longer pending.")
            status = "approved" if approve else "rejected"
            await conn.execute("UPDATE refund_requests SET status=$2,reviewed_by=$3,reviewed_at=now() WHERE id=$1", request_id, status, admin_id)
            if approve:
                await conn.execute("UPDATE wallets SET balance_paise=balance_paise+$2,updated_at=now() WHERE user_id=$1", row["user_id"], row["amount_paise"])
                await conn.execute("INSERT INTO wallet_ledger(user_id,amount_paise,direction,reason,reference) VALUES($1,$2,'credit','Approved order refund',$3)", row["user_id"], row["amount_paise"], "refund:"+str(request_id))
                await conn.execute("UPDATE orders SET status='refunded' WHERE id=$1", row["order_id"])
                await conn.execute("UPDATE daily_sales SET refunds_paise=refunds_paise+$2 WHERE day=(SELECT created_at::date FROM orders WHERE id=$1)", row["order_id"], row["amount_paise"])
            return status

async def request_replacement(user_id, order_id, reason):
    import uuid
    async with pool().acquire() as conn:
        return await conn.fetchrow("INSERT INTO replacement_requests(order_id,user_id,reason) SELECT id,user_id,$3 FROM orders WHERE id=$1 AND user_id=$2 AND status='paid' RETURNING id", uuid.UUID(str(order_id)), user_id, reason[:1000])

async def create_referral(referrer_id, referred_id):
    if referrer_id == referred_id: return False
    async with pool().acquire() as conn:
        async with conn.transaction():
            exists = await conn.fetchval("SELECT 1 FROM referral_rewards WHERE referred_id=$1", referred_id)
            if exists: return False
            await conn.execute("INSERT INTO referral_rewards(referrer_id,referred_id,reward_paise) VALUES($1,$2,0)", referrer_id, referred_id)
            return True

async def sales_report(days=30):
    async with pool().acquire() as conn:
        return await conn.fetch("SELECT day,orders_count,gross_paise,refunds_paise FROM daily_sales WHERE day>=current_date-$1::int ORDER BY day DESC", days)

async def set_bulk_discount(product_id, min_quantity, discount_percent):
    if min_quantity < 2 or not 0 < discount_percent <= 90: raise ValueError("Invalid bulk discount.")
    async with pool().acquire() as conn:
        await conn.execute("INSERT INTO bulk_discounts(product_id,min_quantity,discount_percent) VALUES($1,$2,$3) ON CONFLICT(product_id,min_quantity) DO UPDATE SET discount_percent=EXCLUDED.discount_percent,is_active=TRUE", product_id, min_quantity, discount_percent)

async def enqueue_broadcast(admin_id, message, bot_id="default", payload=None):
    import json
    async with pool().acquire() as conn:
        return await conn.fetchval("INSERT INTO broadcast_jobs(created_by,message,bot_id,payload) VALUES($1,$2,$3,$4::jsonb) RETURNING id", admin_id, message, bot_id, json.dumps(payload or {}))


async def close():
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None

async def stock_count(product_id):
    async with pool().acquire() as c:
        return await c.fetchval("SELECT count(*) FROM stock_items WHERE product_id=$1 AND status='available' AND (expires_at IS NULL OR expires_at>now())",product_id)

async def add_product(name,description,price_paise):
    if price_paise<0 or not name.strip(): raise ValueError("Invalid product details.")
    async with pool().acquire() as c:
        return await c.fetchval("INSERT INTO products(name,description,price_paise) VALUES($1,$2,$3) RETURNING id",name.strip()[:180],description[:4000],price_paise)

async def add_stock(product_id,payload):
    payload=payload.strip()
    if not payload: raise ValueError("Stock payload is empty.")
    async with pool().acquire() as c:
        exists=await c.fetchval("SELECT 1 FROM products WHERE id=$1",product_id)
        if not exists: raise ValueError("Product not found.")
        status=await c.execute("INSERT INTO stock_items(product_id,payload,payload_hash) VALUES($1,$2,$3) ON CONFLICT(payload_hash) DO NOTHING",product_id,payload,hash_payload(payload))
        if status.endswith("0"): raise ValueError("Duplicate stock payload.")
async def list_orders(user_id,limit=20):
    async with pool().acquire() as c:
        return await c.fetch("SELECT id,total_paise,status,created_at FROM orders WHERE user_id=$1 ORDER BY created_at DESC LIMIT $2",user_id,limit)
async def get_order(user_id,order_id):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT id,total_paise,status,created_at FROM orders WHERE id=$1::uuid AND user_id=$2",str(order_id),user_id)
async def register_referral(referrer_id,referred_id):
    if referrer_id==referred_id: return False
    async with pool().acquire() as c:
        async with c.transaction():
            exists=await c.fetchval("SELECT 1 FROM referrals WHERE referred_id=$1",referred_id)
            if exists: return False
            valid=await c.fetchval("SELECT 1 FROM shop_users WHERE user_id=$1",referrer_id)
            if not valid: return False
            await c.execute("INSERT INTO referrals(referrer_id,referred_id) VALUES($1,$2)",referrer_id,referred_id)
            return True
async def create_support(user_id,message):
    async with pool().acquire() as c:
        return await c.fetchval("INSERT INTO support_tickets(user_id,subject,message) VALUES($1,$2,$3) RETURNING id",user_id,message[:80],message[:4000])
async def create_deposit(user_id,amount_paise,utr):
    if amount_paise<=0: raise ValueError("Amount must be positive.")
    async with pool().acquire() as c:
        return await c.fetchval("INSERT INTO deposits(user_id,amount_paise,utr) VALUES($1,$2,$3) RETURNING id",user_id,amount_paise,utr)
async def review_deposit(deposit_id,admin_id,approve):
    async with pool().acquire() as c:
        async with c.transaction():
            row=await c.fetchrow("SELECT * FROM deposits WHERE id=$1 AND status='pending' FOR UPDATE",deposit_id)
            if not row: raise ValueError("Pending deposit not found.")
            status="approved" if approve else "rejected"
            await c.execute("UPDATE deposits SET status=$2,reviewed_by=$3,reviewed_at=now() WHERE id=$1",deposit_id,status,admin_id)
            if approve:
                await c.execute("UPDATE wallets SET balance_paise=balance_paise+$2,updated_at=now() WHERE user_id=$1",row["user_id"],row["amount_paise"])
                await c.execute("INSERT INTO wallet_ledger(user_id,amount_paise,direction,reason,reference) VALUES($1,$2,'credit','Admin-approved deposit',$3)",row["user_id"],row["amount_paise"],"deposit:"+str(deposit_id))
            return status
async def pending_deposits():
    async with pool().acquire() as c: return await c.fetch("SELECT * FROM deposits WHERE status='pending' ORDER BY id LIMIT 30")
async def pending_refunds():
    async with pool().acquire() as c: return await c.fetch("SELECT * FROM refund_requests WHERE status='pending' ORDER BY id LIMIT 30")
async def admin_credit(user_id,amount_paise,admin_id):
    if amount_paise<=0: raise ValueError("Amount must be positive.")
    async with pool().acquire() as c:
        async with c.transaction():
            await c.execute("INSERT INTO wallets(user_id) VALUES($1) ON CONFLICT DO NOTHING",user_id)
            await c.execute("UPDATE wallets SET balance_paise=balance_paise+$2,updated_at=now() WHERE user_id=$1",user_id,amount_paise)
            await c.execute("INSERT INTO wallet_ledger(user_id,amount_paise,direction,reason,reference) VALUES($1,$2,'credit','Admin wallet credit',$3)",user_id,amount_paise,"admin:"+str(uuid.uuid4()))
            await c.execute("INSERT INTO audit_log(actor_id,action,entity_type,entity_id) VALUES($1,'wallet_credit','user',$2)",admin_id,str(user_id))

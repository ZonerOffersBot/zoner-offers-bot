-- Digital Shop PostgreSQL schema. All monetary values are integer paise.
CREATE TABLE IF NOT EXISTS shop_users (
 user_id BIGINT PRIMARY KEY, username TEXT, full_name TEXT, language TEXT NOT NULL DEFAULT 'en',
 is_banned BOOLEAN NOT NULL DEFAULT FALSE, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS categories (
 id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL UNIQUE, parent_id BIGINT REFERENCES categories(id),
 is_active BOOLEAN NOT NULL DEFAULT TRUE, sort_order INT NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS products (
 id BIGSERIAL PRIMARY KEY, category_id BIGINT REFERENCES categories(id), name TEXT NOT NULL,
 description TEXT NOT NULL DEFAULT '', price_paise BIGINT NOT NULL CHECK(price_paise >= 0),
 mrp_paise BIGINT CHECK(mrp_paise IS NULL OR mrp_paise >= price_paise),
 image_file_id TEXT, demo_file_id TEXT, delivery_type TEXT NOT NULL DEFAULT 'code',
 is_active BOOLEAN NOT NULL DEFAULT TRUE, is_featured BOOLEAN NOT NULL DEFAULT FALSE,
 max_per_order INT NOT NULL DEFAULT 10 CHECK(max_per_order > 0),
 created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS stock_items (
 id BIGSERIAL PRIMARY KEY, product_id BIGINT NOT NULL REFERENCES products(id),
 payload TEXT NOT NULL, payload_hash TEXT NOT NULL UNIQUE, status TEXT NOT NULL DEFAULT 'available'
 CHECK(status IN ('available','reserved','delivered','expired','bad')),
 expires_at TIMESTAMPTZ, batch_label TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS stock_available_idx ON stock_items(product_id,status,id);
CREATE TABLE IF NOT EXISTS wallets (
 user_id BIGINT PRIMARY KEY REFERENCES shop_users(user_id), balance_paise BIGINT NOT NULL DEFAULT 0 CHECK(balance_paise >= 0),
 frozen BOOLEAN NOT NULL DEFAULT FALSE, updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS wallet_ledger (
 id BIGSERIAL PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES shop_users(user_id),
 amount_paise BIGINT NOT NULL, direction TEXT NOT NULL CHECK(direction IN ('credit','debit')),
 reason TEXT NOT NULL, reference TEXT UNIQUE, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS deposits (
 id BIGSERIAL PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES shop_users(user_id),
 amount_paise BIGINT NOT NULL CHECK(amount_paise > 0), utr TEXT UNIQUE, proof_file_id TEXT,
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
 reviewed_by BIGINT, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), reviewed_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS orders (
 id UUID PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES shop_users(user_id),
 total_paise BIGINT NOT NULL CHECK(total_paise >= 0), status TEXT NOT NULL DEFAULT 'pending',
 idempotency_key TEXT NOT NULL UNIQUE, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS order_items (
 id BIGSERIAL PRIMARY KEY, order_id UUID NOT NULL REFERENCES orders(id),
 product_id BIGINT NOT NULL REFERENCES products(id), quantity INT NOT NULL CHECK(quantity > 0),
 unit_price_paise BIGINT NOT NULL, delivered_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS promos (
 code TEXT PRIMARY KEY, discount_type TEXT NOT NULL CHECK(discount_type IN ('percent','fixed')),
 discount_value BIGINT NOT NULL CHECK(discount_value > 0), min_order_paise BIGINT NOT NULL DEFAULT 0,
 max_discount_paise BIGINT, uses_limit INT, uses_count INT NOT NULL DEFAULT 0,
 expires_at TIMESTAMPTZ, is_active BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE TABLE IF NOT EXISTS promo_redemptions (
 promo_code TEXT REFERENCES promos(code), user_id BIGINT REFERENCES shop_users(user_id),
 order_id UUID REFERENCES orders(id), PRIMARY KEY(promo_code,user_id,order_id)
);
CREATE TABLE IF NOT EXISTS referrals (
 referred_id BIGINT PRIMARY KEY REFERENCES shop_users(user_id), referrer_id BIGINT NOT NULL REFERENCES shop_users(user_id),
 reward_paise BIGINT NOT NULL DEFAULT 0, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS support_tickets (
 id BIGSERIAL PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES shop_users(user_id),
 subject TEXT NOT NULL, message TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
 priority TEXT NOT NULL DEFAULT 'normal', assigned_to BIGINT, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS audit_log (
 id BIGSERIAL PRIMARY KEY, actor_id BIGINT, action TEXT NOT NULL, entity_type TEXT,
 entity_id TEXT, metadata JSONB NOT NULL DEFAULT '{}'::jsonb, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS bot_settings (key TEXT PRIMARY KEY, value JSONB NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT now());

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

-- Refund/replacement + requested platform feature tables (287-300).
CREATE TABLE IF NOT EXISTS refund_requests (id BIGSERIAL PRIMARY KEY, order_id UUID NOT NULL REFERENCES orders(id), user_id BIGINT NOT NULL REFERENCES shop_users(user_id), reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')), amount_paise BIGINT NOT NULL CHECK(amount_paise>=0), reviewed_by BIGINT, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), reviewed_at TIMESTAMPTZ);
CREATE TABLE IF NOT EXISTS replacement_requests (id BIGSERIAL PRIMARY KEY, order_id UUID NOT NULL REFERENCES orders(id), user_id BIGINT NOT NULL REFERENCES shop_users(user_id), reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected','fulfilled')), created_at TIMESTAMPTZ NOT NULL DEFAULT now(), reviewed_by BIGINT);
CREATE TABLE IF NOT EXISTS bulk_discounts (id BIGSERIAL PRIMARY KEY, product_id BIGINT NOT NULL REFERENCES products(id), min_quantity INT NOT NULL CHECK(min_quantity>1), discount_percent NUMERIC(5,2) NOT NULL CHECK(discount_percent>0 AND discount_percent<=90), is_active BOOLEAN NOT NULL DEFAULT TRUE, UNIQUE(product_id,min_quantity));
CREATE TABLE IF NOT EXISTS referral_rewards (id BIGSERIAL PRIMARY KEY, referrer_id BIGINT NOT NULL REFERENCES shop_users(user_id), referred_id BIGINT NOT NULL UNIQUE REFERENCES shop_users(user_id), order_id UUID REFERENCES orders(id), reward_paise BIGINT NOT NULL DEFAULT 0 CHECK(reward_paise>=0), status TEXT NOT NULL DEFAULT 'pending', created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS daily_sales (day DATE PRIMARY KEY, orders_count BIGINT NOT NULL DEFAULT 0, gross_paise BIGINT NOT NULL DEFAULT 0, refunds_paise BIGINT NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS broadcast_jobs (id BIGSERIAL PRIMARY KEY, bot_id TEXT NOT NULL DEFAULT 'default', created_by BIGINT NOT NULL, message TEXT NOT NULL, payload JSONB NOT NULL DEFAULT '{}'::jsonb, status TEXT NOT NULL DEFAULT 'queued', scheduled_at TIMESTAMPTZ NOT NULL DEFAULT now(), sent_count INT NOT NULL DEFAULT 0, failed_count INT NOT NULL DEFAULT 0, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS payment_webhook_events (id BIGSERIAL PRIMARY KEY, provider TEXT NOT NULL, event_id TEXT NOT NULL UNIQUE, signature_valid BOOLEAN NOT NULL, payload JSONB NOT NULL, processed_at TIMESTAMPTZ);
CREATE TABLE IF NOT EXISTS currency_rates (currency TEXT PRIMARY KEY, rate_inr NUMERIC(18,8) NOT NULL CHECK(rate_inr>0), updated_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS bot_instances (bot_id TEXT PRIMARY KEY, token_secret_name TEXT NOT NULL, is_active BOOLEAN NOT NULL DEFAULT TRUE, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS reseller_api_keys (id BIGSERIAL PRIMARY KEY, owner_id BIGINT NOT NULL REFERENCES shop_users(user_id), key_hash TEXT NOT NULL UNIQUE, scopes TEXT[] NOT NULL DEFAULT ARRAY['catalog'], is_active BOOLEAN NOT NULL DEFAULT TRUE, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS jobs (id BIGSERIAL PRIMARY KEY, job_type TEXT NOT NULL, payload JSONB NOT NULL DEFAULT '{}'::jsonb, status TEXT NOT NULL DEFAULT 'queued', attempts INT NOT NULL DEFAULT 0, max_attempts INT NOT NULL DEFAULT 5, run_after TIMESTAMPTZ NOT NULL DEFAULT now(), last_error TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS jobs_ready_idx ON jobs(status,run_after);
CREATE TABLE IF NOT EXISTS metric_counters (name TEXT PRIMARY KEY, value BIGINT NOT NULL DEFAULT 0, updated_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS uptime_alerts (id BIGSERIAL PRIMARY KEY, bot_id TEXT NOT NULL, status TEXT NOT NULL, detail TEXT, notified_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS update_notices (id BIGSERIAL PRIMARY KEY, version TEXT NOT NULL UNIQUE, message TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), broadcast_job_id BIGINT REFERENCES broadcast_jobs(id));
CREATE TABLE IF NOT EXISTS order_replacements (id BIGSERIAL PRIMARY KEY, order_id UUID NOT NULL REFERENCES orders(id), old_stock_id BIGINT REFERENCES stock_items(id), new_stock_id BIGINT REFERENCES stock_items(id), admin_id BIGINT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());

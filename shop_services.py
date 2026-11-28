"""Background services for Digital Shop: durable queue, retry, metrics and webhook verification."""
import os, json, hmac, hashlib, asyncio, logging
from datetime import datetime, timezone
log=logging.getLogger("digital-shop.services")

async def enqueue_job(job_type, payload, delay_seconds=0):
    async with _db().acquire() as c:
        return await c.fetchval("INSERT INTO jobs(job_type,payload,run_after) VALUES($1,$2::jsonb,now()+($3::text||' seconds')::interval) RETURNING id",job_type,json.dumps(payload),int(delay_seconds))

async def claim_job():
    async with _db().acquire() as c:
        async with c.transaction():
            row=await c.fetchrow("SELECT * FROM jobs WHERE status='queued' AND run_after<=now() ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED")
            if not row: return None
            await c.execute("UPDATE jobs SET status='running',attempts=attempts+1 WHERE id=$1",row["id"])
            return dict(row)

async def finish_job(job_id, error=None):
    async with _db().acquire() as c:
        if error:
            await c.execute("""UPDATE jobs SET status=CASE WHEN attempts>=max_attempts THEN 'failed' ELSE 'queued' END,
            run_after=now()+LEAST(300, power(2,attempts)::int)*interval '1 second',last_error=$2 WHERE id=$1""",job_id,str(error)[:1000])
        else: await c.execute("UPDATE jobs SET status='done',last_error=NULL WHERE id=$1",job_id)

async def broadcast_worker(bot, bot_id="default", batch_size=25):
    """Send queued broadcast jobs in bounded batches; Telegram failures are retried."""
    async with _db().acquire() as c:
        jobs=await c.fetch("SELECT * FROM broadcast_jobs WHERE bot_id=$1 AND status IN ('queued','sending') AND scheduled_at<=now() ORDER BY id LIMIT 5",bot_id)
    for job in jobs:
        job_payload=job["payload"]
        if isinstance(job_payload,str): job_payload=json.loads(job_payload)
        async with _db().acquire() as c:
            recipients=await c.fetch("SELECT user_id FROM shop_users WHERE is_banned=FALSE AND user_id>$1 ORDER BY user_id LIMIT $2",int(job_payload.get("cursor",0)),batch_size)
        if not recipients:
            async with _db().acquire() as c: await c.execute("UPDATE broadcast_jobs SET status='completed' WHERE id=$1",job["id"])
            continue
        sent=failed=0
        for recipient in recipients:
            try: await bot.send_message(recipient["user_id"],job["message"]); sent+=1
            except Exception: failed+=1
        cursor=int(recipients[-1]["user_id"])
        async with _db().acquire() as c:
            await c.execute("UPDATE broadcast_jobs SET status='sending',sent_count=sent_count+$2,failed_count=failed_count+$3,payload=jsonb_set(payload,'{cursor}',to_jsonb($4::bigint),true) WHERE id=$1",job["id"],sent,failed,cursor)

async def increment_metric(name, amount=1):
    async with _db().acquire() as c:
        await c.execute("INSERT INTO metric_counters(name,value) VALUES($1,$2) ON CONFLICT(name) DO UPDATE SET value=metric_counters.value+EXCLUDED.value,updated_at=now()",name,amount)

async def metrics_text():
    async with _db().acquire() as c: rows=await c.fetch("SELECT name,value FROM metric_counters ORDER BY name")
    return "\n".join(f"digital_shop_{r['name']} {r['value']}" for r in rows)+"\n"

def verify_webhook_signature(raw_body: bytes, supplied_signature: str, secret: str):
    if not secret or not supplied_signature: return False
    expected=hmac.new(secret.encode(),raw_body,hashlib.sha256).hexdigest()
    candidate=supplied_signature.removeprefix("sha256=")
    return hmac.compare_digest(expected,candidate)

async def record_webhook(provider,event_id,signature_valid,payload):
    if not signature_valid: raise ValueError("Invalid payment webhook signature.")
    async with _db().acquire() as c:
        # Unique event ID makes retries idempotent.
        status=await c.execute("INSERT INTO payment_webhook_events(provider,event_id,signature_valid,payload) VALUES($1,$2,TRUE,$3::jsonb) ON CONFLICT(event_id) DO NOTHING",provider,event_id,json.dumps(payload))
        return status.endswith("1")

async def get_setting(key, default=None):
    async with _db().acquire() as c:
        row=await c.fetchrow("SELECT value FROM bot_settings WHERE key=$1",key)
        return row["value"] if row else default

async def set_setting(key,value):
    async with _db().acquire() as c:
        await c.execute("INSERT INTO bot_settings(key,value) VALUES($1,$2::jsonb) ON CONFLICT(key) DO UPDATE SET value=EXCLUDED.value,updated_at=now()",key,json.dumps(value))

async def notify_admins(bot,admin_ids,message):
    for admin_id in admin_ids:
        try: await bot.send_message(admin_id,message)
        except Exception: log.exception("Admin notification failed for %s",admin_id)

async def create_update_notice(version,message,admin_id):
    async with _db().acquire() as c:
        async with c.transaction():
            existing=await c.fetchval("SELECT id FROM update_notices WHERE version=$1",version)
            if existing: return existing
            job=await c.fetchval("INSERT INTO broadcast_jobs(created_by,message) VALUES($1,$2) RETURNING id",admin_id,message)
            return await c.fetchval("INSERT INTO update_notices(version,message,broadcast_job_id) VALUES($1,$2,$3) RETURNING id",version,message,job)

def _db():
    import shop_db
    return shop_db.pool()

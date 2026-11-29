"""Digital Shop Bot — production/test entry point. Legacy deal automation is intentionally not imported."""
import os, asyncio, logging, uuid
from html import escape
from telegram import Update, InlineKeyboardButton as B, InlineKeyboardMarkup as IM, ReplyKeyboardMarkup, KeyboardButton
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters
from checker_contact import request_own_contact_keyboard, verify_own_contact
import shop_db
import shop_services

logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"))
log=logging.getLogger("digital-shop")
ADMINS={int(x) for x in os.getenv("ADMIN_IDS",os.getenv("ADMIN_ID","")).split(",") if x.strip().isdigit()}
def is_admin(uid): return uid in ADMINS
def bottom():
    return ReplyKeyboardMarkup([[KeyboardButton("🛍️ Shop"),KeyboardButton("👛 Wallet")],[KeyboardButton("📦 My Orders"),KeyboardButton("🎁 Refer & Earn")],[KeyboardButton("🎫 Support"),KeyboardButton("👤 Profile")],[KeyboardButton("🛡️ Verify My Number")]],resize_keyboard=True)
def home():
    return IM([[B("🛍️ Browse Products",callback_data="catalog:0")],[B("🔎 Search",callback_data="search"),B("👛 Wallet",callback_data="wallet")],[B("📦 My Orders",callback_data="orders"),B("🎫 Support",callback_data="support")],[B("🎁 Referral",callback_data="referral"),B("ℹ️ Help",callback_data="help")],[B("🛡️ Verify My Number",callback_data="number_check")]])
def admin_keys():
    return IM([[B("➕ Add product",callback_data="adm:addproduct"),B("📦 Add stock",callback_data="adm:addstock")],[B("💳 Deposits",callback_data="adm:deposits"),B("↩️ Refunds",callback_data="adm:refunds")],[B("📊 Sales report",callback_data="adm:sales"),B("📣 Broadcast",callback_data="adm:broadcast")],[B("🏠 User menu",callback_data="home")]])
async def start(u,c):
    user=u.effective_user; await shop_db.touch_user(user)
    if c.args and c.args[0].startswith("ref_"):
        try: await shop_db.register_referral(int(c.args[0][4:]),user.id)
        except Exception: log.exception("Referral registration failed")
    await u.effective_message.reply_text("✨ <b>DIGITAL SHOP</b>\n━━━━━━━━━━━━━━━━\nWelcome! Buy digital products, receive instant delivery and manage your wallet.",parse_mode=ParseMode.HTML,reply_markup=bottom())
    await u.effective_message.reply_text("🏪 Main Menu",reply_markup=home())
async def catalog(q,offset=0):
    rows=await shop_db.list_products(limit=10,offset=offset); buttons=[]
    for p in rows: buttons.append([B(f"🛍️ {p['name'][:32]} · ₹{p['price_paise']/100:.2f}",callback_data=f"product:{p['id']}")])
    nav=[]
    if offset: nav.append(B("⬅️ Previous",callback_data=f"catalog:{max(0,offset-10)}"))
    if len(rows)==10: nav.append(B("Next ➡️",callback_data=f"catalog:{offset+10}"))
    if nav: buttons.append(nav)
    buttons.append([B("🏠 Home",callback_data="home")])
    await q.edit_message_text("🛍️ <b>PRODUCT CATALOG</b>\nChoose a product:",parse_mode=ParseMode.HTML,reply_markup=IM(buttons))
async def show_orders(q,uid):
    rows=await shop_db.list_orders(uid)
    buttons=[]
    for r in rows:
        buttons.append([B(f"📦 {str(r['id'])[:8]} · ₹{r['total_paise']/100:.2f} · {r['status']}",callback_data=f"order:{r['id']}")])
    buttons.append([B("🏠 Home",callback_data="home")])
    await q.edit_message_text("📦 <b>MY ORDERS</b>\nSelect an order to view details or request support.",parse_mode=ParseMode.HTML,reply_markup=IM(buttons))
async def callback(u,c):
    q=u.callback_query; await q.answer(); d=q.data; uid=q.from_user.id
    try:
        if d=="home": return await q.edit_message_text("🏪 Main Menu",reply_markup=home())
        if d=="number_check":
            await q.message.reply_text(
                "🛡️ <b>MY NUMBER VERIFICATION</b>\\n\\n"
                "Share your own Telegram contact to verify that you control this number.\\n"
                "Only your own contact is accepted. Other people's contacts are rejected.\\n\\n"
                "This verifies contact ownership only; it does not check third-party platform registrations.",
                parse_mode=ParseMode.HTML,
                reply_markup=request_own_contact_keyboard())
            return
        if d.startswith("catalog:"): return await catalog(q,int(d.split(":")[1]))
        if d.startswith("product:"):
            p=await shop_db.get_product(int(d.split(":")[1]))
            if not p: return await q.edit_message_text("Product unavailable.",reply_markup=home())
            c.user_data["buy_product"]=int(p["id"])
            stock=await shop_db.stock_count(int(p["id"]))
            txt=f"✨ <b>{escape(p['name'])}</b>\n\n{escape(p['description'])}\n\n💰 Price: ₹{p['price_paise']/100:.2f}\n📦 Available: {stock}"
            return await q.edit_message_text(txt,parse_mode=ParseMode.HTML,reply_markup=IM([[B("🛒 Buy 1",callback_data=f"buy:{p['id']}:1"),B("Buy 2",callback_data=f"buy:{p['id']}:2")],[B("Buy 5",callback_data=f"buy:{p['id']}:5"),B("Buy 10",callback_data=f"buy:{p['id']}:10")],[B("⬅️ Catalog",callback_data="catalog:0")]]))
        if d.startswith("buy:"):
            _,pid,qty=d.split(":"); oid,total,payloads=await shop_db.create_order(uid,int(pid),int(qty),str(uuid.uuid4()))
            await q.edit_message_text(f"✅ <b>Order confirmed</b>\nOrder: <code>{oid}</code>\nQuantity: {qty}\nTotal: ₹{total/100:.2f}\n\nYour digital items are being delivered privately.",parse_mode=ParseMode.HTML)
            for payload in payloads: await c.bot.send_message(uid,f"🎁 <b>Your delivery</b>\n<code>{escape(payload)}</code>",parse_mode=ParseMode.HTML)
            return
        if d=="wallet":
            bal,frozen=await shop_db.wallet_balance(uid)
            return await q.edit_message_text(f"👛 <b>MY WALLET</b>\nBalance: ₹{bal/100:.2f}\nStatus: {'Frozen' if frozen else 'Active'}\n\nTo add balance, use /deposit AMOUNT UTR. Admin approval is required; no gateway is active.",parse_mode=ParseMode.HTML,reply_markup=home())
        if d=="orders": return await show_orders(q,uid)
        if d.startswith("order:"):
            oid=d.split(":",1)[1]; row=await shop_db.get_order(uid,oid)
            if not row: return await q.edit_message_text("Order not found.",reply_markup=home())
            return await q.edit_message_text(f"📦 <b>ORDER DETAILS</b>\nID: <code>{row['id']}</code>\nAmount: ₹{row['total_paise']/100:.2f}\nStatus: {escape(row['status'])}\n\nNeed help with this order?",parse_mode=ParseMode.HTML,reply_markup=IM([[B("↩️ Request refund",callback_data=f"refund:{oid}")],[B("🔁 Request replacement",callback_data=f"replace:{oid}")],[B("⬅️ My orders",callback_data="orders")]]))
        if d.startswith("refund:"):
            oid=d.split(":",1)[1]; await shop_db.request_refund(uid,oid,"Customer requested refund")
            return await q.edit_message_text("✅ Refund request submitted. An admin will review it.",reply_markup=home())
        if d.startswith("replace:"):
            oid=d.split(":",1)[1]; await shop_db.request_replacement(uid,oid,"Customer requested replacement")
            return await q.edit_message_text("✅ Replacement request submitted. An admin will review it.",reply_markup=home())
        if d=="search": c.user_data["await_search"]=True; return await q.edit_message_text("🔎 Send the product name to search.")
        if d=="support": c.user_data["await_support"]=True; return await q.edit_message_text("🎫 Send your support message.")
        if d=="referral":
            me=await c.bot.get_me(); return await q.edit_message_text(f"🎁 <b>Refer & Earn</b>\nShare your link:\nhttps://t.me/{me.username}?start=ref_{uid}\n\nReward is credited after a referred user completes their first purchase.",parse_mode=ParseMode.HTML,reply_markup=home())
        if d=="help": return await q.edit_message_text("Browse products, add wallet balance through admin-reviewed deposits, and receive digital stock after purchase. No live payment gateway is enabled.",reply_markup=home())
        if d.startswith("adm:"):
            if not is_admin(uid): return await q.answer("Admins only.",show_alert=True)
            action=d.split(":")[1]
            if action=="addproduct": c.user_data["admin_action"]="addproduct"; return await q.edit_message_text("Send: PRICE_IN_RUPEES | PRODUCT NAME | DESCRIPTION")
            if action=="addstock": c.user_data["admin_action"]="addstock"; return await q.edit_message_text("Send: PRODUCT_ID | delivery code/text")
            if action=="deposits":
                rows=await shop_db.pending_deposits()
                return await q.edit_message_text("💳 Pending deposits\n"+("\n".join(f"#{r['id']} · user {r['user_id']} · ₹{r['amount_paise']/100:.2f} · UTR {r['utr']}" for r in rows) or "None") ,reply_markup=admin_keys())
            if action=="refunds":
                rows=await shop_db.pending_refunds()
                return await q.edit_message_text("↩️ Pending refunds\n"+("\n".join(f"#{r['id']} · order {str(r['order_id'])[:8]} · ₹{r['amount_paise']/100:.2f}" for r in rows) or "None") +"\nUse /approve_refund ID or /reject_refund ID.",reply_markup=admin_keys())
            if action=="sales":
                rows=await shop_db.sales_report(7)
                return await q.edit_message_text("📊 <b>7-day sales</b>\n"+("\n".join(f"{r['day']}: {r['orders_count']} orders · ₹{r['gross_paise']/100:.2f}" for r in rows) or "No sales yet."),parse_mode=ParseMode.HTML,reply_markup=admin_keys())
            if action=="broadcast": c.user_data["admin_action"]="broadcast"; return await q.edit_message_text("Send the broadcast message. It will be queued for delivery.",reply_markup=admin_keys())
    except ValueError as e: return await q.edit_message_text("⚠️ "+escape(str(e)),parse_mode=ParseMode.HTML,reply_markup=home())
    except Exception:
        log.exception("Callback failed: %s",d)
        return await q.edit_message_text("Something went wrong. Please try again or contact support.",reply_markup=home())
async def checker_contact_message(u,c):
    """Verify the sender's own Telegram contact and discard the full number."""
    masked,error=verify_own_contact(u.effective_message)
    if error:
        return await u.effective_message.reply_text("⚠️ "+escape(error),reply_markup=home())
    return await u.effective_message.reply_text(
        f"✅ <b>CONTACT OWNERSHIP VERIFIED</b>\\n\\n📱 Number: <code>{escape(masked)}</code>\\n\\n"
        "Your full phone number was not stored. No third-party account lookup was performed.",
        parse_mode=ParseMode.HTML,reply_markup=bottom())

async def text_message(u,c):
    msg=u.effective_message; user=u.effective_user; txt=(msg.text or "").strip()
    if txt in ("🛍️ Shop","Shop"): return await msg.reply_text("🏪 Main Menu",reply_markup=home())
    if txt in ("👛 Wallet","Wallet"):
        b,f=await shop_db.wallet_balance(user.id); return await msg.reply_text(f"👛 ₹{b/100:.2f} · {'Frozen' if f else 'Active'}")
    if txt in ("📦 My Orders","My Orders"):
        rows=await shop_db.list_orders(user.id); return await msg.reply_text("📦 Your orders:\n"+("\n".join(f"{str(r['id'])[:8]} · ₹{r['total_paise']/100:.2f} · {r['status']}" for r in rows) or "No orders yet."))
    if txt in ("🎁 Refer & Earn","Referral"):
        me=await c.bot.get_me(); return await msg.reply_text(f"Your referral link: https://t.me/{me.username}?start=ref_{user.id}")
    if txt in ("🎫 Support","Support"): c.user_data["await_support"]=True; return await msg.reply_text("Send your support message.")
    if txt in ("🛡️ Verify My Number","Verify My Number"):
        return await msg.reply_text("Share your own Telegram contact. Only your own contact can be verified.",reply_markup=request_own_contact_keyboard())
    if txt in ("👤 Profile","Profile"): 
        b,_=await shop_db.wallet_balance(user.id); return await msg.reply_text(f"👤 {user.full_name}\nTelegram ID: {user.id}\nWallet: ₹{b/100:.2f}")
    action=c.user_data.pop("admin_action",None)
    if action:
        if not is_admin(user.id): return
        try:
            if action=="addproduct":
                price,name,desc=[x.strip() for x in txt.split("|",2)]; pid=await shop_db.add_product(name,desc,round(float(price)*100)); return await msg.reply_text(f"✅ Product #{pid} created.")
            if action=="addstock":
                pid,payload=[x.strip() for x in txt.split("|",1)]; await shop_db.add_stock(int(pid),payload); return await msg.reply_text("✅ Stock item added (duplicate-safe).")
            if action=="broadcast":
                jid=await shop_db.enqueue_broadcast(user.id,txt); return await msg.reply_text(f"📣 Broadcast queued: #{jid}")
        except Exception as e: return await msg.reply_text(f"⚠️ {e}")
    if c.user_data.pop("await_search",False):
        rows=await shop_db.list_products(query=txt,limit=10); keys=[[B(f"{r['name']} · ₹{r['price_paise']/100:.2f}",callback_data=f"product:{r['id']}")] for r in rows]
        return await msg.reply_text("🔎 Search results:",reply_markup=IM(keys or [[B("Home",callback_data="home")]]))
    if c.user_data.pop("await_support",False):
        tid=await shop_db.create_support(user.id,txt)
        await msg.reply_text(f"✅ Support ticket #{tid} created.")
        for aid in ADMINS:
            try: await c.bot.send_message(aid,f"🎫 Ticket #{tid} from {user.id}\n{txt[:2500]}")
            except Exception: log.exception("Admin notification failed")
async def admin(u,c):
    if not is_admin(u.effective_user.id): return
    await u.effective_message.reply_text("🛠️ DIGITAL SHOP ADMIN",reply_markup=admin_keys())
async def deposit(u,c):
    try:
        if len(c.args)<2: raise ValueError()
        amount=round(float(c.args[0])*100); utr=c.args[1][:100]
        if amount<=0: raise ValueError()
        did=await shop_db.create_deposit(u.effective_user.id,amount,utr)
        await u.effective_message.reply_text(f"✅ Deposit request #{did} submitted for manual review.")
        for aid in ADMINS:
            try: await c.bot.send_message(aid,f"💳 Deposit #{did}\nUser: {u.effective_user.id}\nAmount: ₹{amount/100:.2f}\nUTR: {utr}\nApprove: /approve_deposit {did} or /reject_deposit {did}")
            except Exception: pass
    except Exception: await u.effective_message.reply_text("Usage: /deposit AMOUNT UTR")
async def approve_deposit(u,c):
    if not is_admin(u.effective_user.id): return
    try: await shop_db.review_deposit(int(c.args[0]),u.effective_user.id,True); await u.effective_message.reply_text("Deposit approved.")
    except Exception as e: await u.effective_message.reply_text(f"Failed: {e}")
async def reject_deposit(u,c):
    if not is_admin(u.effective_user.id): return
    try: await shop_db.review_deposit(int(c.args[0]),u.effective_user.id,False); await u.effective_message.reply_text("Deposit rejected.")
    except Exception as e: await u.effective_message.reply_text(f"Failed: {e}")
async def approve_refund(u,c,approve):
    if not is_admin(u.effective_user.id): return
    try: await shop_db.review_refund(int(c.args[0]),u.effective_user.id,approve); await u.effective_message.reply_text("Refund "+("approved and wallet credited." if approve else "rejected."))
    except Exception as e: await u.effective_message.reply_text(f"Failed: {e}")
async def refund_yes(u,c): await approve_refund(u,c,True)
async def refund_no(u,c): await approve_refund(u,c,False)
async def credit(u,c):
    if not is_admin(u.effective_user.id): return
    try:
        uid=int(c.args[0]); amount=round(float(c.args[1])*100); await shop_db.admin_credit(uid,amount,u.effective_user.id); await u.effective_message.reply_text("Wallet credited.")
    except Exception: await u.effective_message.reply_text("Usage: /credit USER_ID AMOUNT_RUPEES")
async def discount(u,c):
    if not is_admin(u.effective_user.id): return
    try: await shop_db.set_bulk_discount(int(c.args[0]),int(c.args[1]),float(c.args[2])); await u.effective_message.reply_text("Bulk discount saved.")
    except Exception: await u.effective_message.reply_text("Usage: /discount PRODUCT_ID MIN_QTY PERCENT")
async def sales(u,c):
    if not is_admin(u.effective_user.id): return
    rows=await shop_db.sales_report(int(c.args[0]) if c.args else 30)
    await u.effective_message.reply_text("\n".join(f"{r['day']} · {r['orders_count']} orders · ₹{r['gross_paise']/100:.2f} · refunds ₹{r['refunds_paise']/100:.2f}" for r in rows) or "No sales.")
async def health(_):
    from starlette.responses import JSONResponse
    try:
        async with shop_db.pool().acquire() as db: await db.fetchval("SELECT 1")
        return JSONResponse({"status":"ok","service":"digital-shop","database":"ok"})
    except Exception as e: return JSONResponse({"status":"degraded","error":str(e)[:120]},status_code=503)
async def broadcast_loop(app):
    while True:
        try: await shop_services.broadcast_worker(app.bot)
        except Exception: log.exception("Broadcast worker iteration failed")
        await asyncio.sleep(3)
async def main():
    if not os.getenv("BOT_TOKEN"): raise RuntimeError("BOT_TOKEN required")
    await shop_db.init_db()
    app=Application.builder().token(os.environ["BOT_TOKEN"]).build()
    app.add_handler(CommandHandler("start",start)); app.add_handler(CommandHandler("admin",admin))
    app.add_handler(CommandHandler("deposit",deposit)); app.add_handler(CommandHandler("approve_deposit",approve_deposit)); app.add_handler(CommandHandler("reject_deposit",reject_deposit))
    app.add_handler(CommandHandler("approve_refund",refund_yes)); app.add_handler(CommandHandler("reject_refund",refund_no))
    app.add_handler(CommandHandler("credit",credit)); app.add_handler(CommandHandler("discount",discount)); app.add_handler(CommandHandler("sales",sales))
    app.add_handler(CallbackQueryHandler(callback)); app.add_handler(MessageHandler(filters.CONTACT,checker_contact_message)); app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,text_message))
    await app.initialize(); await app.start()
    webhook=os.getenv("WEBHOOK_URL","").rstrip("/")
    if webhook:
        path=os.getenv("WEBHOOK_PATH","/telegram"); await app.bot.set_webhook(webhook+path,secret_token=os.getenv("WEBHOOK_SECRET") or None)
        from telegram import Update as TgUpdate
        async def receive(req):
            if os.getenv("WEBHOOK_SECRET") and req.headers.get("X-Telegram-Bot-Api-Secret-Token")!=os.getenv("WEBHOOK_SECRET"):
                from starlette.responses import PlainTextResponse
                return PlainTextResponse("Forbidden",status_code=403)
            await app.update_queue.put(TgUpdate.de_json(await req.json(),app.bot))
            from starlette.responses import PlainTextResponse
            return PlainTextResponse("OK")
        from starlette.routing import Route
        routes=[Route("/health",health),Route(path,receive,methods=["POST"])]
    else:
        await app.updater.start_polling(drop_pending_updates=False)
        from starlette.routing import Route
        routes=[Route("/health",health)]
    import uvicorn
    from starlette.applications import Starlette
    star=Starlette(routes=routes)
    worker=asyncio.create_task(broadcast_loop(app))
    try:
        server=uvicorn.Server(uvicorn.Config(star,host="0.0.0.0",port=int(os.getenv("PORT","10000")),log_level="info"))
        await server.serve()
    finally:
        worker.cancel()
        if app.updater.running: await app.updater.stop()
        await app.stop(); await app.shutdown()
        await shop_db.close()
if __name__=="__main__": asyncio.run(main())

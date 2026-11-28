"""Digital Shop Bot entry point (python-telegram-bot 22.x)."""
import os, logging, asyncio, uuid
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters
import shop_db

logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"))
log=logging.getLogger("digital-shop")
ADMIN_IDS={int(x) for x in os.getenv("ADMIN_IDS",os.getenv("ADMIN_ID","")).split(",") if x.strip().isdigit()}

def bottom():
    return ReplyKeyboardMarkup([[KeyboardButton("🛍️ Shop"),KeyboardButton("👛 Wallet")],
      [KeyboardButton("📦 My Orders"),KeyboardButton("🎁 Refer & Earn")],
      [KeyboardButton("🎫 Support"),KeyboardButton("👤 Profile")]],resize_keyboard=True)

def home():
    return InlineKeyboardMarkup([[InlineKeyboardButton("🛍️ Browse Products",callback_data="catalog:0")],
      [InlineKeyboardButton("🔎 Search",callback_data="search"),InlineKeyboardButton("👛 Wallet",callback_data="wallet")],
      [InlineKeyboardButton("📦 My Orders",callback_data="orders"),InlineKeyboardButton("🎫 Support",callback_data="support")],
      [InlineKeyboardButton("🎁 Referral",callback_data="referral"),InlineKeyboardButton("ℹ️ Help",callback_data="help")]])

async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    await shop_db.touch_user(update.effective_user)
    await update.effective_message.reply_text("✨ <b>DIGITAL SHOP</b>\n━━━━━━━━━━━━━━━━\nWelcome! Browse digital products, manage your wallet and track deliveries.\n\nChoose an option below.",parse_mode="HTML",reply_markup=bottom())
    await update.effective_message.reply_text("🏪 Main Menu",reply_markup=home())

async def show_catalog(q,offset=0):
    rows=await shop_db.list_products(limit=10,offset=offset)
    buttons=[]
    for p in rows:
        price=f"₹{p['price_paise']/100:.2f}"
        buttons.append([InlineKeyboardButton(f"🛍️ {p['name'][:35]} · {price}",callback_data=f"product:{p['id']}")])
    nav=[]
    if offset: nav.append(InlineKeyboardButton("⬅️ Prev",callback_data=f"catalog:{max(0,offset-10)}"))
    if len(rows)==10: nav.append(InlineKeyboardButton("Next ➡️",callback_data=f"catalog:{offset+10}"))
    if nav: buttons.append(nav)
    buttons.append([InlineKeyboardButton("🏠 Home",callback_data="home")])
    await q.edit_message_text("🛍️ <b>PRODUCT CATALOG</b>\nSelect a product:",parse_mode="HTML",reply_markup=InlineKeyboardMarkup(buttons))

async def callback(update:Update,context:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; await q.answer()
    data=q.data
    if data=="home": return await q.edit_message_text("🏪 Main Menu",reply_markup=home())
    if data.startswith("catalog:"): return await show_catalog(q,int(data.split(":")[1]))
    if data.startswith("product:"):
        p=await shop_db.get_product(int(data.split(":")[1]))
        if not p: return await q.edit_message_text("This product is no longer available.",reply_markup=home())
        text=f"✨ <b>{p['name']}</b>\n\n{p['description']}\n\n💰 Price: ₹{p['price_paise']/100:.2f}"
        buttons=[[InlineKeyboardButton("🛒 Buy Now",callback_data=f"buy:{p['id']}")],[InlineKeyboardButton("⬅️ Catalog",callback_data="catalog:0")]]
        if p["image_file_id"]:
            try: await q.message.reply_photo(p["image_file_id"],caption=text,parse_mode="HTML",reply_markup=InlineKeyboardMarkup(buttons)); await q.message.delete(); return
            except Exception: pass
        return await q.edit_message_text(text,parse_mode="HTML",reply_markup=InlineKeyboardMarkup(buttons))
    if data.startswith("buy:"):
        pid=int(data.split(":")[1])
        try:
            oid,total,payloads=await shop_db.create_order(q.from_user.id,pid,1,str(uuid.uuid4()))
            await q.edit_message_text(f"✅ <b>Payment successful</b>\nOrder: <code>{oid}</code>\nCharged: ₹{total/100:.2f}",parse_mode="HTML")
            for payload in payloads:
                await context.bot.send_message(q.from_user.id,f"🎁 <b>Your delivery</b>\n<code>{payload}</code>",parse_mode="HTML")
        except ValueError as e: await q.edit_message_text(f"⚠️ {e}",reply_markup=home())
        return
    if data=="wallet":
        balance,frozen=await shop_db.wallet_balance(q.from_user.id)
        return await q.edit_message_text(f"👛 <b>MY WALLET</b>\nBalance: ₹{balance/100:.2f}\nStatus: {'Frozen' if frozen else 'Active'}\n\nDeposits require admin review until a verified payment gateway is configured.",parse_mode="HTML",reply_markup=home())
    if data=="search":
        context.user_data["await_search"]=True
        return await q.edit_message_text("🔎 Send a product name to search.")
    if data=="orders":
        return await q.edit_message_text("📦 Order history will appear here as purchases are made.",reply_markup=home())
    if data=="support":
        context.user_data["await_support"]=True
        return await q.edit_message_text("🎫 Send your support message. An admin will review it.")
    if data=="referral":
        return await q.edit_message_text(f"🎁 Your referral link:\nhttps://t.me/{(await context.bot.get_me()).username}?start=ref_{q.from_user.id}",reply_markup=home())
    if data=="help":
        return await q.edit_message_text("Use Browse Products to shop. Wallet purchases debit only available balance. Digital deliveries are sent privately.",reply_markup=home())

async def text_message(update:Update,context:ContextTypes.DEFAULT_TYPE):
    user=update.effective_user; msg=update.effective_message; txt=(msg.text or "").strip()
    if txt in ("🛍️ Shop","Shop"): return await msg.reply_text("🏪 Main Menu",reply_markup=home())
    if txt in ("👛 Wallet","Wallet"):
        b,f=await shop_db.wallet_balance(user.id); return await msg.reply_text(f"👛 Wallet: ₹{b/100:.2f} · {'Frozen' if f else 'Active'}")
    if context.user_data.pop("await_search",False):
        rows=await shop_db.list_products(query=txt,limit=10)
        buttons=[[InlineKeyboardButton(f"{p['name']} · ₹{p['price_paise']/100:.2f}",callback_data=f"product:{p['id']}")] for p in rows]
        return await msg.reply_text("🔎 Search results:",reply_markup=InlineKeyboardMarkup(buttons or [[InlineKeyboardButton("🏠 Home",callback_data="home")]]))
    if context.user_data.pop("await_support",False):
        async with shop_db.pool().acquire() as c:
            row=await c.fetchrow("INSERT INTO support_tickets(user_id,subject,message) VALUES($1,$2,$3) RETURNING id",user.id,txt[:80],txt)
        await msg.reply_text(f"✅ Support ticket #{row['id']} created.")
        for admin in ADMIN_IDS:
            try: await context.bot.send_message(admin,f"🎫 Ticket #{row['id']} from {user.id}\n{txt[:3000]}")
            except Exception: pass

async def admin(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS: return
    await update.effective_message.reply_text("🛠️ ADMIN PANEL\nUse /addproduct <price_rupees> | <name> | <description> to add a product.")

async def addproduct(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS: return
    raw=update.effective_message.text.partition(" ")[2]
    try:
        price,name,desc=[x.strip() for x in raw.split("|",2)]
        paise=round(float(price)*100)
        async with shop_db.pool().acquire() as c:
            row=await c.fetchrow("INSERT INTO products(name,description,price_paise) VALUES($1,$2,$3) RETURNING id",name,desc,paise)
        await update.effective_message.reply_text(f"✅ Product #{row['id']} added.")
    except Exception: await update.effective_message.reply_text("Format: /addproduct 99|Product name|Description")

async def addstock(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS: return
    try:
        pid=int(context.args[0]); payload=update.effective_message.text.partition(" ")[2].partition(" ")[2].strip()
        if not payload: raise ValueError()
        async with shop_db.pool().acquire() as c:
            await c.execute("INSERT INTO stock_items(product_id,payload,payload_hash) VALUES($1,$2,$3) ON CONFLICT(payload_hash) DO NOTHING",pid,payload,shop_db.hash_payload(payload))
        await update.effective_message.reply_text("✅ Stock item imported (duplicate-safe).")
    except Exception: await update.effective_message.reply_text("Format: /addstock PRODUCT_ID <delivery-code-or-text>")

async def health(_request):
    from starlette.responses import JSONResponse
    try:
        async with shop_db.pool().acquire() as c: await c.fetchval("SELECT 1")
        return JSONResponse({"status":"ok","service":"digital-shop","database":"ok"})
    except Exception as e: return JSONResponse({"status":"degraded","error":str(e)[:120]},status_code=503)

async def main():
    if not os.getenv("BOT_TOKEN"): raise RuntimeError("BOT_TOKEN is required")
    await shop_db.init_db()
    from starlette.applications import Starlette
    from starlette.routing import Route
    from telegram.ext import Application
    app=Application.builder().token(os.environ["BOT_TOKEN"]).build()
    app.add_handler(CommandHandler("start",start)); app.add_handler(CommandHandler("admin",admin))
    app.add_handler(CommandHandler("addproduct",addproduct)); app.add_handler(CommandHandler("addstock",addstock))
    app.add_handler(CallbackQueryHandler(callback)); app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,text_message))
    await app.initialize(); await app.start()
    webhook=os.getenv("WEBHOOK_URL","").rstrip("/")
    if webhook:
        path=os.getenv("WEBHOOK_PATH","/telegram")
        await app.bot.set_webhook(webhook+path,secret_token=os.getenv("WEBHOOK_SECRET") or None)
        from telegram import Update as TgUpdate
        async def telegram_webhook(request):
            if os.getenv("WEBHOOK_SECRET") and request.headers.get("X-Telegram-Bot-Api-Secret-Token")!=os.getenv("WEBHOOK_SECRET"):
                from starlette.responses import PlainTextResponse
                return PlainTextResponse("Forbidden",status_code=403)
            data=await request.json()
            await app.update_queue.put(TgUpdate.de_json(data,app.bot))
            from starlette.responses import PlainTextResponse
            return PlainTextResponse("OK")
        star=Starlette(routes=[Route("/health",health),Route(path,telegram_webhook,methods=["POST"])])
        import uvicorn
        server=uvicorn.Server(uvicorn.Config(star,host="0.0.0.0",port=int(os.getenv("PORT","10000")),log_level="info"))
        await server.serve()
    else:
        await app.updater.start_polling()
        await asyncio.Event().wait()

if __name__=="__main__": asyncio.run(main())

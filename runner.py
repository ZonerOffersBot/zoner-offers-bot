import asyncio
import logging
from datetime import datetime, timezone
from threading import Thread

import bot
import source_copy
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ChatMemberHandler,
    ConversationHandler,
    MessageHandler,
    filters,
)

log = logging.getLogger("zoner")

# Strict temporary publishing pause: 72 hours from 2026-10-26 01:57:05 IST.
# UTC deadline: 2026-10-28 20:27:05 UTC. Persists across restarts/deploys.
PUBLISH_PAUSE_UNTIL_UTC = datetime(2026, 10, 28, 20, 27, 5, tzinfo=timezone.utc)


async def polling_error_handler(update, context):
    # Log polling/runtime exceptions only. Never inject unsolicited Telegram
    # messages into the user's normal UI flow.
    exc = context.error
    log.error("Telegram runtime error: %r", exc, exc_info=exc)


async def _source_copy_after_pause(app):
    remaining = (PUBLISH_PAUSE_UNTIL_UTC - datetime.now(timezone.utc)).total_seconds()
    if remaining > 0:
        log.warning(
            "⏸️ STRICT AUTO-PUBLISH PAUSE active until %s UTC; resuming in %.0f seconds.",
            PUBLISH_PAUSE_UNTIL_UTC.isoformat(),
            remaining,
        )
        await asyncio.sleep(remaining)
    log.warning("▶️ 72-hour pause ended; resuming legacy-format source-copy publishing.")
    await source_copy.source_copy_loop(app)


async def managed_post_init(app):
    # Keep polling as the single Telegram update transport and prevent stale
    # webhook configuration from blocking updates.
    try:
        await app.bot.delete_webhook(drop_pending_updates=False)
        me = await app.bot.get_me()
        log.info("✅ Telegram connection OK: @%s", me.username or me.id)
    except Exception:
        log.exception("❌ Telegram startup check failed")
        raise

    # AI publishing remains disabled. Legacy source-copy publishing is paused
    # for 72 hours, then resumes automatically at the fixed deadline.
    source_task = asyncio.create_task(_source_copy_after_pause(app), name="zoner-source-copy")
    app.bot_data["source_copy_task"] = source_task
    try:
        await bot.force_join_diagnostics(app.bot)
    except Exception:
        log.exception("⚠️ Force-join diagnostics failed; publishers remain paused/managed.")
    log.info("⏸️ Zoner auto-publishing pause scheduled; bot replies/admin functions remain available.")


async def managed_post_stop(app):
    source_task = app.bot_data.pop("source_copy_task", None)
    if source_task and not source_task.done():
        source_task.cancel()
        try:
            await source_task
        except asyncio.CancelledError:
            pass
    log.info("✅ Publishing tasks stopped cleanly.")


def build_app():
    app = (
        Application.builder()
        .token(bot.TOKEN)
        .connection_pool_size(32)
        .pool_timeout(3)
        .get_updates_connection_pool_size(8)
        .get_updates_pool_timeout(2)
        .get_updates_connect_timeout(5)
        .get_updates_read_timeout(15)
        .get_updates_write_timeout(5)
        .post_init(managed_post_init)
        .post_stop(managed_post_stop)
        .build()
    )

    app.add_handler(ChatMemberHandler(bot.track_auto_publish_chat, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(MessageHandler(filters.ChatType.GROUPS, bot.track_group_message), group=1)
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, bot.handle_force_join_admin_text),
        group=1,
    )

    conversation = ConversationHandler(
        entry_points=[
            CommandHandler("addoffer", bot.admin_start),
            CallbackQueryHandler(bot.admin_add_button, pattern=r"^admin_add$"),
        ],
        states={
            bot.C_TITLE: [MessageHandler(filters.TEXT & ~filters.COMMAND, bot.got_title)],
            bot.C_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, bot.got_price)],
            bot.C_OLD: [MessageHandler(filters.TEXT & ~filters.COMMAND, bot.got_old)],
            bot.C_CATEGORY: [MessageHandler(filters.TEXT & ~filters.COMMAND, bot.got_category)],
            bot.C_URL: [MessageHandler(filters.TEXT & ~filters.COMMAND, bot.got_url)],
            bot.C_COUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, bot.got_count)],
        },
        fallbacks=[CommandHandler("cancel", bot.cancel)],
    )

    app.add_error_handler(polling_error_handler)
    app.add_handler(CommandHandler("start", bot.start))
    app.add_handler(CommandHandler("help", bot.help_command))
    app.add_handler(CommandHandler("admin", bot.admin_help))
    app.add_handler(CommandHandler("setinterval", bot.set_interval_command))
    app.add_handler(CommandHandler("addmenu", bot.add_menu_item))
    app.add_handler(CommandHandler("testchannels", bot.test_channels))
    app.add_handler(conversation)
    app.add_handler(CallbackQueryHandler(bot.button_handler))
    # Lower-priority group keeps admin conversations and force-join text handlers intact.
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, bot.bottom_menu_handler), group=2)
    return app


def run():
    if not bot.TOKEN:
        raise RuntimeError("BOT_TOKEN environment variable is missing.")

    # Bind Render's public port immediately, before DB initialization or Telegram
    # network calls, so Render's web-service port scan can succeed during startup.
    health_thread = Thread(target=bot.run_health_server, name="zoner-health", daemon=True)
    health_thread.start()
    log.info("🌐 Health server starting on Render PORT=%s", __import__("os").getenv("PORT", "10000"))

    bot.init_db()
    app = build_app()
    log.info("🔥 Zoner Offers runner is starting.")
    app.run_polling(
        poll_interval=0.5,
        timeout=20,
        bootstrap_retries=-1,
        drop_pending_updates=False,
    )


if __name__ == "__main__":
    run()

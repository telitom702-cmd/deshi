import asyncio
import logging
import os

from aiohttp import web
from pyrogram import Client, idle

from info import API_ID, API_HASH, BOT_TOKEN, DATABASE_URI, SESSION

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
LOGGER = logging.getLogger(__name__)


async def create_web_app():
    web_app = web.Application()

    async def health_check(request):
        return web.Response(
            text="DreamZBotz is running!",
            content_type="text/plain",
        )

    web_app.router.add_get("/", health_check)
    web_app.router.add_get("/health", health_check)
    return web_app


async def start_web_server():
    port = int(os.environ.get("PORT", "8080"))
    web_app = await create_web_app()
    runner = web.AppRunner(web_app)
    await runner.setup()

    try:
        site = web.TCPSite(runner, host="0.0.0.0", port=port)
        await site.start()
    except Exception:
        await runner.cleanup()
        raise

    LOGGER.info("Web server started on port %s", port)
    return runner


async def start_bot():
    missing = []
    if API_ID <= 0:
        missing.append("API_ID")
    if not API_HASH:
        missing.append("API_HASH")
    if not BOT_TOKEN:
        missing.append("BOT_TOKEN")
    if not DATABASE_URI:
        missing.append("DATABASE_URI")

    if missing:
        raise RuntimeError(
            "Missing required environment variables: " + ", ".join(missing)
        )

    app = Client(
        SESSION,
        api_id=API_ID,
        api_hash=API_HASH,
        bot_token=BOT_TOKEN,
        plugins={"root": "plugins"},
        workdir=".",
    )

    runner = None
    started = False

    try:
        await app.start()
        started = True
        me = await app.get_me()
        LOGGER.info("Bot started: %s (@%s)", me.first_name, me.username)

        runner = await start_web_server()
        LOGGER.info("DreamZBotz is running and listening for messages")
        await idle()
    finally:
        if runner is not None:
            await runner.cleanup()
        if started:
            await app.stop()


if __name__ == "__main__":
    asyncio.run(start_bot())

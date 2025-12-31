import logging
from aiohttp import web
from config import PORT

logger = logging.getLogger(__name__)

async def health(request):
    return web.Response(text="ok")

async def start_http_server():
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)

    runner = web.AppRunner(app)
    await runner.setup()

    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()

    logger.info(f"HTTP server started on port {PORT}")

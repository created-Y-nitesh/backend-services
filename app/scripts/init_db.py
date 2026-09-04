# ==========================================================================
# INIT DB — one-off index bootstrap.
#
# On Vercel the app runs as a serverless function: the FastAPI lifespan is
# not a reliable place to create indexes (it would re-run on every cold
# start and can exceed the function timeout), so AUTO_CREATE_INDEXES
# defaults to false there. Run this once, locally, against the production
# MONGODB_URI after the first deploy:
#
#     python -m app.scripts.init_db
# ==========================================================================
from __future__ import annotations
import asyncio
import logging

from app.core.config import settings
from app.core.database import _create_indexes, get_client, disconnect_db

logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(message)s")
log = logging.getLogger("init_db")


async def main() -> None:
    log.info("Connecting to %s …", settings.MONGODB_DATABASE)
    await get_client().admin.command("ping")
    log.info("Connected. Creating indexes …")
    await _create_indexes()
    log.info("Done.")
    await disconnect_db()


if __name__ == "__main__":
    asyncio.run(main())

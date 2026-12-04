import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from .api import router
from .bot import run_bot
from .config import get_settings
from .db import init_db

logging.basicConfig(level=logging.INFO)
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    bot_task = asyncio.create_task(run_bot(settings))
    yield
    bot_task.cancel()
    await asyncio.gather(bot_task, return_exceptions=True)


app = FastAPI(title="LIT ENERGY Shop API", version="0.1.0", lifespan=lifespan)
app.include_router(router, prefix="/api")
app.mount("/media", StaticFiles(directory="media", check_dir=False), name="media")
app.mount("/admin", StaticFiles(directory="admin", html=True), name="admin")
app.mount("/", StaticFiles(directory="webapp", html=True), name="webapp")

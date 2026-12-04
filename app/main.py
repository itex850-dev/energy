import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from .api import router
from .bot import run_bot
from .config import get_settings
from .db import SessionLocal, init_db
from .models import Order, Shipment
from .services.novaposhta import NovaPoshta

logging.basicConfig(level=logging.INFO)
settings = get_settings()


async def shipment_poller() -> None:
    if not settings.nova_poshta_api_key:
        return
    while True:
        try:
            async with SessionLocal() as session:
                shipments = (await session.scalars(select(Shipment).where(Shipment.tracking_number.is_not(None), Shipment.status.not_in(["Отримано", "Видано", "Вручено"])).limit(100))).all()
                for shipment in shipments:
                    order = await session.get(Order, shipment.order_id)
                    if not order or not shipment.tracking_number:
                        continue
                    status = await NovaPoshta(settings).track(shipment.tracking_number, order.phone)
                    new_status = str(status.get("Status") or shipment.status)
                    if new_status != shipment.status:
                        shipment.status = new_status
                        shipment.status_code = str(status.get("StatusCode") or "")
                        shipment.raw_payload = status
                        order.shipment_status = new_status
                await session.commit()
        except Exception:
            logging.exception("Shipment polling failed")
        await asyncio.sleep(settings.shipment_poll_seconds)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    bot_task = asyncio.create_task(run_bot(settings))
    shipment_task = asyncio.create_task(shipment_poller())
    yield
    for task in (bot_task, shipment_task):
        task.cancel()
    await asyncio.gather(bot_task, shipment_task, return_exceptions=True)


app = FastAPI(title="LIT ENERGY Shop API", version="0.1.0", lifespan=lifespan)
app.include_router(router, prefix="/api")
app.mount("/media", StaticFiles(directory="media", check_dir=False), name="media")
app.mount("/admin", StaticFiles(directory="admin", html=True), name="admin")
app.mount("/", StaticFiles(directory="webapp", html=True), name="webapp")

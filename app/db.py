from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .config import get_settings
from .models import Base, Category, Product, Setting, Variant

settings = get_settings()
if settings.database_url.startswith("sqlite+"):
    Path("data").mkdir(parents=True, exist_ok=True)
engine = create_async_engine(settings.database_url, future=True, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

DEFAULT_SETTINGS = {
    "prepay_100_to_600_minor": "15000",
    "prepay_600_to_1200_minor": "30000",
    "prepay_1200_plus_minor": "50000",
}

SEED = [
    ("energy", "Энергетики", "Енергетики", "Lit energy", 29000, True, [
        ("Турбо (без сахара)", "Турбо (без цукру)"), ("Классический", "Класичний"),
        ("Черника", "Чорниця"), ("Манго-кокос", "Манго-кокос"),
        ("Клубничная жвачка", "Полунична жуйка"), ("Цитрусовый удар", "Цитрусовий удар"),
        ("Малина (коллаб с Big Baby Tape)", "Малина (колаб з Big Baby Tape)"),
    ]),
    ("noodles", "Лапша", "Локшина", "Доширак", 18000, False, [("Говядина", "Яловичина"), ("Курица", "Курка")]),
    ("chips", "Чипсы", "Чипси", "Чипсы Lit energy", 31000, False, [("Сахалинский краб", "Сахалінський краб"), ("Паприка", "Паприка"), ("Сметана и зелень", "Сметана та зелень")]),
    ("energy-gorilla", "Энергетики", "Енергетики", "GORILLA ENERGY", 22900, True, [("Манго-кокос", "Манго-кокос"), ("Классический", "Класичний")]),
]


async def init_db() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with SessionLocal() as session:
        for key, value in DEFAULT_SETTINGS.items():
            if not await session.get(Setting, key):
                session.add(Setting(key=key, value=value))
        for slug, name_ru, name_ua, product_name, price, is_hit, variants in SEED:
            category = await session.scalar(select(Category).where(Category.slug == slug))
            if category:
                continue
            category = Category(slug=slug, name_ru=name_ru, name_ua=name_ua)
            session.add(category)
            await session.flush()
            product = Product(category_id=category.id, name_ru=product_name, name_ua=product_name, base_price_minor=price, is_hit=is_hit, description=f"{product_name} для заказа в Telegram-магазине")
            session.add(product)
            await session.flush()
            for name_ru_variant, name_ua_variant in variants:
                session.add(Variant(product_id=product.id, name_ru=name_ru_variant, name_ua=name_ua_variant, stock=0))
        await session.commit()

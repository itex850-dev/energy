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

# Реальные фото упаковки из официальных страниц брендов и публичных карточек
# товаров. Вариант может переопределить фото товара своим изображением.
PHOTO_BY_PRODUCT = {
    "Lit energy": "https://cdn.api.lenta.com/resample/webp/250x250/photo/720194/catalog-image/44e3dfcd-692c-4ab0-a1d8-55fd48c9264b.png",
    "Доширак": "https://static.insales-cdn.com/r/DzJLoexumUk/rs%3Afit%3A220%3A220%3A1/plain/images/products/1/5501/783553917/%D0%9B%D0%B0%D0%BF%D1%88%D0%B0_%D0%B1%D1%8B%D1%81%D1%82%D1%80%D0%BE%D0%B3%D0%BE_%D0%BF%D1%80%D0%B8%D0%B3%D0%BE%D1%82%D0%BE%D0%B2%D0%BB%D0%B5%D0%BD%D0%B8%D1%8F_%D0%94%D0%BE%D1%88%D0%B8%D1%80%D0%B0%D0%BA_%D1%81%D0%BE_%D0%B2%D0%BA%D1%83%D1%81%D0%BE%D0%BC_%D0%B3%D0%BE%D0%B2%D1%8F%D0%B4%D0%B8%D0%BD%D1%8B_90_%D0%B3.jpg%40jpg",
    "Чипсы Lit energy": "https://ir-20.ozone.ru/s3/multimedia-1-5/wc1000/7384852625.jpg",
    "GORILLA ENERGY": "https://hophey.ua/upload/iblock/d75/cpaqf9pz0p64bpylldnlduqetuzr2vr8/nergetycheskyy-napytok-gorilla-0-5l.jpg",
}

PHOTO_BY_VARIANT = {
    ("Lit energy", "Турбо (без сахара)"): "https://cdn.api.lenta.com/resample/webp/250x250/photo/734670/12e0d74a-7596-4a05-ad01-26ae5090554e.png",
    ("Lit energy", "Классический"): "https://cdn.api.lenta.com/resample/webp/250x250/photo/720194/catalog-image/44e3dfcd-692c-4ab0-a1d8-55fd48c9264b.png",
    ("Lit energy", "Черника"): "https://cdn.api.lenta.com/resample/webp/250x250/photo/716128/catalog-image/0aef081d-c7b7-4f2b-b742-337b72bcb520.png",
    ("Lit energy", "Цитрусовый удар"): "https://cdn.api.lenta.com/resample/webp/250x250/photo/900239/catalog-image/7890684c-0d54-4f8b-8324-35b126e5cd2d.png",
    ("Доширак", "Говядина"): PHOTO_BY_PRODUCT["Доширак"],
    ("Доширак", "Курица"): "https://doshirak.com/upload/iblock/d48/1msgp4269394fel5dkpwlzw8p36vysgw.webp",
    ("Чипсы Lit energy", "Сахалинский краб"): "https://simg.marwin.kz/media/catalog/product/c/h/chipsy_kartofelnye_lit_energy__1.png",
    ("Чипсы Lit energy", "Паприка"): "https://ir-20.ozone.ru/s3/multimedia-1-5/wc1000/7384852625.jpg",
    ("Чипсы Lit energy", "Сметана и зелень"): "https://ir-20.ozone.ru/s3/multimedia-1-r/wc1000/7384852323.jpg",
    ("GORILLA ENERGY", "Манго-кокос"): "https://gorillaenergy.com/cdn/shop/files/Gorila_M_C_can_mockup_500ml.png?v=1763186755&width=1137",
    ("GORILLA ENERGY", "Классический"): "https://gorillaenergy.com/cdn/shop/files/Gorila_ORIGINAL_can_mockup_500ml_khabib_e372f847-e020-4705-b1c5-f9300fad9e05.png?v=1763397878&width=1137",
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
            product_photo = PHOTO_BY_PRODUCT.get(product_name)
            product.package_photo_url = product_photo
            for name_ru_variant, name_ua_variant in variants:
                session.add(Variant(
                    product_id=product.id,
                    name_ru=name_ru_variant,
                    name_ua=name_ua_variant,
                    stock=10,
                    package_photo_url=PHOTO_BY_VARIANT.get((product_name, name_ru_variant), product_photo),
                ))

        # Один раз обновляем уже существующую стартовую БД: раньше у seeded-
        # вариантов был остаток 0, поэтому все кнопки каталога выглядели
        # отключёнными. После этого владелец сможет менять остатки в админке.
        if not await session.get(Setting, "seed_stock_initialized"):
            variants = (await session.scalars(select(Variant))).all()
            for variant in variants:
                if variant.stock == 0:
                    variant.stock = 10
            session.add(Setting(key="seed_stock_initialized", value="1"))

        # Миграция для уже созданной БД: раньше оба вкуса Gorilla ссылались
        # на одну общую фотографию товара.
        if not await session.get(Setting, "gorilla_variant_photos_v1"):
            gorilla = await session.scalar(select(Product).where(Product.name_ru == "GORILLA ENERGY"))
            if gorilla:
                gorilla_variants = (await session.scalars(select(Variant).where(Variant.product_id == gorilla.id))).all()
                for variant in gorilla_variants:
                    photo = PHOTO_BY_VARIANT.get((gorilla.name_ru, variant.name_ru))
                    if photo:
                        variant.package_photo_url = photo
            session.add(Setting(key="gorilla_variant_photos_v1", value="1"))

        # Миграция для уже созданной БД: у вкуса чипсов «Сахалинский краб»
        # раньше не было отдельного фото, поэтому показывалась паприка.
        if not await session.get(Setting, "chips_variant_photos_v1"):
            chips = await session.scalar(select(Product).where(Product.name_ru == "Чипсы Lit energy"))
            if chips:
                chips_variants = (await session.scalars(select(Variant).where(Variant.product_id == chips.id))).all()
                for variant in chips_variants:
                    photo = PHOTO_BY_VARIANT.get((chips.name_ru, variant.name_ru))
                    if photo:
                        variant.package_photo_url = photo
            session.add(Setting(key="chips_variant_photos_v1", value="1"))

        # Добавляем реальные фото в старые записи, не перезаписывая фотографии,
        # которые владелец уже указал через админку.
        products = (await session.scalars(select(Product))).all()
        for product in products:
            product_photo = PHOTO_BY_PRODUCT.get(product.name_ru)
            if not product.package_photo_url and product_photo:
                product.package_photo_url = product_photo
            product_variants = (await session.scalars(select(Variant).where(Variant.product_id == product.id))).all()
            for variant in product_variants:
                if not variant.package_photo_url:
                    variant.package_photo_url = PHOTO_BY_VARIANT.get((product.name_ru, variant.name_ru), product.package_photo_url)
        await session.commit()

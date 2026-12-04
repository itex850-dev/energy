import json
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import get_settings
from .db import SessionLocal
from .bot import notify
from .models import Category, Order, OrderItem, Payment, Product, Shipment, Setting, Variant
from .schemas import CategoryCreate, OrderCreate, ProductCreate, SettingsUpdate, VariantCreate
from .services.liqpay import LiqPay
from .services.novaposhta import NovaPoshta
from .services.pricing import prepayment_minor
from .services.telegram_auth import validate_init_data

router = APIRouter()
settings = get_settings()


async def db_session():
    async with SessionLocal() as session:
        yield session


async def telegram_user(request: Request) -> int:
    raw = request.headers.get("Authorization", "")
    if raw.startswith("tma "):
        try:
            user = validate_init_data(raw[4:], settings.bot_token, settings.telegram_init_data_max_age)
            return int(user["id"])
        except (ValueError, KeyError) as error:
            raise HTTPException(401, str(error)) from error
    debug_id = request.headers.get("X-Debug-Telegram-Id")
    if debug_id and settings.admin_token == request.headers.get("X-Admin-Token"):
        return int(debug_id)
    raise HTTPException(401, "Откройте магазин из Telegram")


async def admin_guard(x_admin_token: str | None = Header(default=None)) -> None:
    if not x_admin_token or x_admin_token != settings.admin_token:
        raise HTTPException(403, "Неверный ADMIN_TOKEN")


def price_for(product: Product, variant: Variant) -> int:
    return variant.price_minor or product.base_price_minor


@router.get("/catalog")
async def catalog(session: AsyncSession = Depends(db_session)):
    categories = {row.id: row for row in (await session.scalars(select(Category).where(Category.is_active.is_(True)))).all()}
    products = (await session.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.is_hit.desc(), Product.name_ru))).all()
    variants = (await session.scalars(select(Variant).where(Variant.is_active.is_(True)))).all()
    by_product: dict[str, list[Variant]] = {}
    for variant in variants:
        by_product.setdefault(variant.product_id, []).append(variant)
    return {"data": [{"id": product.id, "name": product.name_ru, "category": categories[product.category_id].name_ru, "is_hit": product.is_hit, "base_price_uah": product.base_price_minor // 100, "package_photo_url": product.package_photo_url, "atmospheric_photo_url": product.atmospheric_photo_url, "variants": [{"id": variant.id, "name": variant.name_ru, "price_uah": price_for(product, variant) // 100, "stock": variant.stock, "package_photo_url": variant.package_photo_url, "atmospheric_photo_url": variant.atmospheric_photo_url} for variant in by_product.get(product.id, [])]} for product in products]}


@router.post("/orders/calculate")
async def calculate(payload: OrderCreate, session: AsyncSession = Depends(db_session)):
    total = 0
    lines = []
    for item in payload.items:
        variant = await session.get(Variant, item.variant_id)
        product = await session.get(Product, variant.product_id) if variant else None
        if not variant or not product or not product.is_active or not variant.is_active:
            raise HTTPException(400, "Товар не найден")
        if variant.stock < item.quantity:
            raise HTTPException(409, f"Недостаточно товара: {variant.name_ru}")
        unit = price_for(product, variant)
        total += unit * item.quantity
        lines.append({"variant_id": variant.id, "name": f"{product.name_ru} · {variant.name_ru}", "quantity": item.quantity, "unit_price_uah": unit // 100})
    prepaid = await prepayment_minor(session, total)
    return {"data": {"items": lines, "total_uah": total // 100, "prepaid_uah": (total if payload.payment_mode == "full" else prepaid) // 100, "payment_mode": payload.payment_mode}}


@router.post("/orders", status_code=201)
async def create_order(payload: OrderCreate, request: Request, session: AsyncSession = Depends(db_session)):
    user_id = await telegram_user(request)
    total = 0
    selected = []
    for item in payload.items:
        variant = await session.get(Variant, item.variant_id)
        product = await session.get(Product, variant.product_id) if variant else None
        if not variant or not product or not product.is_active or not variant.is_active:
            raise HTTPException(400, "Вариант товара не найден")
        if variant.stock < item.quantity:
            raise HTTPException(409, f"Недостаточно товара: {variant.name_ru}")
        unit = price_for(product, variant)
        selected.append((item, product, variant, unit))
        total += unit * item.quantity
    prepaid = total if payload.payment_mode == "full" else await prepayment_minor(session, total)
    number = f"LE-{uuid4().hex[:8].upper()}"
    order = Order(number=number, telegram_user_id=user_id, first_name=payload.customer.first_name, last_name=payload.customer.last_name, phone=payload.customer.phone, city=payload.customer.city, city_ref=payload.customer.city_ref, warehouse=payload.customer.warehouse, warehouse_ref=payload.customer.warehouse_ref, total_minor=total, prepaid_minor=prepaid, payment_mode=payload.payment_mode)
    session.add(order)
    await session.flush()
    for item, product, variant, unit in selected:
        variant.stock -= item.quantity
        session.add(OrderItem(order_id=order.id, variant_id=variant.id, product_name=product.name_ru, variant_name=variant.name_ru, unit_price_minor=unit, quantity=item.quantity))
    await session.commit()
    return {"data": {"id": order.id, "number": order.number, "total_uah": total // 100, "prepaid_uah": prepaid // 100, "status": order.status}}


@router.get("/orders")
async def my_orders(request: Request, session: AsyncSession = Depends(db_session)):
    user_id = await telegram_user(request)
    rows = (await session.scalars(select(Order).where(Order.telegram_user_id == user_id).order_by(Order.created_at.desc()))).all()
    return {"data": [{"number": row.number, "total_uah": row.total_minor // 100, "prepaid_uah": row.prepaid_minor // 100, "payment_status": row.payment_status, "status": row.status, "ttn": row.ttn, "shipment_status": row.shipment_status} for row in rows]}


@router.post("/orders/{order_id}/payment")
async def payment(order_id: str, request: Request, session: AsyncSession = Depends(db_session)):
    user_id = await telegram_user(request)
    order = await session.get(Order, order_id)
    if not order or order.telegram_user_id != user_id:
        raise HTTPException(404, "Заказ не найден")
    liqpay = LiqPay(settings.liqpay_public_key, settings.liqpay_private_key, settings.liqpay_currency)
    payload = liqpay.checkout(order.number, order.prepaid_minor, f"LIT ENERGY {order.number}", f"{settings.webapp_url}?payment=done", f"{settings.public_url}/api/webhooks/liqpay")
    session.add(Payment(order_id=order.id, provider="liqpay", provider_order_id=order.number, amount_minor=order.prepaid_minor))
    await session.commit()
    return {"data": payload}


@router.post("/webhooks/liqpay")
async def liqpay_webhook(data: str = Form(default=None), signature: str = Form(default=None), session: AsyncSession = Depends(db_session)):
    if not data or not signature:
        raise HTTPException(400, "Нужны data и signature")
    payload = LiqPay(settings.liqpay_public_key, settings.liqpay_private_key, settings.liqpay_currency).verify_callback(data, signature)
    order = await session.scalar(select(Order).where(Order.number == str(payload.get("order_id"))))
    if not order:
        return JSONResponse({"ok": True})
    status = str(payload.get("status", ""))
    payment_row = await session.scalar(select(Payment).where(Payment.order_id == order.id).order_by(Payment.created_at.desc()))
    if payment_row:
        payment_row.status = status
        payment_row.raw_payload = payload
    if status in {"success", "sandbox"}:
        order.payment_status = "paid"
        order.status = "paid"
    elif status in {"failure", "error", "reversed"}:
        order.payment_status = "failed"
        order.status = "payment_failed"
        if not order.stock_released:
            items = (await session.scalars(select(OrderItem).where(OrderItem.order_id == order.id))).all()
            for item in items:
                variant = await session.get(Variant, item.variant_id)
                if variant:
                    variant.stock += item.quantity
            order.stock_released = True
    await session.commit()
    if status in {"success", "sandbox"} and settings.nova_poshta_api_key and order.city_ref and order.warehouse_ref and not order.ttn:
        try:
            order.ttn = await NovaPoshta(settings).create_shipment(order)
            order.shipment_status = "Создана накладная"
            order.status = "shipping"
            session.add(Shipment(order_id=order.id, tracking_number=order.ttn, status=order.shipment_status))
            await session.commit()
            await notify(order.telegram_user_id, f"Оплата заказа {order.number} подтверждена. ТТН: {order.ttn}")
        except Exception:
            await notify(order.telegram_user_id, f"Оплата заказа {order.number} подтверждена. ТТН будет создана после проверки данных доставки.")
    return JSONResponse({"ok": True})


@router.get("/admin/catalog", dependencies=[Depends(admin_guard)])
async def admin_catalog(session: AsyncSession = Depends(db_session)):
    return await catalog(session)


@router.post("/admin/products", dependencies=[Depends(admin_guard)])
async def admin_product(payload: ProductCreate, session: AsyncSession = Depends(db_session)):
    product = Product(category_id=payload.category_id, name_ru=payload.name_ru, name_ua=payload.name_ua, description=payload.description, base_price_minor=payload.base_price_uah * 100, variant_label_ru=payload.variant_label_ru, is_hit=payload.is_hit, package_photo_url=payload.package_photo_url, atmospheric_photo_url=payload.atmospheric_photo_url)
    session.add(product)
    await session.commit()
    return {"data": {"id": product.id}}


@router.post("/admin/categories", dependencies=[Depends(admin_guard)])
async def admin_category(payload: CategoryCreate, session: AsyncSession = Depends(db_session)):
    category = Category(slug=payload.slug, name_ru=payload.name_ru, name_ua=payload.name_ua)
    session.add(category)
    await session.commit()
    return {"data": {"id": category.id}}


@router.post("/admin/variants", dependencies=[Depends(admin_guard)])
async def admin_variant(payload: VariantCreate, session: AsyncSession = Depends(db_session)):
    variant = Variant(product_id=payload.product_id, name_ru=payload.name_ru, name_ua=payload.name_ua, price_minor=payload.price_uah * 100 if payload.price_uah else None, stock=payload.stock, package_photo_url=payload.package_photo_url, atmospheric_photo_url=payload.atmospheric_photo_url)
    session.add(variant)
    await session.commit()
    return {"data": {"id": variant.id}}


@router.patch("/admin/products/{product_id}", dependencies=[Depends(admin_guard)])
async def admin_update_product(product_id: str, payload: ProductCreate, session: AsyncSession = Depends(db_session)):
    product = await session.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Товар не найден")
    for key, value in payload.model_dump().items():
        setattr(product, key if key != "base_price_uah" else "base_price_minor", value * 100 if key == "base_price_uah" else value)
    await session.commit()
    return {"ok": True}


@router.delete("/admin/products/{product_id}", dependencies=[Depends(admin_guard)])
async def admin_delete_product(product_id: str, session: AsyncSession = Depends(db_session)):
    product = await session.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Товар не найден")
    product.is_active = False
    await session.commit()
    return {"ok": True}


@router.patch("/admin/variants/{variant_id}", dependencies=[Depends(admin_guard)])
async def admin_update_variant(variant_id: str, payload: VariantCreate, session: AsyncSession = Depends(db_session)):
    variant = await session.get(Variant, variant_id)
    if not variant:
        raise HTTPException(404, "Вкус не найден")
    variant.name_ru = payload.name_ru
    variant.name_ua = payload.name_ua
    variant.price_minor = payload.price_uah * 100 if payload.price_uah else None
    variant.stock = payload.stock
    variant.package_photo_url = payload.package_photo_url
    variant.atmospheric_photo_url = payload.atmospheric_photo_url
    await session.commit()
    return {"ok": True}


@router.get("/admin/orders", dependencies=[Depends(admin_guard)])
async def admin_orders(session: AsyncSession = Depends(db_session)):
    rows = (await session.scalars(select(Order).order_by(Order.created_at.desc()))).all()
    return {"data": [{"id": row.id, "number": row.number, "customer": f"{row.first_name} {row.last_name}", "total_uah": row.total_minor // 100, "prepaid_uah": row.prepaid_minor // 100, "payment_status": row.payment_status, "status": row.status, "ttn": row.ttn, "shipment_status": row.shipment_status} for row in rows]}


@router.post("/admin/orders/{order_id}/create-shipment", dependencies=[Depends(admin_guard)])
async def create_shipment(order_id: str, session: AsyncSession = Depends(db_session)):
    order = await session.get(Order, order_id)
    if not order:
        raise HTTPException(404, "Заказ не найден")
    if order.payment_status != "paid":
        raise HTTPException(409, "Сначала подтвердите оплату")
    if not order.city_ref or not order.warehouse_ref:
        raise HTTPException(400, "Для Nova Poshta нужны city_ref и warehouse_ref")
    ttn = await NovaPoshta(settings).create_shipment(order)
    shipment = await session.scalar(select(Shipment).where(Shipment.order_id == order.id))
    if not shipment:
        shipment = Shipment(order_id=order.id)
        session.add(shipment)
    shipment.tracking_number = ttn
    shipment.status = "Создана накладная"
    order.ttn = ttn
    order.shipment_status = "Создана накладная"
    order.status = "shipping"
    await session.commit()
    await notify(order.telegram_user_id, f"Заказ {order.number} отправлен. ТТН: {ttn}")
    return {"data": {"number": order.number, "ttn": ttn, "status": order.shipment_status}}


@router.post("/webhooks/novaposhta")
async def novaposhta_webhook(payload: dict, session: AsyncSession = Depends(db_session)):
    ttn = str(payload.get("ttn") or payload.get("DocumentNumber") or "")
    if not ttn:
        raise HTTPException(400, "Не указан номер ТТН")
    shipment = await session.scalar(select(Shipment).where(Shipment.tracking_number == ttn))
    if not shipment:
        return {"ok": True}
    status = str(payload.get("status") or payload.get("Status") or "")
    shipment.status = status or shipment.status
    shipment.raw_payload = payload
    order = await session.get(Order, shipment.order_id)
    if order:
        order.shipment_status = shipment.status
    await session.commit()
    return {"ok": True}


@router.get("/admin/analytics", dependencies=[Depends(admin_guard)])
async def admin_analytics(session: AsyncSession = Depends(db_session)):
    rows = (await session.execute(select(OrderItem.product_name, OrderItem.variant_name, func.sum(OrderItem.quantity).label("units")).group_by(OrderItem.product_name, OrderItem.variant_name).order_by(func.sum(OrderItem.quantity).desc()))).all()
    return {"data": [{"product": row.product_name, "variant": row.variant_name, "units": int(row.units)} for row in rows]}


@router.put("/admin/settings/prepayment", dependencies=[Depends(admin_guard)])
async def admin_settings(payload: SettingsUpdate, session: AsyncSession = Depends(db_session)):
    values = {"prepay_100_to_600_minor": payload.prepay_100_to_600_uah * 100, "prepay_600_to_1200_minor": payload.prepay_600_to_1200_uah * 100, "prepay_1200_plus_minor": payload.prepay_1200_plus_uah * 100}
    for key, value in values.items():
        row = await session.get(Setting, key)
        if row:
            row.value = str(value)
        else:
            session.add(Setting(key=key, value=str(value)))
    await session.commit()
    return {"ok": True}


@router.post("/admin/upload", dependencies=[Depends(admin_guard)])
async def admin_upload(file: UploadFile = File(...)):
    if file.content_type not in {"image/png", "image/webp", "image/jpeg"}:
        raise HTTPException(415, "Разрешены PNG, WEBP и JPEG")
    media = Path("media")
    media.mkdir(exist_ok=True)
    suffix = {"image/png": ".png", "image/webp": ".webp", "image/jpeg": ".jpg"}[file.content_type]
    name = f"{uuid4().hex}{suffix}"
    (media / name).write_bytes(await file.read())
    return {"url": f"/media/{name}"}

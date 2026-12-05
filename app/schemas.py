from typing import Literal

from pydantic import BaseModel, Field


class CartLine(BaseModel):
    variant_id: str
    quantity: int = Field(ge=1, le=99)


class Customer(BaseModel):
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    city: str = Field(min_length=1, max_length=120)
    city_ref: str | None = None
    warehouse: str = Field(min_length=1, max_length=160)
    warehouse_ref: str | None = None
    phone: str = Field(min_length=7, max_length=40)


class OrderCreate(BaseModel):
    items: list[CartLine] = Field(min_length=1)
    customer: Customer
    payment_mode: Literal["contact", "partial", "full"] = "contact"


class ManualPaymentSubmit(BaseModel):
    comment: str = Field(default="", max_length=500)


class ProductCreate(BaseModel):
    category_id: str
    name_ru: str
    name_ua: str | None = None
    description: str = ""
    base_price_uah: int = Field(gt=0)
    variant_label_ru: str = "Вкус"
    is_hit: bool = False
    package_photo_url: str | None = None
    atmospheric_photo_url: str | None = None


class CategoryCreate(BaseModel):
    slug: str
    name_ru: str
    name_ua: str | None = None


class VariantCreate(BaseModel):
    product_id: str
    name_ru: str
    name_ua: str | None = None
    price_uah: int | None = Field(default=None, gt=0)
    stock: int = Field(default=0, ge=0)
    package_photo_url: str | None = None
    atmospheric_photo_url: str | None = None


class SettingsUpdate(BaseModel):
    prepay_100_to_600_uah: int = Field(ge=0)
    prepay_600_to_1200_uah: int = Field(ge=0)
    prepay_1200_plus_uah: int = Field(ge=0)

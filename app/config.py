from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    bot_token: str = ""
    public_url: str = "http://localhost:8000"
    webapp_url: str = "http://localhost:8000/"
    admin_token: str = "change-me"
    admin_ids: str = ""
    database_url: str = "sqlite+aiosqlite:///./data/shop.db"
    telegram_init_data_max_age: int = 86400
    support_username: str = "litukrainee"
    liqpay_public_key: str = ""
    liqpay_private_key: str = ""
    liqpay_currency: str = "UAH"
    nova_poshta_api_key: str = ""
    nova_poshta_api_url: str = "https://api.novaposhta.ua/v2.0/json/"
    np_sender_city_ref: str = ""
    np_sender_ref: str = ""
    np_sender_address_ref: str = ""
    np_sender_contact_ref: str = ""
    np_sender_phone: str = ""
    shipment_poll_seconds: int = 900

    @property
    def admin_id_set(self) -> set[int]:
        return {int(value.strip()) for value in self.admin_ids.split(",") if value.strip().isdigit()}


@lru_cache
def get_settings() -> Settings:
    return Settings()

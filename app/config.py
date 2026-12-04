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
    manual_payment_bank: str = ""
    manual_payment_recipient: str = ""
    manual_payment_details: str = ""
    manual_payment_note: str = "После перевода отправьте сообщение «Я оплатил» в магазине."

    @property
    def admin_id_set(self) -> set[int]:
        return {int(value.strip()) for value in self.admin_ids.split(",") if value.strip().isdigit()}


@lru_cache
def get_settings() -> Settings:
    return Settings()

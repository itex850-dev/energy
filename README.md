# LIT ENERGY Shop — Python WebApp + Bot

Готовый магазин: FastAPI API, aiogram 3 bot, SQLite/PostgreSQL, Telegram Mini App, ручная проверка оплаты, остатки, варианты, предоплата, заказы и админка.

## Структура

```text
app/
  main.py                 # FastAPI + фоновые задачи + запуск aiogram
  api.py                  # каталог, корзина, заказы, ручная оплата, админка
  bot.py                  # /start, /support, /orders
  models.py               # categories/products/variants/orders/payments/shipments
  db.py                   # SQLAlchemy async + стартовый ассортимент
  services/pricing.py     # правила предоплаты
webapp/index.html         # Telegram WebApp
admin/index.html          # минимальная админ-панель
```

## Запуск

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
copy .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Для PostgreSQL поменяй `DATABASE_URL` на `postgresql+asyncpg://...`. Для Railway добавь Volume и используй SQLite только с постоянным mount или сразу PostgreSQL.

Railway: Build Command `pip install -r requirements.txt`, Start Command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Для Telegram Mini App нужен публичный HTTPS-домен; `WEBAPP_URL` нельзя задавать без схемы `https://`.

## Variables

Заполни `.env`: `BOT_TOKEN`, `WEBAPP_URL` с HTTPS, `PUBLIC_URL`, `ADMIN_TOKEN`, `ADMIN_IDS` и `MANUAL_PAYMENT_*`. Один Telegram bot token должен использовать только один процесс polling.

## Оплата и доставка

Заказ резервирует остатки и рассчитывает предоплату 150/300/500 грн по сумме. После создания заказа клиент видит реквизиты из `MANUAL_PAYMENT_*`, переводит деньги и нажимает «Я оплатил». Администратор вручную проверяет перевод в `/admin/` и нажимает «Подтвердить оплату» или «Отклонить». Запросов к LiqPay и Новой почте нет; данные города и адреса сохраняются в заказе для ручной связи с клиентом.

## Админка

Открой `/admin/`, введи `ADMIN_TOKEN`. API: `/api/admin/catalog`, `/api/admin/orders`, `/api/admin/orders/{id}/mark-paid`, `/api/admin/orders/{id}/reject-payment`, `/api/admin/analytics`, `/api/admin/products`, `/api/admin/variants`, `/api/admin/settings/prepayment`.

Стартовые товары: Lit energy 290 грн, Доширак 180 грн, чипсы Lit energy 310 грн, Gorilla Energy 229 грн. Остатки и фотографии редактируются через API админки; фото можно загрузить через `/api/admin/upload`.

При отклонении ручной оплаты зарезервированный остаток автоматически возвращается на склад.

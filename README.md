# LIT ENERGY Shop — Python WebApp + Bot

Готовый каркас магазина: FastAPI API, aiogram 3 bot, SQLite/PostgreSQL, Telegram Mini App, LiqPay checkout, Nova Poshta API2.0, остатки, варианты, предоплата, заказы, админка и фоновый трекинг ТТН.

## Структура

```text
app/
  main.py                 # FastAPI + фоновые задачи + запуск aiogram
  api.py                  # каталог, корзина, заказы, LiqPay, админка
  bot.py                  # /start, /support, /orders
  models.py               # categories/products/variants/orders/payments/shipments
  db.py                   # SQLAlchemy async + стартовый ассортимент
  services/pricing.py     # правила предоплаты
  services/liqpay.py      # подпись checkout и callback
  services/novaposhta.py  # создание ТТН и tracking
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

Заполни `.env`: `BOT_TOKEN`, `WEBAPP_URL` с HTTPS, `PUBLIC_URL`, `ADMIN_TOKEN`, `ADMIN_IDS`, LiqPay `public/private_key`, Nova Poshta API key и refs отправителя. Один Telegram bot token должен использовать только один процесс polling; при масштабировании переводи бота на webhook.

## Платежи

Заказ резервирует остатки, рассчитывает предоплату 150/300/500 грн по сумме и создаёт LiqPay Checkout. Callback `/api/webhooks/liqpay` проверяет подпись и переводит заказ в `paid`. Для полной оплаты Mini App отправляет сумму 100%; для частичной — рассчитанную предоплату.

## Доставка

После оплаты администратор вызывает `POST /api/admin/orders/{id}/create-shipment`. Адаптер создаёт ContactPerson и InternetDocument в Nova Poshta, сохраняет ТТН и уведомляет клиента. Фоновый poller вызывает `TrackingDocument/getStatusDocuments` и обновляет статус.

## Админка

Открой `/admin/`, введи `ADMIN_TOKEN`. API: `/api/admin/catalog`, `/api/admin/orders`, `/api/admin/analytics`, `/api/admin/products`, `/api/admin/variants`, `/api/admin/settings/prepayment`.

Стартовые товары: Lit energy 290 грн, Доширак 180 грн, чипсы Lit energy 310 грн, Gorilla Energy 229 грн. Остатки и фотографии редактируются через API админки; фото можно загрузить через `/api/admin/upload`.

`POST /api/admin/orders/{id}/create-shipment` создаёт ТТН вручную из админки, а callback LiqPay пытается создать её автоматически после успешной оплаты, если заполнены `city_ref`, `warehouse_ref` и refs отправителя Nova Poshta.

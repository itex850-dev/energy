# LIT ENERGY — сервер заказов и простой Telegram-бот

Сервер работает с текущим `LIT-ENERGY.html`: отдаёт файл, принимает заказы, сохраняет позиции в JSON, принимает скрин чека и отправляет администратору уведомление в Telegram. Оплата в этой версии — перевод на реквизиты из `.env` с ручной проверкой чека.

## Запуск

1. Установите Node.js 20+.
2. Откройте PowerShell в этой папке и выполните:

```powershell
npm install
Copy-Item .env.example .env
notepad .env
npm start
```

3. Откройте `http://localhost:8787/`. Для Telegram Mini App нужен HTTPS URL, например через reverse proxy или tunnel; в BotFather укажите `TELEGRAM_WEBAPP_URL`.

В Windows можно запустить `start.ps1`. Первый запуск создаст `.env`, если его ещё нет. После заполнения `.env` повторите запуск.

## Что заполнить в `.env`

- `TELEGRAM_BOT_TOKEN` — токен от BotFather.
- `TELEGRAM_ADMIN_IDS` — Telegram ID администраторов через запятую.
- `PAYMENT_CARD`, `PAYMENT_HOLDER`, `PAYMENT_BANK` — реквизиты для перевода.
- `TELEGRAM_WEBAPP_URL` — публичный HTTPS URL страницы.

После запуска бот в режиме long polling отвечает на `/start`, `/help`, `/orders`, `/confirm <id>` и `/reject <id> причина`. Telegram подтверждает, что long polling и webhook взаимоисключающие; этот проект использует polling для простого локального запуска. [Документация Telegram](https://core.telegram.org/bots/api).

## API

- `GET /api/health`
- `GET /api/payment` — публичные реквизиты для перевода из `.env`.
- `GET /api/catalog`
- `POST /api/orders`
- `POST /api/orders/:id/receipt` — multipart поле `receipt`
- `GET /api/orders/:id`
- `GET /api/orders?telegramId=...`
- `GET /api/admin/orders` с `x-admin-key: ADMIN_ID`
- `POST /api/admin/orders/:id/confirm` с `x-admin-key`
- `POST /api/admin/orders/:id/reject` с `{reason}` и `x-admin-key`

Если Mini App открыт внутри Telegram, сервер может проверять `Telegram.WebApp.initData`: включите `TELEGRAM_INITDATA_REQUIRED=true`. Формула проверки реализована по официальному алгоритму WebApp initData: HMAC-SHA-256 с ключом `WebAppData` и токеном бота. [Официальное описание](https://core.telegram.org/bots/webapps).

## Важно про оплату

Сейчас реализована рабочая оплата переводом: клиент видит реквизиты из `.env`, переводит нужную сумму, загружает скрин чека, а заказ и чек отправляются на сервер и администратору в Telegram. Автоматический банковский эквайринг требует отдельного провайдера и его ключей/webhook; его нельзя включить без выбранного сервиса.

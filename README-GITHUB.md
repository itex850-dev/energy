# LIT ENERGY — загрузка в GitHub

В репозитории должны лежать `LIT-ENERGY.html` и папка `lit-energy/server`.

Важно: GitHub Pages запускает только HTML/CSS/JS. Он не запускает Node.js и не сохраняет заказы, чеки или статусы оплаты. Для заказов нужно отдельно запустить backend на Render, Railway, VPS или другом Node.js-хостинге.

## Локальный запуск

```powershell
cd lit-energy/server
npm install
copy .env.example .env
npm start
```

Открой `http://localhost:8787/`.

## Настройки сервера

Заполни переменные в `lit-energy/server/.env`:

```env
TELEGRAM_BOT_TOKEN=
TELEGRAM_ADMIN_IDS=
TELEGRAM_WEBAPP_URL=
PAYMENT_CARD=
PAYMENT_HOLDER=
PAYMENT_BANK=
TELEGRAM_INITDATA_REQUIRED=true
```

`.env` нельзя загружать в GitHub: в нём находятся токен бота и платёжные реквизиты.

Текущая схема оплаты — перевод на карту, загрузка чека и уведомление администратора в Telegram. Для автоматического эквайринга понадобится подключить платёжного провайдера и webhook.

# Бот онлайн-записи
1. Создайте бота в @BotFather, узнайте свой Telegram ID (@userinfobot).
2. `cp .env.example .env`, заполните. WEBAPP_URL — публичный HTTPS-адрес, проксирующий порт 8080.
3. `docker compose up -d --build`
4. Напишите боту /start, затем добавьте услуги и настройки в приложении.

Один мастер и один бизнес на развёртывание. Без Docker: задайте переменные и DATABASE_URL, запустите `python bot.py`.

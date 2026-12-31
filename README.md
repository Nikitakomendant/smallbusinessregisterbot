# Telegram booking bot

[![Deploy on CMO Studio](https://studio.cmopartners.co/deploy-button.svg)](https://studio.cmopartners.co/deploy?repo=https%3A%2F%2Fgithub.com%2FNikitakomendant%2Fsmallbusinessregisterbot)

Online booking for any service business: a Telegram bot with a Mini App. The interface speaks Ukrainian, English and Russian, based on each user's Telegram language.

- Clients pick services and a free slot, reschedule, cancel and get reminders.
- The owner confirms requests, manages the calendar, services, hours and clients, and sees revenue.

![Screenshot](screenshot.png)

## Variables
- `BOT_TOKEN` (required): token from @BotFather.
- `ADMIN_ID` (required): your Telegram numeric id, digits only. Only this account is the owner. The app shows a clear error if it is empty.
- `PUBLIC_URL` (optional): your own HTTPS address. Empty: the project's address.
- `LANGUAGE` (optional): `uk` (default), `en` or `ru`. Language of default texts and owner notifications.

## Setup (5 minutes)
1. Create a bot with @BotFather.
2. Click Deploy and set `BOT_TOKEN`.
3. Set `ADMIN_ID` to your Telegram id (ask @userinfobot), then send `/start` to the bot.
4. Open the app, add services and set your hours.

## Run elsewhere
Copy `.env.example` to `.env`, set `PUBLIC_URL` to an HTTPS address that proxies port 8080, then run `docker compose up -d --build`.

One business and one owner per deployment. Opened in a normal browser, the app shows a link to the bot instead of a broken page.

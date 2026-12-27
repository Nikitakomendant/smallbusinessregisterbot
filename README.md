# Telegram booking bot

[![Deploy on CMO Studio](https://studio.cmopartners.co/deploy-button.svg)](https://studio.cmopartners.co/deploy?repo=https%3A%2F%2Fgithub.com%2FNikitakomendant%2Fsmallbusinessregisterbot)

Online booking for any service business: a Telegram bot with a Mini App. The interface is in Russian.

- Clients pick services and a free slot, reschedule, cancel and get reminders.
- The owner confirms requests, manages the calendar, services, hours and clients, and sees revenue.

![Screenshot](screenshot.png)

## Variables
- `BOT_TOKEN` (required): token from @BotFather.
- `ADMIN_ID` (required): your numeric Telegram ID.
- `PUBLIC_URL` (optional): your own HTTPS address.

## Setup (5 minutes)
1. Create a bot with @BotFather and get your numeric ID from @userinfobot.
2. Click Deploy and set `BOT_TOKEN` and `ADMIN_ID`.
3. Send `/start` to the bot, open the app, add services and set your hours.

## Run elsewhere
Copy `.env.example` to `.env`, set `PUBLIC_URL` to an HTTPS address that proxies port 8080, then run `docker compose up -d --build`.

One business and one owner per deployment.

# USDT Task & Earn Telegram Mini App

A starter Telegram Mini App with:
- Dark purple gaming-style UI
- Home / Earn / Refer / Account screens
- SQLite database
- Telegram user registration
- Referral tracking
- Daily check-in
- Task listing and completion records
- Withdrawal requests
- Admin commands for tasks and withdrawals

## 1. Install

```bash
pip install -r requirements.txt
```

## 2. Configure

Copy `.env.example` to `.env` and set:
- `BOT_TOKEN` = your BotFather token
- `WEBAPP_URL` = your deployed HTTPS Mini App URL
- `ADMIN_IDS` = comma-separated Telegram numeric IDs

## 3. Run

```bash
python bot.py
```

The Mini App is served by FastAPI:

```bash
uvicorn web:app --host 0.0.0.0 --port 8000
```

For production, put the web app behind HTTPS and use the HTTPS URL in BotFather.

## Important

This starter does **not** pretend to have sent money. Withdrawals are stored as pending requests for admin review. Add a legitimate payment provider only after testing and complying with its terms.

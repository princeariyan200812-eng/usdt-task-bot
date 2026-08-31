import os
import sqlite3
from datetime import datetime, timezone

from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import Application, CommandHandler, ContextTypes

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "")
DB_PATH = os.getenv("DB_PATH", "taskbot.db")
ADMIN_IDS = {
    int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
}

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    con = db()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT,
        xp INTEGER DEFAULT 0,
        referrals INTEGER DEFAULT 0,
        referred_by INTEGER,
        last_checkin TEXT
    );

    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        reward INTEGER NOT NULL,
        url TEXT NOT NULL,
        active INTEGER DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS completions (
        user_id INTEGER,
        task_id INTEGER,
        completed_at TEXT,
        PRIMARY KEY(user_id, task_id)
    );

    CREATE TABLE IF NOT EXISTS withdrawals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount REAL,
        address TEXT,
        network TEXT,
        status TEXT DEFAULT 'pending',
        created_at TEXT
    );
    """)
    con.commit()
    con.close()

def register_user(tg_user, ref=None):
    con = db()
    existing = con.execute("SELECT id FROM users WHERE id=?", (tg_user.id,)).fetchone()
    if not existing:
        referred_by = int(ref) if ref and str(ref).isdigit() and int(ref) != tg_user.id else None
        con.execute(
            "INSERT INTO users(id,username,referred_by) VALUES(?,?,?)",
            (tg_user.id, tg_user.username or "", referred_by)
        )
        if referred_by:
            con.execute(
                "UPDATE users SET referrals=referrals+1, xp=xp+250 WHERE id=?",
                (referred_by,)
            )
        con.commit()
    con.close()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ref = context.args[0] if context.args else None
    register_user(update.effective_user, ref)

    keyboard = [[
        InlineKeyboardButton(
            "🚀 Open Earn App",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )
    ]]
    await update.message.reply_text(
        "💎 Welcome to USDT Task Hub!\n\n"
        "Complete available tasks, collect XP, invite friends, "
        "and submit withdrawal requests.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def admin_task(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return
    # /addtask Title|category|reward_xp|url
    raw = " ".join(context.args)
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) != 4:
        await update.message.reply_text(
            "Usage:\n/addtask Title|category|reward_xp|url"
        )
        return
    title, category, reward, url = parts
    if not reward.isdigit():
        await update.message.reply_text("Reward must be an integer XP amount.")
        return
    con = db()
    con.execute(
        "INSERT INTO tasks(title,category,reward,url) VALUES(?,?,?,?)",
        (title, category, int(reward), url)
    )
    con.commit()
    con.close()
    await update.message.reply_text("✅ Task added.")

async def admin_withdrawals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return
    con = db()
    rows = con.execute(
        "SELECT * FROM withdrawals WHERE status='pending' ORDER BY id DESC LIMIT 20"
    ).fetchall()
    con.close()
    if not rows:
        await update.message.reply_text("No pending withdrawals.")
        return
    text = ["💸 Pending withdrawals:"]
    for r in rows:
        text.append(
            f"#{r['id']} | user {r['user_id']} | {r['amount']} USDT | "
            f"{r['network']} | {r['address']}"
        )
    await update.message.reply_text("\n".join(text))

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is missing in .env")
    if not WEBAPP_URL:
        raise RuntimeError("WEBAPP_URL is missing in .env")

    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("addtask", admin_task))
    app.add_handler(CommandHandler("withdrawals", admin_withdrawals))
    app.run_polling()

if __name__ == "__main__":
    main()

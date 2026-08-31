import os
import sqlite3
from datetime import datetime, timezone

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

load_dotenv()
DB_PATH = os.getenv("DB_PATH", "taskbot.db")

app = FastAPI(title="USDT Task Hub")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

class UserIn(BaseModel):
    telegram_id: int
    username: str = ""

class CompleteIn(BaseModel):
    telegram_id: int
    task_id: int

class WithdrawIn(BaseModel):
    telegram_id: int
    amount: float
    address: str
    network: str = "TRC20"

@app.get("/", response_class=HTMLResponse)
def index():
    with open("static/index.html", encoding="utf-8") as f:
        return f.read()

@app.post("/api/user")
def user(data: UserIn):
    con = db()
    row = con.execute("SELECT * FROM users WHERE id=?", (data.telegram_id,)).fetchone()
    if not row:
        con.execute(
            "INSERT INTO users(id,username) VALUES(?,?)",
            (data.telegram_id, data.username)
        )
        con.commit()
        row = con.execute("SELECT * FROM users WHERE id=?", (data.telegram_id,)).fetchone()
    con.close()
    return dict(row)

@app.get("/api/tasks")
def tasks(telegram_id: int):
    con = db()
    rows = con.execute("""
        SELECT t.*, c.completed_at
        FROM tasks t
        LEFT JOIN completions c
          ON c.task_id=t.id AND c.user_id=?
        WHERE t.active=1
        ORDER BY t.id DESC
    """, (telegram_id,)).fetchall()
    con.close()
    return [dict(r) for r in rows]

@app.post("/api/complete")
def complete(data: CompleteIn):
    con = db()
    task = con.execute(
        "SELECT * FROM tasks WHERE id=? AND active=1", (data.task_id,)
    ).fetchone()
    if not task:
        con.close()
        raise HTTPException(404, "Task not found")

    already = con.execute(
        "SELECT 1 FROM completions WHERE user_id=? AND task_id=?",
        (data.telegram_id, data.task_id)
    ).fetchone()
    if already:
        con.close()
        return {"ok": False, "message": "Already completed"}

    now = datetime.now(timezone.utc).isoformat()
    con.execute(
        "INSERT INTO completions(user_id,task_id,completed_at) VALUES(?,?,?)",
        (data.telegram_id, data.task_id, now)
    )
    con.execute(
        "UPDATE users SET xp=xp+? WHERE id=?",
        (task["reward"], data.telegram_id)
    )
    con.commit()
    con.close()
    return {"ok": True, "reward": task["reward"]}

@app.post("/api/checkin")
def checkin(telegram_id: int):
    today = datetime.now(timezone.utc).date().isoformat()
    con = db()
    row = con.execute(
        "SELECT last_checkin FROM users WHERE id=?", (telegram_id,)
    ).fetchone()
    if not row:
        con.close()
        raise HTTPException(404, "User not found")
    if row["last_checkin"] == today:
        con.close()
        return {"ok": False, "message": "Already checked in today"}

    con.execute(
        "UPDATE users SET xp=xp+10,last_checkin=? WHERE id=?",
        (today, telegram_id)
    )
    con.commit()
    con.close()
    return {"ok": True, "reward": 10}

@app.post("/api/withdraw")
def withdraw(data: WithdrawIn):
    if data.amount <= 0:
        raise HTTPException(400, "Invalid amount")
    if len(data.address.strip()) < 10:
        raise HTTPException(400, "Invalid wallet address")

    con = db()
    user = con.execute(
        "SELECT xp FROM users WHERE id=?", (data.telegram_id,)
    ).fetchone()
    if not user:
        con.close()
        raise HTTPException(404, "User not found")

    # Example conversion only; change this to your own transparent business rule.
    required_xp = int(data.amount * 10000)
    if user["xp"] < required_xp:
        con.close()
        raise HTTPException(400, "Insufficient XP")

    con.execute(
        "UPDATE users SET xp=xp-? WHERE id=?",
        (required_xp, data.telegram_id)
    )
    con.execute(
        """INSERT INTO withdrawals
           (user_id,amount,address,network,created_at)
           VALUES(?,?,?,?,?)""",
        (
            data.telegram_id, data.amount, data.address.strip(),
            data.network, datetime.now(timezone.utc).isoformat()
        )
    )
    con.commit()
    con.close()
    return {"ok": True, "message": "Withdrawal request submitted for review."}

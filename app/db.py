from __future__ import annotations

import aiosqlite
from datetime import datetime
from pathlib import Path

from .config import settings


SCHEMA_SQL = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS users (
  telegram_id INTEGER PRIMARY KEY,
  username TEXT,
  first_name TEXT,
  credits INTEGER NOT NULL DEFAULT 0,
  referrer_id INTEGER,
  referral_rewarded INTEGER NOT NULL DEFAULT 0,
  share_rewarded INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS generations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  telegram_id INTEGER NOT NULL,
  gen_type TEXT NOT NULL,
  provider TEXT NOT NULL,
  model TEXT NOT NULL,
  prompt TEXT NOT NULL,
  result_path TEXT,
  status TEXT NOT NULL,
  error TEXT,
  created_at TEXT NOT NULL
);
"""


async def get_db() -> aiosqlite.Connection:
    # Ensure parent dir exists
    Path(settings.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = await aiosqlite.connect(settings.DB_PATH)
    conn.row_factory = aiosqlite.Row
    return conn


async def init_db() -> None:
    conn = await get_db()
    try:
        await conn.executescript(SCHEMA_SQL)
        await conn.commit()
    finally:
        await conn.close()


async def get_user(telegram_id: int):
    conn = await get_db()
    try:
        cur = await conn.execute("SELECT * FROM users WHERE telegram_id=?", (telegram_id,))
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await conn.close()


async def upsert_user(telegram_id: int, username: str | None, first_name: str | None, referrer_id: int | None = None):
    conn = await get_db()
    try:
        now = datetime.utcnow().isoformat()
        existing = await conn.execute("SELECT telegram_id, referrer_id FROM users WHERE telegram_id=?", (telegram_id,))
        row = await existing.fetchone()
        if row is None:
            credits = settings.FREE_CREDITS
            await conn.execute(
                "INSERT INTO users(telegram_id, username, first_name, credits, referrer_id, created_at) VALUES(?,?,?,?,?,?)",
                (telegram_id, username, first_name, credits, referrer_id, now),
            )
        else:
            # Keep the first referrer_id that was set
            current_ref = row["referrer_id"]
            new_ref = current_ref if current_ref is not None else referrer_id
            await conn.execute(
                "UPDATE users SET username=?, first_name=?, referrer_id=? WHERE telegram_id=?",
                (username, first_name, new_ref, telegram_id),
            )
        await conn.commit()
    finally:
        await conn.close()


async def add_credits(telegram_id: int, amount: int):
    conn = await get_db()
    try:
        await conn.execute("UPDATE users SET credits = credits + ? WHERE telegram_id=?", (amount, telegram_id))
        await conn.commit()
    finally:
        await conn.close()


async def spend_credit(telegram_id: int, amount: int = 1) -> bool:
    conn = await get_db()
    try:
        cur = await conn.execute("SELECT credits FROM users WHERE telegram_id=?", (telegram_id,))
        row = await cur.fetchone()
        if not row:
            return False
        credits = int(row["credits"])
        if credits < amount:
            return False
        await conn.execute("UPDATE users SET credits = credits - ? WHERE telegram_id=?", (amount, telegram_id))
        await conn.commit()
        return True
    finally:
        await conn.close()


async def mark_share_rewarded(telegram_id: int) -> bool:
    """Returns True if we just marked (i.e., user wasn't rewarded before)."""
    conn = await get_db()
    try:
        cur = await conn.execute("SELECT share_rewarded FROM users WHERE telegram_id=?", (telegram_id,))
        row = await cur.fetchone()
        if not row:
            return False
        if int(row["share_rewarded"]) == 1:
            return False
        await conn.execute("UPDATE users SET share_rewarded=1 WHERE telegram_id=?", (telegram_id,))
        await conn.commit()
        return True
    finally:
        await conn.close()


async def mark_referral_rewarded(telegram_id: int) -> bool:
    conn = await get_db()
    try:
        cur = await conn.execute("SELECT referral_rewarded, referrer_id FROM users WHERE telegram_id=?", (telegram_id,))
        row = await cur.fetchone()
        if not row:
            return False
        if int(row["referral_rewarded"]) == 1:
            return False
        if row["referrer_id"] is None:
            return False
        await conn.execute("UPDATE users SET referral_rewarded=1 WHERE telegram_id=?", (telegram_id,))
        await conn.commit()
        return True
    finally:
        await conn.close()


async def get_referrer_id(telegram_id: int) -> int | None:
    conn = await get_db()
    try:
        cur = await conn.execute("SELECT referrer_id FROM users WHERE telegram_id=?", (telegram_id,))
        row = await cur.fetchone()
        if not row:
            return None
        return row["referrer_id"]
    finally:
        await conn.close()


async def log_generation(telegram_id: int, gen_type: str, provider: str, model: str, prompt: str, status: str, result_path: str | None = None, error: str | None = None):
    conn = await get_db()
    try:
        now = datetime.utcnow().isoformat()
        await conn.execute(
            "INSERT INTO generations(telegram_id, gen_type, provider, model, prompt, result_path, status, error, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (telegram_id, gen_type, provider, model, prompt, result_path, status, error, now),
        )
        await conn.commit()
    finally:
        await conn.close()


# ---------------------------------------------------------------------------
# Compatibility aliases (used by app.api)
# ---------------------------------------------------------------------------

async def ensure_user(telegram_id: int, username: str | None = None, first_name: str | None = None) -> dict:
    """Create the user row if missing and return the user dict."""
    await upsert_user(telegram_id=telegram_id, username=username, first_name=first_name)
    user = await get_user(telegram_id)
    return user or {"telegram_id": telegram_id, "credits": 0}


async def get_credits(telegram_id: int) -> int:
    user = await get_user(telegram_id)
    if not user:
        user = await ensure_user(telegram_id)
    return int(user.get("credits", 0))


async def was_shared(telegram_id: int) -> bool:
    user = await get_user(telegram_id)
    return bool(user and int(user.get("share_rewarded", 0)) == 1)


async def mark_shared(telegram_id: int) -> bool:
    return await mark_share_rewarded(telegram_id)


async def consume_credit(telegram_id: int, amount: int = 1) -> bool:
    return await spend_credit(telegram_id, amount=amount)


async def record_generation(
    telegram_id: int,
    kind: str,
    provider: str,
    model: str,
    prompt: str,
    status: str,
    result_path: str | None = None,
    error: str | None = None,
):
    return await log_generation(
        telegram_id=telegram_id,
        gen_type=kind,
        provider=provider,
        model=model,
        prompt=prompt,
        status=status,
        result_path=result_path,
        error=error,
    )

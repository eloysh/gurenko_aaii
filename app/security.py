from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

from jose import jwt

from .config import settings


def verify_telegram_init_data(init_data: str) -> dict:
    """Verify Telegram WebApp initData.

    Returns the parsed data dict on success, raises ValueError on failure.
    Telegram docs: https://core.telegram.org/bots/webapps#validating-data-received-via-the-web-app
    """
    if not init_data or "=" not in init_data:
        raise ValueError("initData is empty")

    pairs = dict(parse_qsl(init_data, strict_parsing=True))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        raise ValueError("Missing hash")

    # Create data-check-string
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))

    # secret_key = HMAC_SHA256("WebAppData", bot_token)
    secret_key = hmac.new(key=b"WebAppData", msg=settings.BOT_TOKEN.encode(), digestmod=hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    if calculated_hash != received_hash:
        raise ValueError("Bad hash")

    # Parse user field if present
    if "user" in pairs:
        try:
            pairs["user"] = json.loads(pairs["user"])
        except json.JSONDecodeError:
            pass

    return pairs


def issue_session_jwt(telegram_id: int) -> str:
    now = int(time.time())
    payload = {
        "sub": str(telegram_id),
        "iat": now,
        "exp": now + 60 * 60 * 24 * 7,  # 7 days
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def read_session_jwt(token: str) -> int:
    payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
    return int(payload["sub"])

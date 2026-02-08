from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import (
    init_db,
    ensure_user,
    get_credits,
    add_credits,
    mark_shared,
    was_shared,
    consume_credit,
    record_generation,
)
from .security import verify_telegram_init_data, create_jwt
from .hf_client import hf_chat, hf_text_to_image, hf_image_to_image, hf_text_to_video, hf_image_to_video, hf_text_to_speech
from .seedream_client import SeedreamClient


app = FastAPI(title="creator_kristina.ai API", version="1.0.0")

# Basic CORS for Telegram Mini App usage
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure dirs
Path(settings.FILES_DIR).mkdir(parents=True, exist_ok=True)

# Static webapp
webapp_path = Path(__file__).resolve().parent.parent / "webapp"
if webapp_path.exists():
    app.mount("/", StaticFiles(directory=str(webapp_path), html=True), name="webapp")

# Static generated files
app.mount("/files", StaticFiles(directory=settings.FILES_DIR), name="files")


@app.on_event("startup")
async def _startup():
    await init_db()


def _file_url(filename: str) -> str:
    return f"{settings.WEBAPP_URL.rstrip('/')}/files/{filename}" if settings.WEBAPP_URL else f"/files/{filename}"
import time

def _uniq(prefix: str, ext: str) -> str:
    return f"{prefix}_{time.time_ns()}.{ext}"



@app.post("/api/auth/telegram")
async def auth_telegram(initData: str = Form(...)):
    try:
        data = verify_telegram_init_data(initData)
        user = data.get("user")
        if not user:
            raise ValueError("No user in initData")
        telegram_id = int(user["id"])
        await ensure_user(
            telegram_id=telegram_id,
            username=user.get("username"),
            first_name=user.get("first_name"),
        )
        token = create_jwt(telegram_id)
        credits = await get_credits(telegram_id)
        return {"ok": True, "token": token, "telegram_id": telegram_id, "credits": credits}
    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))


@app.get("/api/user/me")
async def me(telegram_id: int):
    credits = await get_credits(telegram_id)
    return {"telegram_id": telegram_id, "credits": credits}


@app.post("/api/bonus/share")
async def bonus_share(telegram_id: int):
    # One-time bonus for "I shared" action
    if await was_shared(telegram_id):
        return {"ok": True, "already": True, "credits": await get_credits(telegram_id)}
    await add_credits(telegram_id, settings.SHARE_BONUS, reason="share_bonus")
    await mark_shared(telegram_id)
    return {"ok": True, "already": False, "credits": await get_credits(telegram_id)}


@app.post("/api/generate/chat")
async def generate_chat(telegram_id: int, prompt: str = Form(...), model: Optional[str] = Form(None)):
    await consume_credit(telegram_id)
    try:
        out = hf_chat(prompt, model=model)
        await record_generation(telegram_id, kind="chat", prompt=prompt, model=model or settings.MODEL_CHAT, provider="hf")
        return {"ok": True, "text": out, "credits": await get_credits(telegram_id)}
    except Exception as e:
        # refund on error
        await add_credits(telegram_id, 1, reason="refund")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/generate/image")
async def generate_image(telegram_id: int, prompt: str = Form(...), model: Optional[str] = Form(None), provider: str = Form("hf")):
    await consume_credit(telegram_id)
    try:
        if provider == "seedream" and settings.SEEDREAM_API_KEY:
            cli = SeedreamClient(api_key=settings.SEEDREAM_API_KEY, base_url=settings.SEEDREAM_BASE_URL)
            img = cli.text_to_image(prompt=prompt, model=settings.SEEDREAM_MODEL)
            filename = _uniq(f"img_{telegram_id}", 'png')
        else:
            img = hf_text_to_image(prompt=prompt, model=model)
            filename = _uniq(f"img_{telegram_id}", 'png')
        path = Path(settings.FILES_DIR) / filename
        img.save(path, format="PNG")
        await record_generation(telegram_id, kind="image", prompt=prompt, model=model or settings.MODEL_T2I, provider=provider)
        return {"ok": True, "url": _file_url(filename), "credits": await get_credits(telegram_id)}
    except Exception as e:
        await add_credits(telegram_id, 1, reason="refund")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/generate/image_edit")
async def generate_image_edit(
    telegram_id: int,
    prompt: str = Form(...),
    image: UploadFile = File(...),
    model: Optional[str] = Form(None),
    provider: str = Form("hf"),
):
    await consume_credit(telegram_id)
    try:
        img_bytes = await image.read()
        if provider == "seedream" and settings.SEEDREAM_API_KEY:
            cli = SeedreamClient(api_key=settings.SEEDREAM_API_KEY, base_url=settings.SEEDREAM_BASE_URL)
            out_img = cli.image_to_image(prompt=prompt, image_bytes=img_bytes, model=settings.SEEDREAM_MODEL)
            filename = _uniq(f"edit_{telegram_id}", 'png')
        else:
            out_img = hf_image_to_image(image_bytes=img_bytes, prompt=prompt, model=model)
            filename = _uniq(f"edit_{telegram_id}", 'png')
        path = Path(settings.FILES_DIR) / filename
        out_img.save(path, format="PNG")
        await record_generation(telegram_id, kind="image_edit", prompt=prompt, model=model or settings.MODEL_I2I, provider=provider)
        return {"ok": True, "url": _file_url(filename), "credits": await get_credits(telegram_id)}
    except Exception as e:
        await add_credits(telegram_id, 1, reason="refund")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/generate/video")
async def generate_video(telegram_id: int, prompt: str = Form(...), model: Optional[str] = Form(None)):
    await consume_credit(telegram_id)
    try:
        video = hf_text_to_video(prompt=prompt, model=model)
        filename = _uniq(f"vid_{telegram_id}", 'mp4')
        path = Path(settings.FILES_DIR) / filename
        path.write_bytes(video)
        await record_generation(telegram_id, kind="video", prompt=prompt, model=model or settings.MODEL_T2V, provider="hf")
        return {"ok": True, "url": _file_url(filename), "credits": await get_credits(telegram_id)}
    except Exception as e:
        await add_credits(telegram_id, 1, reason="refund")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/generate/animate")
async def animate_photo(
    telegram_id: int,
    prompt: str = Form(...),
    image: UploadFile = File(...),
    model: Optional[str] = Form(None),
):
    await consume_credit(telegram_id)
    try:
        img_bytes = await image.read()
        video = hf_image_to_video(image_bytes=img_bytes, prompt=prompt, model=model)
        filename = _uniq(f"anim_{telegram_id}", 'mp4')
        path = Path(settings.FILES_DIR) / filename
        path.write_bytes(video)
        await record_generation(telegram_id, kind="animate", prompt=prompt, model=model or settings.MODEL_I2V, provider="hf")
        return {"ok": True, "url": _file_url(filename), "credits": await get_credits(telegram_id)}
    except Exception as e:
        await add_credits(telegram_id, 1, reason="refund")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/generate/tts")
async def generate_tts(
    telegram_id: int,
    text: str = Form(...),
    voice: Optional[str] = Form(None),
    model: Optional[str] = Form(None),
):
    await consume_credit(telegram_id)
    try:
        audio = hf_text_to_speech(text=text, voice=voice, model=model)
        filename = _uniq(f"tts_{telegram_id}", 'wav')
        path = Path(settings.FILES_DIR) / filename
        path.write_bytes(audio)
        await record_generation(telegram_id, kind="tts", prompt=text, model=model or settings.MODEL_TTS, provider="hf")
        return {"ok": True, "url": _file_url(filename), "credits": await get_credits(telegram_id)}
    except Exception as e:
        await add_credits(telegram_id, 1, reason="refund")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health():
    return {"ok": True}

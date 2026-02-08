from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Optional

from huggingface_hub import InferenceClient
from PIL import Image

from .config import settings


@dataclass
class HFResult:
    media_bytes: bytes
    mime_type: str


def _client() -> InferenceClient:
    return InferenceClient(provider=settings.HF_PROVIDER, api_key=settings.HF_TOKEN)


def chat(prompt: str, system: str = "") -> str:
    client = _client()
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    # chat.completions.create is an alias of chat_completion in InferenceClient docs
    resp = client.chat.completions.create(
        model=settings.MODEL_CHAT,
        messages=messages,
        max_tokens=1000,
    )
    return resp.choices[0].message.content


def t2i(prompt: str, model: Optional[str] = None) -> Image.Image:
    client = _client()
    return client.text_to_image(
        prompt=prompt,
        model=model or settings.MODEL_T2I,
    )


def i2i(image_bytes: bytes, prompt: str, model: Optional[str] = None) -> Image.Image:
    client = _client()
    return client.image_to_image(
        image=image_bytes,
        prompt=prompt,
        model=model or settings.MODEL_I2I,
    )


def t2v(prompt: str, model: Optional[str] = None) -> HFResult:
    client = _client()
    out = client.text_to_video(
        prompt=prompt,
        model=model or settings.MODEL_T2V,
    )
    # According to docs, text_to_video returns raw bytes
    return HFResult(media_bytes=out, mime_type="video/mp4")


def i2v(image_bytes: bytes, prompt: str = "", model: Optional[str] = None) -> HFResult:
    client = _client()
    out = client.image_to_video(
        image=image_bytes,
        prompt=prompt,
        model=model or settings.MODEL_I2V,
    )
    return HFResult(media_bytes=out, mime_type="video/mp4")


def tts(text: str, model: Optional[str] = None, voice: Optional[str] = None) -> HFResult:
    client = _client()
    extra_body = {}
    if voice:
        extra_body["voice"] = voice
    audio_bytes = client.text_to_speech(
        text=text,
        model=model or settings.MODEL_TTS,
        extra_body=extra_body or None,
    )
    return HFResult(media_bytes=audio_bytes, mime_type="audio/wav")


def asr(audio_path_or_bytes, model: Optional[str] = None) -> str:
    client = _client()
    out = client.automatic_speech_recognition(
        audio=audio_path_or_bytes,
        model=model or settings.MODEL_ASR,
    )
    return getattr(out, "text", str(out))

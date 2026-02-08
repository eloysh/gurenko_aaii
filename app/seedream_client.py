from __future__ import annotations

import base64
import io
from typing import Optional

import requests
from PIL import Image


class SeedreamClient:
    """Simple OpenAI-compatible wrapper for Seedream via 302.ai.

    Docs: https://doc-en.302.ai/model/bytedance/seedream-4.5

    Notes:
    - This is optional. Your main app uses Hugging Face Inference Providers (serverless).
    - Set SEEDREAM_API_KEY to enable.
    """

    BASE_URL = "https://api.302.ai/v1"

    def __init__(self, api_key: str, model: str = "seedream-4.5"):
        self.api_key = api_key
        self.model = model

    def text_to_image(self, prompt: str, size: str = "2K", n: int = 1) -> Image.Image:
        url = f"{self.BASE_URL}/images/generations"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {"model": self.model, "prompt": prompt, "size": size, "n": n}
        r = requests.post(url, headers=headers, json=payload, timeout=300)
        r.raise_for_status()
        data = r.json()
        b64 = data["data"][0]["b64_json"]
        img_bytes = base64.b64decode(b64)
        return Image.open(io.BytesIO(img_bytes)).convert("RGB")

    def image_to_image(self, image: Image.Image, prompt: str, size: str = "2K", n: int = 1) -> Image.Image:
        url = f"{self.BASE_URL}/images/edits"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        buf.seek(0)
        files = {
            "image": ("image.png", buf, "image/png"),
        }
        data = {"model": self.model, "prompt": prompt, "size": size, "n": n}
        r = requests.post(url, headers=headers, data=data, files=files, timeout=300)
        r.raise_for_status()
        out = r.json()["data"][0]["b64_json"]
        img_bytes = base64.b64decode(out)
        return Image.open(io.BytesIO(img_bytes)).convert("RGB")

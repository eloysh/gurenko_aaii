from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    """Environment-driven settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Telegram
    BOT_TOKEN: str = Field(default="")
    ADMIN_IDS: str = Field(default="")  # comma-separated telegram user ids
    CHANNEL_URL: str = Field(default="https://t.me/creator_kristina_ai")
    BOT_URL: str = Field(default="https://t.me/creator_kristina_ai_bot")
    WEBAPP_URL: str = Field(default="http://localhost:8000")

    # Hugging Face Inference Providers (serverless)
    HF_TOKEN: str = Field(default="")
    HF_PROVIDER: str = Field(default="auto")

    # Default models (edit anytime)
    MODEL_CHAT: str = Field(default="deepseek-ai/DeepSeek-R1-0528:fastest")
    MODEL_ASR: str = Field(default="openai/whisper-large-v3-turbo")
    MODEL_T2I: str = Field(default="black-forest-labs/FLUX.1-schnell")
    MODEL_I2I: str = Field(default="Qwen/Qwen-Image-Edit")
    MODEL_T2V: str = Field(default="Wan-AI/Wan2.2-T2V-A14B")
    MODEL_I2V: str = Field(default="Wan-AI/Wan2.2-Animate-14B")
    MODEL_TTS: str = Field(default="hexgrad/Kokoro-82M")

    # Optional Seedream (via 302.ai)
    SEEDREAM_API_KEY: str = Field(default="")
    SEEDREAM_BASE_URL: str = Field(default="https://api.302.ai")

    # App
    JWT_SECRET: str = Field(default="change-me")
    DB_PATH: str = Field(default="./data/app.db")
    FILES_DIR: str = Field(default="./data/files")

    # Credits & bonuses
    FREE_CREDITS: int = Field(default=2)
    SHARE_BONUS: int = Field(default=1)
    REFERRAL_BONUS: int = Field(default=1)

    def admin_id_set(self) -> set[int]:
        if not self.ADMIN_IDS.strip():
            return set()
        return {int(x.strip()) for x in self.ADMIN_IDS.split(",") if x.strip().isdigit()}


settings = Settings()

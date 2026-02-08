# creator_krisrina.ai — Telegram Mini App + Bot + Hugging Face Inference (serverless)

Готовый проект «под ключ»:
- **Telegram bot** (aiogram 3)
- **Telegram Mini App (WebApp)** (статическая страница `/webapp`)
- **Backend API** (FastAPI)
- Генерации через **Hugging Face Inference Providers (serverless)**:
  - Chat (LLM)
  - Text→Image, Image→Image
  - Text→Video, Image→Video (оживление фото)
  - ASR (Speech→Text)
  - TTS (Text→Speech)
- **Кредиты**: 2 бесплатные генерации новичку + бонус за «поделиться» + рефerrals
- (Опционально) **Seedream 4.5** через 302.ai API (OpenAI‑compatible)

> ⚠️ Важно: часть моделей может требовать доступ/согласие (gated) и/или не поддерживаться выбранным провайдером. В `.env` можно быстро менять модели.

---

## 1) Быстрый старт локально

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# заполните .env
uvicorn app.api:app --reload
# В另ном терминале:
python -m app.bot_worker
```

Откройте mini‑app:
- локально: http://127.0.0.1:8000
- в Telegram: добавьте WebApp URL через BotFather и откройте кнопкой в боте

---

## 2) Деплой на Render (одним Blueprint)

1. Создайте репозиторий в GitHub и залейте туда проект.
2. В Render → **New** → **Blueprint** → выберите репозиторий.
3. Render прочитает `render.yaml` и создаст 2 сервиса:
   - `creator-kristina-api` (web)
   - `creator-kristina-bot` (worker)
4. В `Environment` добавьте переменные:

- `BOT_TOKEN` — токен Telegram бота
- `HF_TOKEN` — Hugging Face token
- `WEBAPP_URL` — URL web сервиса Render (например, `https://creator-kristina-api.onrender.com`)
- `BOT_URL` — ссылка на бота
- `CHANNEL_URL` — ссылка на канал
- `JWT_SECRET` — любой длинный секрет

---

## 3) Как работает монетизация/кредиты

- Новому пользователю выдается `FREE_CREDITS` (по умолчанию 2).
- Каждый успешный генератор списывает 1 кредит.
- `bonus/share`: один раз начисляет `SHARE_BONUS` (по умолчанию 1).
- Рефerral: пользователь приходит по ссылке `/start <ref_id>` → рефереру начисляется `REFERRAL_BONUS` один раз.

> Реальную оплату Stars/подписок можно подключить следующим шагом (нужны токены/настройки платежей).

---

## 4) Модели по умолчанию

Настраиваются через `.env`:
- `MODEL_CHAT` — LLM чат
- `MODEL_T2I` — text→image
- `MODEL_I2I` — image→image
- `MODEL_T2V` — text→video
- `MODEL_I2V` — image→video (оживление)
- `MODEL_ASR` — speech→text
- `MODEL_TTS` — text→speech

Провайдер Inference Providers:
- `HF_PROVIDER=auto` (или конкретный: `fal-ai`, `replicate`, и т.д. — зависит от поддерживаемых провайдеров)

---

## 5) Seedream 4.5 (опционально)

В `app/seedream_client.py` есть клиент под 302.ai (OpenAI‑совместимый images API).
Чтобы включить — добавьте в `.env`:

- `SEEDREAM_API_KEY=...`
- `SEEDREAM_MODEL=seedream-4.5`

И используйте в API (можно легко расширить, сейчас основной путь — Hugging Face).

---

## Структура

```
creator_krisrina.ai/
  app/
    api.py               # FastAPI
    bot.py               # aiogram handlers
    bot_worker.py        # polling worker
    config.py            # env settings
    db.py                # SQLite
    hf_client.py         # Hugging Face Inference
    seedream_client.py   # optional Seedream via 302.ai
    security.py          # Telegram WebApp initData verify + JWT
  webapp/
    index.html
    style.css
    app.js
  data/                  # db + files (на Render может быть ephemeral)
  render.yaml
  requirements.txt
  .env.example
```

---

## Частые ошибки

### «Bot is not running!» (Telegraf)
Это ошибка Node/Telegraf проекта, когда вызывают `bot.stop()` до `bot.launch()`. В этом проекте (aiogram) её нет.

### Render: `Cannot find module server.js`
Это тоже из Node‑проекта, где старт‑команда `node server.js`, а файла нет. Здесь старт‑команда — `uvicorn app.api:app`.

---

Если хочешь — следующим шагом добавлю:
- оплату Telegram Stars + пакеты кредитов
- очередь задач для видео (чтобы не блокировать API)
- админку внутри бота (просмотр пользователей/кредитов/логов)

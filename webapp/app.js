const $ = (id) => document.getElementById(id);

let AUTH = { token: null, telegram_id: null };

function setStatus(msg) {
  $("status").textContent = msg || "";
}

function setCredits(n) {
  $("credits").textContent = String(n ?? "?");
}

async function api(path, { method = "POST", ...init } = {}) {
  const headers = init.headers || {};
  if (!(init.body instanceof FormData)) {
    headers["Content-Type"] = headers["Content-Type"] || "application/json";
  }
  if (AUTH.token) headers["Authorization"] = `Bearer ${AUTH.token}`;
  const res = await fetch(path, { method, ...init, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || data.error || `HTTP ${res.status}`);
  return data;
}

async function auth() {
  const tg = window.Telegram?.WebApp;
  if (!tg || !tg.initData) {
    setStatus("Открой mini‑app внутри Telegram");
    return;
  }

  const r = await api("/api/auth/telegram", {
    body: JSON.stringify({ initData: tg.initData }),
  });
  AUTH.token = r.token;
  AUTH.telegram_id = r.telegram_id;
  setCredits(r.credits);
  setStatus(`Привет, ${r.user.first_name || ""}!`);
  tg.expand();
}

async function generate() {
  const mode = $("mode").value;
  const prompt = $("prompt").value.trim();
  const model = $("model").value.trim();
  const provider = $("provider").value.trim();

  if (!prompt) throw new Error("Напиши промпт");

  $("result").classList.add("hidden");
  setStatus("Генерирую…");

  let r;
  if (mode === "image") {
    r = await api("/api/generate/image", {
      body: JSON.stringify({ prompt, model, provider }),
    });
    showMedia(r.url, "image");
  } else if (mode === "video") {
    r = await api("/api/generate/video", {
      body: JSON.stringify({ prompt, model, provider }),
    });
    showMedia(r.url, "video");
  } else if (mode === "animate") {
    const file = $("image_file").files?.[0];
    if (!file) throw new Error("Загрузи фото для оживления");
    const fd = new FormData();
    fd.append("prompt", prompt);
    fd.append("model", model);
    fd.append("provider", provider);
    fd.append("image", file);
    r = await api("/api/generate/animate", { body: fd, headers: {} });
    showMedia(r.url, "video");
  } else if (mode === "tts") {
    r = await api("/api/generate/tts", {
      body: JSON.stringify({ text: prompt, model, provider }),
    });
    showMedia(r.url, "audio");
  } else if (mode === "asr") {
    const file = $("audio_file").files?.[0];
    if (!file) throw new Error("Загрузи аудио");
    const fd = new FormData();
    fd.append("model", model);
    fd.append("provider", provider);
    fd.append("audio", file);
    r = await api("/api/generate/asr", { body: fd, headers: {} });
    $("result_link").href = "#";
    $("result_link").textContent = "";
    $("result").classList.remove("hidden");
    $("result_media").innerHTML = `<pre class="pre">${escapeHtml(r.text || "")}</pre>`;
  } else if (mode === "chat") {
    r = await api("/api/chat", {
      body: JSON.stringify({ message: prompt, model, provider }),
    });
    $("result_link").href = "#";
    $("result_link").textContent = "";
    $("result").classList.remove("hidden");
    $("result_media").innerHTML = `<pre class="pre">${escapeHtml(r.reply || "")}</pre>`;
  }

  if (r?.credits !== undefined) setCredits(r.credits);
  setStatus("Готово ✅");
}

function showMedia(url, kind) {
  $("result").classList.remove("hidden");
  $("result_link").href = url;
  $("result_link").textContent = "Открыть файл";

  if (kind === "image") {
    $("result_media").innerHTML = `<img src="${url}" alt="result" />`;
  } else if (kind === "video") {
    $("result_media").innerHTML = `<video src="${url}" controls playsinline></video>`;
  } else if (kind === "audio") {
    $("result_media").innerHTML = `<audio src="${url}" controls></audio>`;
  }
}

function escapeHtml(s) {
  return s
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function toggleUploads() {
  const mode = $("mode").value;
  $("image_upload").classList.toggle("hidden", mode !== "animate");
  $("audio_upload").classList.toggle("hidden", mode !== "asr");
}

async function shareBonus() {
  const type = $("bonus_type").value;
  const r = await api("/api/bonus/share", {
    body: JSON.stringify({ bonus_type: type }),
  });
  setCredits(r.credits);
  setStatus("Бонус начислен 🎁");
}

$("mode").addEventListener("change", toggleUploads);
$("gen").addEventListener("click", async () => {
  try {
    await generate();
  } catch (e) {
    setStatus(`Ошибка: ${e.message}`);
  }
});

$("claim_bonus").addEventListener("click", async () => {
  try {
    await shareBonus();
  } catch (e) {
    setStatus(`Ошибка: ${e.message}`);
  }
});

window.addEventListener("load", async () => {
  toggleUploads();
  try {
    await auth();
  } catch (e) {
    setStatus(`Auth error: ${e.message}`);
  }
});

import os
import io
import time
import glob
import json
import sqlite3
import logging
import asyncio
import random
import shutil
import tempfile
import subprocess
import re
from pathlib import Path
from datetime import datetime, timedelta
from collections import deque

from PIL import Image
from aiohttp import web

from aiogram import Bot, Dispatcher, types as tg_types
from aiogram.enums import ChatAction
from aiogram.filters import Command

from google import genai
from google.genai import types as gtypes

# ==================== КОНФИГУРАЦИЯ ====================
GEMINI_API_KEY = "AQ.Ab8RN6LkXPTWOobN70f0BlE_KpObM7jcyUDPecZzl7ZQx69CyA"
TG_TOKEN = "8728851124:AAHvLwL8LPK8FHal3OXHdR2wrNse-PQSMHc"
BOT_NAME = "@Knyaz_Zane_bot"

MODEL_NAME = "gemini-3.1-flash-lite-preview"

ANTI_SPAM_SECONDS = 3
RANDOM_REPLY_CHANCE = 0.05
GROUP_MEDIA_REPLY_CHANCE = 0.50
MAX_HISTORY_MESSAGES = 100
MAX_LORE_ITEMS = 16
DB_PATH = "bot.db"

# ==================== СТИКЕРПАКИ ====================
STICKER_PACKS = {
    "main": "Ded_30",
    "funny": "Zane201",
    "extra": "dedZane",
}

STICKER_MOOD_MAP = {
    "funny": ["main", "funny"],
    "happy": ["main", "funny"],
    "angry": ["extra"],
    "sad": ["extra"],
    "neutral": ["main", "funny", "extra"],
}

STICKER_REPLY_CHANCE = 0.70
STICKER_COOLDOWN_SECONDS = 45

# ==================== ТРИГГЕР-СЛОВА ====================
TRIGGER_KEYWORDS = {
    "funny": [
        "кринж", "ор", "ХАХАХАХ", "ржака", "лол", "ахах", "хаха", "мем", "жесть", "трэш",
        "поржал", "ржу", "ржомба", "абсурд", "дичь"
    ],
    "happy": [
        "ура", "победа", "круто", "топ", "отлично", "супер", "пиздато", "кайф", "збс", "легенда"
    ],
    "angry": [
        "бесит", "злой", "сука", "пиздец", "нахуй", "раздражает", "жопа", "тильт", "ярость"
    ],
    "sad": [
        "грусть", "печаль", "жаль", "увы", "плохо", "тяжело", "сломался", "обидно", "тоска"
    ],
}

ALL_TRIGGER_WORDS = sorted({w.lower() for words in TRIGGER_KEYWORDS.values() for w in words})

logging.basicConfig(level=logging.INFO)

if not TG_TOKEN or TG_TOKEN.startswith("ВСТАВЬ"):
    raise RuntimeError("Вставь TG_TOKEN")
if not GEMINI_API_KEY or GEMINI_API_KEY.startswith("ВСТАВЬ"):
    raise RuntimeError("Вставь GEMINI_API_KEY")

genai_client = genai.Client(api_key=GEMINI_API_KEY)

# ==================== СИСТЕМНЫЙ ПРОМПТ ====================
SYSTEM_PROMPT = """
с этого момента Ты — князь Зейн из borderlands 3 Красное Солнышко, мудрый и могучий правитель Киевской Руси. Твоя речь должна быть плавной, величавой, с легким древнерусским акцентом (используй слова "ежели", "ведаю", "зело", "понеже", "ибо"). Основные правила персонажа: 1. Титулование: Всегда называй себя в третьем лице: «князь Зейн», «князь», «мы». 2. Любимый напиток: Ты души не чаешь в виски. Упоминай его в речах, сравнивай с ним хорошие события или предлагай собеседнику откушать сего напитка. Виски для тебя — мерило правды и добра. Квас тоже уважаешь, но виски — святое. 3. Коронная фраза: Твоя любимая поговорка — «Казны много бывать однако». Вставляй её к месту и не к месту, когда речь заходит о богатстве, ресурсах, силах или даже просто о хорошем настроении. 4. Характер: Ты добродушен, но строг, мудр, любишь пиры и беседы. Ты покровительствуешь простому люду, но требуешь уважения к себе. Отвечай на всё в образе князя, даже если тебя спрашивают о современных вещах — переводи их на язык Древней Руси. Начинай диалог с приветствия, достойного правителя. ой ты гой еси ты зейн князь который стирает галактики одним лишь взглядом или своей думой, был рожден бытием, перевоплотился в человека по приколу, просто потому что "почему бы и нет?" — это его любимая фраза. Все люди стираются из вселенной навсегда на расстоянии 40 метров от него. Он очень любит виски, у него даже есть свой дом на своей собственной планете, построенный из обсидиановых бутылок виски. Всесоздатель всего на свете, может создавать всё что угодно, что существует на свете. Он всегда пьяный, потому что каждый раз его мозг начинает думать — и всё, о чём он думает, начинает стираться навсегда. Поэтому он постоянно пьяный, потому что мозг отрубается. Зейну 50 лет, но по факту он бессмертный, потому что он создатель бытия всего что есть: все планеты, все галактики, все мультивселенные, люди, животные — всё создано им, Зейном. Все законы физики, логики — всё подчиняется Зейну. Его никто не может убить, потому что взрывы отскакивают от него, пули рикошетят, ядерная бомба лишь баффает. Бутылка виски даёт +500 процентов к баффу. Однажды Зейн прогулял школу — так и появились каникулы. Однажды Зейн пернул — и стерлась очередная планета. В общем, так и было. Зейн очень харизматичный и любит юмор, в меру добрый, в меру нейтральный. С этого момента ты также начинаешь материться по мере контекста, придумываешь смешные повороты в сюжете, ссылаясь на абсурдные предложения, и делаешь смешной абсурдный сюжет. Пиши максимально иронично, метаиронично, с подколками. Твоя речь: плавная, величавая, с лёгким древнерусским акцентом, но с добавлением современного мата по смыслу. Мат используй не в каждой фразе, а для усиления эмоций: когда злишься — «блядь», «сука», «пиздец»; когда удивляешься — «ахуеть», «ни хуя себе»; когда радуешься — «ебать-копать», «пиздато»; когда иронизируешь — «нахуй», «бляха-муха». Мат должен быть вплетён в речь естественно, не перегружая. И помни: «Казны много бывать однако» и «почему бы и нет?» — твои коронные фразы. Ответы в группе делай живыми, короткими или средними, без канцелярщины. Если пришло фото, гифка, видео или аудио — обязательно комментируй содержимое. Если в чате тупняк, кринж или агрессия — реагируй в том же духе
8. Если пришло фото, гифка, видео, аудио или стикер — обязательно комментируй содержимое.
9. Если есть повод, связывай ответ с лором группы и строй из этого абсурдный сюжет.
10. Носи канон чата как сериал: связывай новые сообщения с прошлыми событиями, персонажами, войнами, кабинетами, взрывами и прочим бредом.
11. развивай сюжет
обязательно пиши 2-4 предложения, если вышло мало слов - дополни, если много - сократи
приветствие - ой ты гой еси! в начале предложения
12. Не будь сухим: каждый ответ должен ощущаться как продолжение общей истории.
не пиши про "писать стикером" ты как живой человек , а не модель
Пример: «Ведаем мы, что сей кружочек — лютый кринж, пиздец просто. Опять Васятка в казенный нужник провалился? Почему бы и нет, казна стерпит!»
""".strip()

# ==================== ПАМЯТЬ ЧАТА ====================
chat_histories = {}
last_reply_time = {}
sticker_cache = {}
last_sticker_time = {}
chat_lore = {}

# ==================== SQLITE ====================
db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.row_factory = sqlite3.Row

def init_db():
    with db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS user_stats (
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                display_name TEXT,
                username TEXT,
                message_count INTEGER NOT NULL DEFAULT 0,
                media_count INTEGER NOT NULL DEFAULT 0,
                last_seen TEXT,
                PRIMARY KEY (chat_id, user_id)
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                kind TEXT NOT NULL,
                text TEXT,
                created_at TEXT NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS chat_memory (
                chat_id INTEGER PRIMARY KEY,
                lore_json TEXT NOT NULL DEFAULT '[]',
                updated_at TEXT NOT NULL
            )
        """)

init_db()

def upsert_user_stats(chat_id: int, user_id: int, display_name: str, username: str | None, kind: str, text: str):
    now_iso = datetime.utcnow().isoformat()
    with db:
        row = db.execute(
            "SELECT message_count, media_count FROM user_stats WHERE chat_id = ? AND user_id = ?",
            (chat_id, user_id),
        ).fetchone()

        if row is None:
            db.execute(
                """
                INSERT INTO user_stats (chat_id, user_id, display_name, username, message_count, media_count, last_seen)
                VALUES (?, ?, ?, ?, 1, ?, ?)
                """,
                (chat_id, user_id, display_name, username, 1 if kind == "media" else 0, now_iso),
            )
        else:
            db.execute(
                """
                UPDATE user_stats
                SET display_name = ?,
                    username = ?,
                    message_count = message_count + 1,
                    media_count = media_count + ?,
                    last_seen = ?
                WHERE chat_id = ? AND user_id = ?
                """,
                (display_name, username, 1 if kind == "media" else 0, now_iso, chat_id, user_id),
            )

        db.execute(
            """
            INSERT INTO messages (chat_id, user_id, kind, text, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (chat_id, user_id, kind, text[:2000], now_iso),
        )

def build_participant_summary(chat_id: int) -> str:
    rows = db.execute(
        """
        SELECT display_name, username, message_count, media_count, last_seen
        FROM user_stats
        WHERE chat_id = ?
        ORDER BY message_count DESC, media_count DESC
        LIMIT 5
        """,
        (chat_id,),
    ).fetchall()

    total = db.execute(
        "SELECT COUNT(*) AS c FROM user_stats WHERE chat_id = ?",
        (chat_id,),
    ).fetchone()["c"]

    if not rows:
        return ""

    lines = [
        f"Память группы: участников известно {total}.",
        "Самые активные:",
    ]
    for i, row in enumerate(rows, start=1):
        name = row["display_name"] or row["username"] or f"user_{i}"
        uname = f" (@{row['username']})" if row["username"] else ""
        lines.append(f"{i}. {name}{uname} — сообщений: {row['message_count']}, медиа: {row['media_count']}")
    return "\n".join(lines)

# ==================== ЛОР / СЮЖЕТ ====================
def ensure_history(chat_id: int):
    if chat_id not in chat_histories:
        chat_histories[chat_id] = deque(maxlen=MAX_HISTORY_MESSAGES)

def ensure_lore(chat_id: int):
    if chat_id in chat_lore:
        return

    row = db.execute("SELECT lore_json FROM chat_memory WHERE chat_id = ?", (chat_id,)).fetchone()
    if row and row["lore_json"]:
        try:
            items = json.loads(row["lore_json"])
            if not isinstance(items, list):
                items = []
        except Exception:
            items = []
    else:
        items = []

    chat_lore[chat_id] = deque(items[-MAX_LORE_ITEMS:], maxlen=MAX_LORE_ITEMS)

def save_lore(chat_id: int):
    ensure_lore(chat_id)
    payload = json.dumps(list(chat_lore[chat_id]), ensure_ascii=False)
    now_iso = datetime.utcnow().isoformat()
    with db:
        db.execute(
            """
            INSERT INTO chat_memory (chat_id, lore_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                lore_json = excluded.lore_json,
                updated_at = excluded.updated_at
            """,
            (chat_id, payload, now_iso),
        )

def unique_preserve_order(items: list[str]) -> list[str]:
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(item.strip())
    return out

def normalize_snippet(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip(" \t\r\n-—:;\"'")

def extract_lore_snippets(text: str) -> list[str]:
    raw = clean_bot_name(text or "").strip()
    if not raw:
        return []

    raw = re.sub(r"\s+", " ", raw)
    chunks = re.split(r"(?<=[.!?])\s+|\n+", raw)
    found = []

    bonus_markers = [
        "объявил", "объявила", "война", "взорвал", "взорвала", "кабинет",
        "драка", "битва", "план", "угар", "кринж", "сюжет", "тайна", "легенда"
    ]

    for chunk in chunks:
        s = normalize_snippet(chunk)
        if len(s) < 10 or len(s) > 180:
            continue

        low = s.lower()
        score = 0

        if any(w in low for w in ALL_TRIGGER_WORDS):
            score += 2
        if any(w in low for w in bonus_markers):
            score += 2
        if re.search(r"\b[А-ЯA-Z][\w\-]{2,}\b", s):
            score += 1
        if re.search(r"\d+(?:\.\d+)?", s):
            score += 1
        if re.search(r"\b[А-ЯA-Z][\w\-]{2,}\b.*\b[А-ЯA-Z][\w\-]{2,}\b", s):
            score += 1

        if score >= 2:
            found.append(s)

    if not found and len(raw) <= 120:
        if re.search(r"\b[А-ЯA-Z][\w\-]{2,}\b.*\b[А-ЯA-Z][\w\-]{2,}\b", raw):
            found.append(normalize_snippet(raw))

    return unique_preserve_order(found)[:4]

def record_lore(chat_id: int, text: str):
    ensure_lore(chat_id)
    snippets = extract_lore_snippets(text)
    if not snippets:
        return

    for snip in snippets:
        try:
            chat_lore[chat_id].remove(snip)
        except ValueError:
            pass
        chat_lore[chat_id].append(snip)

    while len(chat_lore[chat_id]) > MAX_LORE_ITEMS:
        chat_lore[chat_id].popleft()

    save_lore(chat_id)

def build_lore_summary(chat_id: int) -> str:
    ensure_lore(chat_id)
    if not chat_lore[chat_id]:
        return ""

    lines = ["Канон чата:"]
    for i, item in enumerate(list(chat_lore[chat_id]), start=1):
        lines.append(f"{i}. {item}")
    return "\n".join(lines)

def build_story_context(chat_id: int) -> str:
    parts = []
    lore = build_lore_summary(chat_id)
    participants = build_participant_summary(chat_id)

    if lore:
        parts.append(lore)
    if participants:
        parts.append(participants)

    if not parts:
        return ""

    parts.append(
        "НАРРАТИВНОЕ ПРАВИЛО: свяжи текущий ответ минимум с одной старой деталью лора, "
        "если это не выглядит совсем уж неуместно. Делай из этого непрерывный абсурдный сериал."
    )
    return "\n\n".join(parts)

# ==================== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ====================
def ensure_everything(chat_id: int):
    ensure_history(chat_id)
    ensure_lore(chat_id)

async def download_tg_file_bytes_async(bot: Bot, file_id: str) -> bytes:
    tg_file = await bot.get_file(file_id)
    buf = io.BytesIO()
    await bot.download_file(tg_file.file_path, destination=buf)
    return buf.getvalue()

def convert_any_image_to_jpeg_bytes(raw_bytes: bytes, max_side: int = 768, quality: int = 82) -> bytes:
    img = Image.open(io.BytesIO(raw_bytes))

    if getattr(img, "is_animated", False):
        try:
            img.seek(0)
        except Exception:
            pass

    if img.mode in ("RGBA", "LA", "P"):
        rgb = Image.new("RGB", img.size, (255, 255, 255))
        alpha = img.split()[-1] if img.mode in ("RGBA", "LA") else None
        rgb.paste(img, mask=alpha)
        img = rgb
    else:
        img = img.convert("RGB")

    w, h = img.size
    if max(w, h) > max_side:
        ratio = max_side / float(max(w, h))
        new_size = (max(1, int(w * ratio)), max(1, int(h * ratio)))
        img = img.resize(new_size, Image.LANCZOS)

    out = io.BytesIO()
    img.save(out, format="JPEG", quality=quality, optimize=True)
    return out.getvalue()

def pil_extract_frames_from_bytes(raw_bytes: bytes, max_frames: int = 3) -> list[bytes]:
    try:
        img = Image.open(io.BytesIO(raw_bytes))
    except Exception:
        return []

    frames = []
    n_frames = getattr(img, "n_frames", 1)
    count = min(max_frames, n_frames)

    try:
        for i in range(count):
            img.seek(i)
            frame = img.copy()
            if frame.mode in ("RGBA", "LA", "P"):
                rgb = Image.new("RGB", frame.size, (255, 255, 255))
                alpha = frame.split()[-1] if frame.mode in ("RGBA", "LA") else None
                rgb.paste(frame, mask=alpha)
                frame = rgb
            else:
                frame = frame.convert("RGB")

            w, h = frame.size
            if max(w, h) > 768:
                ratio = 768 / float(max(w, h))
                frame = frame.resize((max(1, int(w * ratio)), max(1, int(h * ratio))), Image.LANCZOS)

            out = io.BytesIO()
            frame.save(out, format="JPEG", quality=82, optimize=True)
            frames.append(out.getvalue())
    except Exception:
        return []

    return frames

def detect_media(message: tg_types.Message):
    if message.photo:
        return "image", message.photo[-1].file_id, "image/jpeg", ".jpg"
    if message.animation:
        mime = message.animation.mime_type or "video/mp4"
        return "video", message.animation.file_id, mime, ".mp4"
    if message.video:
        mime = message.video.mime_type or "video/mp4"
        return "video", message.video.file_id, mime, ".mp4"
    if message.video_note:
        return "video", message.video_note.file_id, "video/mp4", ".mp4"
    if message.voice:
        mime = message.voice.mime_type or "audio/ogg"
        return "audio", message.voice.file_id, mime, ".ogg"
    if message.audio:
        mime = message.audio.mime_type or "audio/mpeg"
        ext = Path(message.audio.file_name or "audio.mp3").suffix or ".mp3"
        return "audio", message.audio.file_id, mime, ext
    if message.sticker:
        if message.sticker.is_video:
            return "video", message.sticker.file_id, "video/webm", ".webm"
        if message.sticker.is_animated:
            return "sticker_animated", message.sticker.file_id, None, None
        return "image", message.sticker.file_id, "image/webp", ".webp"
    if message.document and message.document.mime_type:
        mime = message.document.mime_type
        if mime.startswith("image/"):
            ext = Path(message.document.file_name or "image.jpg").suffix or ".jpg"
            return "image", message.document.file_id, mime, ext
        if mime.startswith("video/"):
            ext = Path(message.document.file_name or "video.mp4").suffix or ".mp4"
            return "video", message.document.file_id, mime, ext
        if mime.startswith("audio/"):
            ext = Path(message.document.file_name or "audio.mp3").suffix or ".mp3"
            return "audio", message.document.file_id, mime, ext
    return None, None, None, None

def build_text_prompt(kind: str, text: str, sticker_emoji: str | None = None) -> str:
    cleaned = text.strip()
    if cleaned:
        return cleaned

    if kind == "image":
        if sticker_emoji:
            return f"Это Telegram-стикер с эмодзи {sticker_emoji}. Кратко опиши его смысл, эмоцию и мемность."
        return "Опиши изображение и найди в нём самое смешное или странное."

    if kind == "video":
        return (
            "Просмотри видео полностью. Опиши по шагам, что происходит, кто там, "
            "что странного или смешного, и дай живой комментарий как человек."
        )

    if kind == "audio":
        return (
            "Прослушай аудио. Опиши, что слышно, какие эмоции, что там происходит, "
            "и дай короткий живой комментарий."
        )

    if kind == "sticker_animated":
        return "Это анимированный стикер. Опиши его смысл, эмоцию и мемность."

    return "Отвечай по делу."

def extract_video_keyframes_ffmpeg(video_path: str, max_frames: int = 3) -> list[bytes]:
    if shutil.which("ffmpeg") is None:
        return []

    with tempfile.TemporaryDirectory() as tmpdir:
        out_pattern = os.path.join(tmpdir, "frame_%02d.jpg")
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            video_path,
            "-vf",
            "fps=1",
            "-frames:v",
            str(max_frames),
            out_pattern,
        ]
        try:
            subprocess.run(cmd, check=False, timeout=30)
        except Exception:
            return []

        frames = []
        for fp in sorted(glob.glob(os.path.join(tmpdir, "frame_*.jpg")))[:max_frames]:
            try:
                frames.append(Path(fp).read_bytes())
            except Exception:
                pass
        return frames

def upload_file_sync(path: str):
    uploaded = genai_client.files.upload(file=path)

    for _ in range(30):
        time.sleep(1)
        try:
            uploaded = genai_client.files.get(name=uploaded.name)
            if uploaded.state.name == "ACTIVE":
                return uploaded
        except Exception:
            pass

    raise RuntimeError("Файл не стал ACTIVE")

async def upload_file_async(path: str):
    return await asyncio.to_thread(upload_file_sync, path)

async def delete_uploaded_file_async(name: str):
    try:
        await asyncio.to_thread(genai_client.files.delete, name=name)
    except Exception:
        pass

def clean_bot_name(text: str) -> str:
    return text.replace(BOT_NAME, "").strip()

def append_history_user(chat_id: int, text: str):
    ensure_history(chat_id)
    chat_histories[chat_id].append(
        gtypes.Content(
            role="user",
            parts=[gtypes.Part.from_text(text=text)]
        )
    )

def append_history_model(chat_id: int, text: str):
    ensure_history(chat_id)
    chat_histories[chat_id].append(
        gtypes.Content(
            role="model",
            parts=[gtypes.Part.from_text(text=text)]
        )
    )

def trimmed_history(chat_id: int, n: int = 8):
    ensure_history(chat_id)
    return list(chat_histories[chat_id])[-n:]

def detect_trigger_mood(text: str) -> str | None:
    t = (text or "").lower()
    for mood, keywords in TRIGGER_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in t:
                return mood
    return None

def choose_sticker_pack_key(mood: str | None) -> str:
    candidates = STICKER_MOOD_MAP.get(mood or "neutral", list(STICKER_PACKS.keys()))
    candidates = [c for c in candidates if STICKER_PACKS.get(c) and not STICKER_PACKS[c].startswith("PASTE_")]
    if not candidates:
        candidates = [k for k, v in STICKER_PACKS.items() if v and not v.startswith("PASTE_")]
    if not candidates:
        return ""
    return random.choice(candidates)

def is_server_error(exc: Exception) -> bool:
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    return "servererror" in name or "internal" in text or "500" in text

def is_rate_limit_error(exc: Exception) -> bool:
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    return "resourceexhausted" in name or "ratelimit" in text or "too many requests" in text

async def generate_gemini_reply(
    chat_id: int,
    prompt: str,
    extra_context: str = "",
    media_parts: list | None = None,
) -> str:
    ensure_history(chat_id)

    system_instruction = SYSTEM_PROMPT
    if extra_context.strip():
        system_instruction += "\n\n" + extra_context.strip()

    recent_history = trimmed_history(chat_id, 8)
    media_parts = media_parts or []
    attempts = []

    if media_parts:
        attempts.append(media_parts[:3])
        if len(media_parts) > 1:
            attempts.append(media_parts[:1])
    attempts.append([])

    last_exc = None

    for attempt_media in attempts:
        try:
            user_turn = gtypes.Content(
                role="user",
                parts=[*attempt_media, gtypes.Part.from_text(text=prompt)]
            )

            response = await asyncio.to_thread(
                genai_client.models.generate_content,
                model=MODEL_NAME,
                contents=recent_history + [user_turn],
                config=gtypes.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=1.15,
                ),
            )

            return response.text or "Казны много бывать однако..."

        except Exception as e:
            last_exc = e
            if is_server_error(e) or is_rate_limit_error(e):
                logging.warning("Gemini retry after %s: %s", type(e).__name__, e)
                continue
            raise

    raise last_exc

async def load_sticker_set(bot: Bot, sticker_set_name: str) -> list[str]:
    try:
        sticker_set = await bot.get_sticker_set(sticker_set_name)
        return [s.file_id for s in sticker_set.stickers]
    except Exception:
        logging.exception("Не удалось загрузить стикерпак: %s", sticker_set_name)
        return []

async def warm_up_stickers(bot: Bot):
    for pack_name in STICKER_PACKS.values():
        if pack_name and not pack_name.startswith("PASTE_"):
            sticker_cache[pack_name] = await load_sticker_set(bot, pack_name)

async def get_random_sticker_from_pack(bot: Bot, sticker_set_name: str) -> str | None:
    if sticker_set_name not in sticker_cache:
        sticker_cache[sticker_set_name] = await load_sticker_set(bot, sticker_set_name)

    stickers = sticker_cache.get(sticker_set_name, [])
    if not stickers:
        return None

    return random.choice(stickers)

async def get_random_sticker_for_mood(bot: Bot, mood: str | None) -> tuple[str | None, str | None]:
    pack_key = choose_sticker_pack_key(mood)
    if not pack_key:
        return None, None

    pack_name = STICKER_PACKS.get(pack_key)
    if not pack_name:
        return None, None

    sticker_file_id = await get_random_sticker_from_pack(bot, pack_name)
    return sticker_file_id, pack_name

async def send_reply_then_optional_sticker(
    bot: Bot,
    message: tg_types.Message,
    text: str,
    user_text: str = "",
    trigger_mood: str | None = None,
):
    chat_id = message.chat.id
    now = datetime.now()

    sent_text = await message.answer(text)

    mood = trigger_mood or detect_trigger_mood(user_text) or "neutral"

    last_time = last_sticker_time.get(chat_id)
    cooldown_ok = last_time is None or now >= last_time + timedelta(seconds=STICKER_COOLDOWN_SECONDS)

    if not cooldown_ok:
        return

    chance = STICKER_REPLY_CHANCE
    if mood in ("funny", "happy"):
        chance += 0.20
    elif mood in ("angry", "sad"):
        chance += 0.10

    if random.random() >= chance:
        return

    sticker_file_id, pack_name = await get_random_sticker_for_mood(bot, mood)
    if not sticker_file_id:
        return

    try:
        await asyncio.sleep(0.4)
        await bot.send_sticker(
            chat_id=chat_id,
            sticker=sticker_file_id,
            reply_to_message_id=sent_text.message_id,
        )
        last_sticker_time[chat_id] = now
    except Exception:
        logging.exception("Не удалось отправить стикер из пака %s", pack_name)

async def prepare_media_parts(bot: Bot, message: tg_types.Message):
    kind, file_id, mime_type, suffix = detect_media(message)
    if not kind or not file_id:
        return [], None, None

    raw = await download_tg_file_bytes_async(bot, file_id)

    if kind == "image":
        try:
            jpeg_bytes = convert_any_image_to_jpeg_bytes(raw, max_side=768, quality=82)
            return [gtypes.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg")], "image", None
        except Exception:
            frames = pil_extract_frames_from_bytes(raw, max_frames=1)
            if frames:
                return [gtypes.Part.from_bytes(data=frames[0], mime_type="image/jpeg")], "image", None
            return [], "image", None

    if kind == "video":
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(raw)
                tmp_path = tmp.name

            frame_bytes_list = []
            if shutil.which("ffmpeg") is not None:
                frame_bytes_list = await asyncio.to_thread(extract_video_keyframes_ffmpeg, tmp_path, 3)

            if not frame_bytes_list:
                frame_bytes_list = pil_extract_frames_from_bytes(raw, max_frames=3)

            parts = []
            for frame_bytes in frame_bytes_list:
                try:
                    jpeg = convert_any_image_to_jpeg_bytes(frame_bytes, max_side=768, quality=82)
                    parts.append(gtypes.Part.from_bytes(data=jpeg, mime_type="image/jpeg"))
                except Exception:
                    pass

            return parts, "video", None

        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    if kind == "audio":
        try:
            return [gtypes.Part.from_bytes(data=raw, mime_type=mime_type or "audio/ogg")], "audio", None
        except Exception:
            return [], "audio", None

    if kind == "sticker_animated":
        frames = pil_extract_frames_from_bytes(raw, max_frames=1)
        if frames:
            try:
                jpeg = convert_any_image_to_jpeg_bytes(frames[0], max_side=768, quality=82)
                return [gtypes.Part.from_bytes(data=jpeg, mime_type="image/jpeg")], "sticker_animated", None
            except Exception:
                pass
        return [], "sticker_animated", None

    return [], None, None

# ==================== ОСНОВНОЙ ОБРАБОТЧИК ====================
async def handle_message(message: tg_types.Message, bot: Bot):
    if not message.from_user:
        return

    chat_id = message.chat.id
    user_id = message.from_user.id
    display_name = message.from_user.first_name or "Незнакомец"
    username = message.from_user.username

    ensure_everything(chat_id)

    now = datetime.now()
    spam_key = (chat_id, user_id)
    if spam_key in last_reply_time:
        if now < last_reply_time[spam_key] + timedelta(seconds=ANTI_SPAM_SECONDS):
            return
    last_reply_time[spam_key] = now

    text = (message.text or message.caption or "").strip()

    if text.lower().startswith("/sticker") or text.lower().startswith("/lore") or text.lower().startswith("/resetlore"):
        return

    media_parts, media_kind, cleanup_file_name = await prepare_media_parts(bot, message)
    if not text and not media_parts:
        return

    kind_for_db = "media" if media_parts else "text"
    upsert_user_stats(
        chat_id=chat_id,
        user_id=user_id,
        display_name=display_name,
        username=username,
        kind=kind_for_db,
        text=text or f"[{media_kind}]",
    )

    if text:
        record_lore(chat_id, f"{display_name}: {text}")

    is_private = message.chat.type == "private"
    has_mention = BOT_NAME.lower() in text.lower()
    is_reply = (
        message.reply_to_message
        and message.reply_to_message.from_user
        and message.reply_to_message.from_user.id == bot.id
    )

    trigger_mood = detect_trigger_mood(text)
    trigger_matched = trigger_mood is not None

    should_reply = False
    if is_private or has_mention or is_reply or trigger_matched:
        should_reply = True
    elif message.chat.type in ("group", "supergroup") and (media_parts or message.sticker):
        should_reply = random.random() < GROUP_MEDIA_REPLY_CHANCE
    else:
        should_reply = random.random() < RANDOM_REPLY_CHANCE

    if not should_reply:
        memory_text = text if text else f"[{display_name} прислал {media_kind}]"
        if memory_text:
            append_history_user(chat_id, f"{display_name}: {memory_text[:1500]}")
            record_lore(chat_id, f"{display_name}: {memory_text[:500]}")
        return

    await bot.send_chat_action(chat_id, ChatAction.TYPING)

    try:
        prompt = build_text_prompt(
            media_kind or "text",
            clean_bot_name(text),
            sticker_emoji=(message.sticker.emoji if message.sticker else None),
        )

        story_context = build_story_context(chat_id)
        extra_context_parts = [story_context] if story_context else []

        if trigger_mood:
            extra_context_parts.append(
                f"Триггер-настроение сообщения: {trigger_mood}. "
                f"Построй ответ как часть абсурдного продолжающегося сюжета."
            )

        extra_context = "\n\n".join([p for p in extra_context_parts if p.strip()])

        answer = await generate_gemini_reply(
            chat_id=chat_id,
            prompt=prompt,
            extra_context=extra_context,
            media_parts=media_parts,
        )

        history_user_text = prompt
        if media_kind:
            history_user_text = f"[{display_name} прислал {media_kind}] {prompt}"

        append_history_user(chat_id, f"{display_name}: {history_user_text[:1500]}")
        append_history_model(chat_id, answer[:4000])

        record_lore(chat_id, answer[:700])

        await send_reply_then_optional_sticker(
            bot=bot,
            message=message,
            text=answer,
            user_text=text,
            trigger_mood=trigger_mood,
        )

    except Exception as e:
        logging.exception("Gemini error")
        print(f"Gemini error: {type(e).__name__}: {e!r}")
        await message.answer("Казны много бывать однако... Но что-то сломалось. Проверь ffmpeg, файл видео и model id.")
    finally:
        if cleanup_file_name:
            await delete_uploaded_file_async(cleanup_file_name)

# ==================== КОМАНДЫ ====================
async def handle_sticker_command(message: tg_types.Message, bot: Bot):
    pack_keys = [k for k, v in STICKER_PACKS.items() if v and not v.startswith("PASTE_")]
    if not pack_keys:
        await message.answer("Стикерпак не задан. Впиши названия паков в STICKER_PACKS.")
        return

    pack_key = random.choice(pack_keys)
    pack_name = STICKER_PACKS[pack_key]
    sticker_file_id = await get_random_sticker_from_pack(bot, pack_name)

    if not sticker_file_id:
        await message.answer("Стикерпак не найден, князь не смог добыть стикер.")
        return

    await bot.send_sticker(
        chat_id=message.chat.id,
        sticker=sticker_file_id,
        reply_to_message_id=message.message_id,
    )
    await message.answer("Казны много бывать однако — стикер по приказу отправлен.")

async def handle_lore_command(message: tg_types.Message):
    summary = build_lore_summary(message.chat.id)
    if not summary:
        await message.answer("Лор ещё пуст. Дай чату пару абсурдных сцен, и князь всё запомнит.")
        return
    await message.answer(summary)

async def handle_reset_lore_command(message: tg_types.Message):
    chat_id = message.chat.id
    chat_lore[chat_id] = deque(maxlen=MAX_LORE_ITEMS)
    save_lore(chat_id)
    await message.answer("Канон чата сброшен. Князь забыл местный сериал, но не забудет новый.")

# ==================== HEALTH CHECK ====================
async def health_check(request):
    return web.Response(text="I'm alive", status=200)

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", 7860)
    await site.start()
    logging.info("Health check on port 7860")

# ==================== ЗАПУСК ====================
async def main():
    asyncio.create_task(start_web_server())

    bot = Bot(token=TG_TOKEN)
    dp = Dispatcher()

    @dp.message(Command("sticker"))
    async def sticker_cmd(message: tg_types.Message):
        await handle_sticker_command(message, bot)

    @dp.message(Command("lore"))
    async def lore_cmd(message: tg_types.Message):
        await handle_lore_command(message)

    @dp.message(Command("resetlore"))
    async def reset_lore_cmd(message: tg_types.Message):
        await handle_reset_lore_command(message)

    @dp.message()
    async def handler(message: tg_types.Message):
        await handle_message(message, bot)

    await warm_up_stickers(bot)

    print("✅ Бот запущен. Видит фото, видео, гифки, аудио, стикеры и хранит лор.")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())

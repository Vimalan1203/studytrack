"""Central settings. Imported first so the .env file is loaded before anything reads os.getenv."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# override=False so a real shell environment variable always beats the .env file.
# utf-8-sig tolerates the byte-order mark that Windows editors add to a saved .env.
load_dotenv(PROJECT_ROOT / ".env", override=False, encoding="utf-8-sig")

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{PROJECT_ROOT / 'studytrack.db'}")

# "mock" (default) runs fully offline. "real" calls Google Gemini.
AI_MODE = os.getenv("AI_MODE", "mock").strip().lower()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_CHAT_MODEL = os.getenv("GEMINI_CHAT_MODEL", "gemini-flash-latest").strip()
GEMINI_EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001").strip()
GEMINI_TIMEOUT_SECONDS = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "20"))

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


def real_mode_enabled() -> bool:
    """Real mode needs both the opt-in flag and a key; otherwise we stay offline."""
    return AI_MODE == "real" and bool(GEMINI_API_KEY)

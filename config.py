"""
config.py — Loads and validates all environment variables via python-dotenv.
"""

import os
import logging
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


def _require(key: str) -> str:
    """Return env var value or raise if missing."""
    val = os.getenv(key)
    if not val:
        raise EnvironmentError(f"Required environment variable '{key}' is not set.")
    return val


def _optional(key: str, default: str = "") -> str:
    return os.getenv(key, default)


# ── Database ────────────────────────────────────────────────────────────────
DATABASE_URL: str = _require("DATABASE_URL")
# e.g. postgresql+psycopg2://user:pass@localhost:5432/newsbot

# ── OpenAI ──────────────────────────────────────────────────────────────────
OPENAI_API_KEY: str = _require("OPENAI_API_KEY")
OPENAI_EMBEDDING_MODEL: str = _optional("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
OPENAI_CHAT_MODEL: str = _optional("OPENAI_CHAT_MODEL", "gpt-4o")

# ── Telegram ─────────────────────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN: str = _require("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHANNEL_ID: str = _require("TELEGRAM_CHANNEL_ID")
# Channel ID format: @channelusername  or  -100xxxxxxxxxx

# ── Scheduler ────────────────────────────────────────────────────────────────
PIPELINE_INTERVAL_MINUTES: int = int(_optional("PIPELINE_INTERVAL_MINUTES", "20"))

# ── Clustering thresholds ────────────────────────────────────────────────────
CLUSTERING_SIMILARITY_THRESHOLD: float = float(
    _optional("CLUSTERING_SIMILARITY_THRESHOLD", "0.82")
)
CLUSTERING_MIN_SOURCES: int = int(_optional("CLUSTERING_MIN_SOURCES", "3"))

# ── Logging ──────────────────────────────────────────────────────────────────
LOG_LEVEL: str = _optional("LOG_LEVEL", "INFO")

logger.info("Configuration loaded successfully.")

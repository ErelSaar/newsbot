"""
publisher.py — Publishes editorial results to a Telegram channel.

Message format:
  **Headline**

  Body text…

  📌 מקורות: Source1, Source2, Source3

Deduplication: checks PublishedStory table before sending.
Uses python-telegram-bot v20 (async).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Optional

from telegram import Bot
from telegram.constants import ParseMode
from telegram.error import TelegramError

import config
from database import PublishedStory, StoryCluster, get_db
from editorial import EditorialResult

logger = logging.getLogger(__name__)

# Telegram message length limit
_MAX_MESSAGE_LENGTH = 4096


def _format_message(result: EditorialResult) -> str:
    """Build the Telegram message string."""
    # Escape characters that have special meaning in Markdown V1
    # We use plain Markdown (not MarkdownV2) for simplicity
    headline = result.headline.strip()
    body = result.body.strip()
    sources_line = ", ".join(result.sources) if result.sources else "—"

    message = (
        f"*{headline}*\n\n"
        f"{body}\n\n"
        f"📌 מקורות: {sources_line}"
    )

    # Truncate if needed (rare, but safe)
    if len(message) > _MAX_MESSAGE_LENGTH:
        overhead = len(f"*{headline}*\n\n\n\n📌 מקורות: {sources_line}")
        allowed_body = _MAX_MESSAGE_LENGTH - overhead - 3  # 3 for "…"
        body = body[:allowed_body] + "…"
        message = (
            f"*{headline}*\n\n"
            f"{body}\n\n"
            f"📌 מקורות: {sources_line}"
        )

    return message


async def _send_message(bot: Bot, text: str) -> Optional[str]:
    """
    Send a message to the configured Telegram channel.
    Returns the message_id as a string, or None on failure.
    """
    try:
        msg = await bot.send_message(
            chat_id=config.TELEGRAM_CHANNEL_ID,
            text=text,
            parse_mode=ParseMode.MARKDOWN,
            disable_web_page_preview=True,
        )
        return str(msg.message_id)
    except TelegramError as exc:
        logger.error("Telegram send error: %s", exc)
        return None


async def publish_results_async(results: list[EditorialResult]) -> int:
    """
    Publish a list of EditorialResults to Telegram, skipping already-published clusters.
    Returns the number of messages successfully sent.
    """
    if not results:
        logger.info("No editorial results to publish.")
        return 0

    bot = Bot(token=config.TELEGRAM_BOT_TOKEN)
    sent_count = 0

    async with bot:
        for result in results:
            # Deduplication check
            with get_db() as session:
                already_published = (
                    session.query(PublishedStory)
                    .filter(PublishedStory.cluster_id == result.cluster_id)
                    .first()
                )
                if already_published:
                    logger.debug(
                        "Cluster #%d already published; skipping.", result.cluster_id
                    )
                    continue

            message_text = _format_message(result)
            message_id = await _send_message(bot, message_text)

            if message_id is None:
                logger.error(
                    "Failed to publish cluster #%d to Telegram.", result.cluster_id
                )
                continue

            # Persist publication record
            with get_db() as session:
                # Re-check inside transaction to prevent race
                already = (
                    session.query(PublishedStory)
                    .filter(PublishedStory.cluster_id == result.cluster_id)
                    .first()
                )
                if already:
                    continue

                record = PublishedStory(
                    cluster_id=result.cluster_id,
                    telegram_message_id=message_id,
                    published_at=datetime.utcnow(),
                    headline=result.headline,
                )
                session.add(record)

            sent_count += 1
            logger.info(
                "Published cluster #%d → Telegram msg %s | %s",
                result.cluster_id,
                message_id,
                result.headline[:60],
            )

    logger.info("Publishing complete. Sent %d messages.", sent_count)
    return sent_count


def publish_results(results: list[EditorialResult]) -> int:
    """
    Synchronous wrapper around publish_results_async.
    Safe to call from APScheduler's synchronous job context.
    """
    return asyncio.run(publish_results_async(results))

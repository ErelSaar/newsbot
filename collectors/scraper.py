"""
collectors/scraper.py — Orchestrates all collectors, stores new articles to DB.

Flow:
  1. Iterate over ALL_COLLECTORS
  2. Call collector.fetch_entries()
  3. For each entry, check hash uniqueness
  4. Insert new articles; skip duplicates silently
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

from sqlalchemy.exc import IntegrityError

from collectors.sources import ALL_COLLECTORS
from database import Article, get_db

logger = logging.getLogger(__name__)


def run_collection() -> int:
    """
    Fetch all RSS feeds and persist new articles.
    Returns the total number of new articles inserted.
    """
    total_new = 0

    for collector in ALL_COLLECTORS:
        try:
            entries = collector.fetch_entries()
        except Exception as exc:
            logger.error("Collector %s raised unexpectedly: %s", collector.source_name, exc)
            continue

        new_count = _persist_entries(entries)
        total_new += new_count
        logger.info(
            "Source %-15s → %d fetched, %d new",
            collector.source_name,
            len(entries),
            new_count,
        )

    logger.info("Collection complete. Total new articles: %d", total_new)
    return total_new


def _persist_entries(entries: list[dict]) -> int:
    """Insert articles that do not yet exist in the DB. Returns insert count."""
    new_count = 0

    with get_db() as session:
        for entry in entries:
            # Fast duplicate check using the hash index
            exists = (
                session.query(Article.id)
                .filter(Article.hash == entry["hash"])
                .first()
            )
            if exists:
                continue

            article = Article(
                hash=entry["hash"],
                title=entry["title"],
                summary=entry.get("summary", ""),
                url=entry["url"],
                source_name=entry["source_name"],
                source_language=entry["source_language"],
                published_at=entry.get("published_at"),
                ingested_at=datetime.utcnow(),
                is_filtered=False,
            )
            session.add(article)

            # Flush each article individually so IntegrityError is article-scoped
            try:
                session.flush()
                new_count += 1
            except IntegrityError:
                session.rollback()
                logger.debug("Duplicate hash skipped (race condition): %s", entry["hash"])

    return new_count

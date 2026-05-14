"""
collectors/base.py — Abstract base class for RSS feed collectors.
"""

from __future__ import annotations

import hashlib
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional

import feedparser

logger = logging.getLogger(__name__)


class BaseCollector(ABC):
    """
    Abstract RSS collector.  Subclasses must supply ``feed_url``,
    ``source_name`` and ``source_language``.
    """

    feed_url: str
    source_name: str
    source_language: str = "he"  # ISO 639-1

    # How many characters of the summary to keep in the DB
    SUMMARY_MAX_LEN: int = 2000

    # feedparser request timeout (seconds)
    REQUEST_TIMEOUT: int = 15

    def fetch_entries(self) -> list[dict]:
        """
        Download and parse the RSS feed.
        Returns a list of normalised article dicts ready for storage.
        """
        logger.debug("Fetching feed: %s (%s)", self.source_name, self.feed_url)
        try:
            feed = feedparser.parse(
                self.feed_url,
                request_headers={"User-Agent": "NewsBot/1.0 (+https://github.com/newsbot)"},
            )
        except Exception as exc:
            logger.error("feedparser error for %s: %s", self.source_name, exc)
            return []

        if feed.bozo and feed.bozo_exception:
            # bozo flag = malformed XML — log but continue; many real feeds are bozo
            logger.warning(
                "Bozo feed (%s): %s", self.source_name, feed.bozo_exception
            )

        entries = []
        for entry in feed.entries:
            normalised = self._normalise_entry(entry)
            if normalised:
                entries.append(normalised)

        logger.info("Fetched %d entries from %s", len(entries), self.source_name)
        return entries

    # ── private helpers ──────────────────────────────────────────────────────

    def _normalise_entry(self, entry) -> Optional[dict]:
        title: str = self._extract_text(getattr(entry, "title", None))
        if not title:
            return None

        url: str = getattr(entry, "link", "") or ""
        summary: str = self._extract_text(
            getattr(entry, "summary", None) or getattr(entry, "description", None)
        )
        summary = summary[: self.SUMMARY_MAX_LEN]

        published_at: Optional[datetime] = self._parse_date(entry)

        article_hash = self._make_hash(title, self.source_name)

        return {
            "hash": article_hash,
            "title": title,
            "summary": summary,
            "url": url,
            "source_name": self.source_name,
            "source_language": self.source_language,
            "published_at": published_at,
        }

    @staticmethod
    def _extract_text(value) -> str:
        """Return plain string from feedparser value (may be dict or string)."""
        if value is None:
            return ""
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, dict):
            return (value.get("value") or "").strip()
        return str(value).strip()

    @staticmethod
    def _parse_date(entry) -> Optional[datetime]:
        """Try published_parsed then updated_parsed; return None on failure."""
        for attr in ("published_parsed", "updated_parsed"):
            struct = getattr(entry, attr, None)
            if struct:
                try:
                    return datetime(*struct[:6])
                except Exception:
                    pass
        return None

    @staticmethod
    def _make_hash(title: str, source_name: str) -> str:
        """SHA-256 of title + source_name, hex-encoded (64 chars)."""
        raw = f"{title}||{source_name}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

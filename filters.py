"""
filters.py — Marks articles matching security-alert keywords as filtered.

These alerts (rocket launches, missile warnings, Home Front Command messages)
are real-time operational alerts — not news stories — and should not be
clustered or published as editorial content.

The filter operates on article title + summary combined.
"""

from __future__ import annotations

import logging
import re
from typing import Sequence

from database import Article, get_db

logger = logging.getLogger(__name__)


# ── Keyword lists ─────────────────────────────────────────────────────────────

# Hebrew security-alert keywords / phrases
_HE_PATTERNS: list[str] = [
    r"צבע אדום",                        # Red Alert (missile alert system name)
    r"היכנסו למרחב המוגן",             # Enter the protected space
    r"היכנסו למרחב מוגן",              # Enter protected space (variant)
    r"האירוע הסתיים",                   # The incident has ended
    r"כוחות פיקוד העורף",              # Home Front Command forces
    r"פיקוד העורף",                     # Home Front Command
    r"ירי רקטות",                       # Rocket fire
    r"ירי טילים",                       # Missile fire
    r"אזעקה",                           # Siren / alert
    r"התרעה בזמן אמת",                 # Real-time warning
    r"כניסה למרחב מוגן",               # Entry into protected space
    r"עדכון ביטחוני דחוף",             # Urgent security update
    r"ירי נ\.מ\.",                      # Anti-aircraft fire
    r"חדירת כטב\"ם",                   # UAV incursion
    r"חדירת כלי טיס עוין",            # Hostile aircraft incursion
    r"נפילות",                          # Impacts / rocket landings
    r"פיצוץ",                           # Explosion
]

# English security-alert keywords / phrases
_EN_PATTERNS: list[str] = [
    r"\bred alert\b",
    r"\bmissile alert\b",
    r"\brocket alert\b",
    r"\bhome front command\b",
    r"\benter (?:the )?protected space\b",
    r"\bincident (?:has )?ended\b",
    r"\bevacuate\b",
    r"\btake shelter\b",
    r"\bincoming rockets?\b",
    r"\bincoming missiles?\b",
    r"\bair[\s-]raid (?:siren|warning|alert)\b",
    r"\bcode red\b",
    r"\burgent security (?:alert|warning|update)\b",
    r"\buav incursion\b",
    r"\bdrone incursion\b",
    r"\banti[\s-]aircraft\b",
]

_COMPILED: list[re.Pattern] = [
    re.compile(p, re.IGNORECASE | re.UNICODE)
    for p in _HE_PATTERNS + _EN_PATTERNS
]


# ── Public API ────────────────────────────────────────────────────────────────

def is_security_alert(title: str, summary: str = "") -> bool:
    """
    Return True if the article text matches any security-alert pattern.
    """
    text = f"{title} {summary}"
    for pattern in _COMPILED:
        if pattern.search(text):
            return True
    return False


def run_filter() -> int:
    """
    Query all unfiltered articles, apply keyword filter, persist changes.
    Returns the number of articles newly marked as filtered.
    """
    marked = 0

    with get_db() as session:
        # Only process articles not yet evaluated
        candidates: Sequence[Article] = (
            session.query(Article)
            .filter(Article.is_filtered == False)  # noqa: E712
            .all()
        )

        for article in candidates:
            if is_security_alert(article.title, article.summary or ""):
                article.is_filtered = True
                marked += 1
                logger.debug(
                    "Filtered security alert: [%s] %s",
                    article.source_name,
                    article.title[:80],
                )

    logger.info("Filter pass complete. Marked %d articles as security alerts.", marked)
    return marked

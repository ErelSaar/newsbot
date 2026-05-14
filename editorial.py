"""
editorial.py — Generates final Hebrew news articles from story clusters using GPT-4o.

Output per cluster:
  - headline  : concise Hebrew headline
  - body      : 3–5 sentence news summary in Hebrew
  - sources   : list of source names that contributed

Tone guidelines by category:
  security/military → formal, concise, factual
  political         → neutral, dry, factual
  economy/tech      → clear, informative
  culture/sports    → lighter, accessible
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

from openai import OpenAI

import config
from database import Article, ArticleCluster, StoryCluster, get_db

logger = logging.getLogger(__name__)

_openai_client = OpenAI(api_key=config.OPENAI_API_KEY)


# ── Data classes ──────────────────────────────────────────────────────────────

@dataclass
class EditorialResult:
    cluster_id: int
    headline: str
    body: str
    sources: list[str] = field(default_factory=list)
    category: str = "general"


# ── Tone/style prompts by category ────────────────────────────────────────────

_TONE_INSTRUCTIONS: dict[str, str] = {
    "security": (
        "כתוב בסגנון רשמי, קצר ועניני. "
        "הצג עובדות בלבד ללא פרשנות, בלי ספקולציות. "
        "השתמש בשפה ישירה ומדויקת."
    ),
    "political": (
        "כתוב בסגנון נייטרלי ויבש. "
        "הצג את כל הצדדים באיזון ובלי לנקוט עמדה. "
        "הישאר קרוב לעובדות המדווחות."
    ),
    "economy": (
        "כתוב בבהירות ובאינפורמטיביות. "
        "הסבר מונחים כלכליים בפשטות. "
        "הדגש נתונים ומספרים רלוונטיים."
    ),
    "tech": (
        "כתוב בבהירות ובאינפורמטיביות. "
        "הסבר מונחים טכנולוגיים בפשטות ללא ז'רגון מיותר. "
        "הדגש את המשמעות המעשית לציבור."
    ),
    "culture": (
        "כתוב בסגנון נגיש וקליל יחסית. "
        "אפשר קצת חיות בשפה, תוך שמירה על דיוק עובדתי."
    ),
    "sports": (
        "כתוב בסגנון נגיש וקליל יחסית. "
        "הדגש תוצאות ועובדות בצורה ישירה ומרתקת."
    ),
    "general": (
        "כתוב בסגנון עיתונאי ברור ותמציתי. "
        "הצג עובדות בלבד ללא פרשנות אישית."
    ),
}

_SYSTEM_PROMPT = (
    "אתה עורך חדשות ישראלי מקצועי. "
    "תפקידך לכתוב כתבות חדשות בעברית מבוססות על מגוון מקורות. "
    "הסגנון שלך: עדכוני ביטחוני ואזורי בזמן אמת, מבוסס הצלבת מקורות ישראליים ובינלאומיים. "
    "ללא פרשנות – רק עובדות, בקצרה ולעניין. "
    "אל תמציא מידע שאינו מופיע במקורות שסופקו."
)


def _build_user_prompt(articles: list[Article], category: str) -> str:
    tone = _TONE_INSTRUCTIONS.get(category, _TONE_INSTRUCTIONS["general"])

    article_blocks: list[str] = []
    for i, art in enumerate(articles, 1):
        block = (
            f"מקור {i}: {art.source_name}\n"
            f"כותרת: {art.title}\n"
            f"תקציר: {art.summary or '(אין תקציר)'}"
        )
        article_blocks.append(block)

    articles_text = "\n\n".join(article_blocks)

    return (
        f"להלן {len(articles)} דיווחים על אותה אירוע מיקורות שונים:\n\n"
        f"{articles_text}\n\n"
        f"הוראות סגנון: {tone}\n\n"
        "בבקשה כתוב כתבה עיתונאית בעברית לערוץ טלגרם:\n"
        "1. כותרת (שורה ראשונה, מודגשת, ללא סימנים מיוחדים, עד 12 מילים)\n"
        "2. שורה ריקה\n"
        "3. גוף הכתבה: 3 עד 5 משפטים עובדתיים קצרים.\n\n"
        "פורמט התגובה:\n"
        "HEADLINE: <הכותרת כאן>\n"
        "BODY: <גוף הכתבה כאן>"
    )


def _parse_response(raw: str) -> tuple[str, str]:
    """Extract headline and body from the GPT response."""
    headline = ""
    body = ""

    # Try structured parsing first
    headline_match = re.search(r"HEADLINE:\s*(.+)", raw, re.IGNORECASE)
    body_match = re.search(r"BODY:\s*([\s\S]+)", raw, re.IGNORECASE)

    if headline_match:
        headline = headline_match.group(1).strip()
    if body_match:
        body = body_match.group(1).strip()

    # Fallback: first non-empty line = headline, rest = body
    if not headline or not body:
        lines = [ln.strip() for ln in raw.strip().splitlines() if ln.strip()]
        if lines:
            headline = headline or lines[0]
            body = body or " ".join(lines[1:])

    return headline, body


# ── Main pipeline step ────────────────────────────────────────────────────────

def run_editorial() -> list[EditorialResult]:
    """
    For each unpublished cluster, generate a Hebrew article.
    Returns a list of EditorialResult objects ready for publishing.
    """
    results: list[EditorialResult] = []

    with get_db() as session:
        # Clusters that have not been published yet
        unpublished: list[StoryCluster] = (
            session.query(StoryCluster)
            .filter(~StoryCluster.published.has())
            .all()
        )

        logger.info("Editorial: %d unpublished clusters to process.", len(unpublished))

        for cluster in unpublished:
            result = _generate_article(cluster, session)
            if result:
                results.append(result)

    return results


def _generate_article(
    cluster: StoryCluster, session
) -> Optional[EditorialResult]:
    """Generate editorial content for a single cluster."""
    # Fetch member articles
    article_ids = [link.article_id for link in cluster.article_links]
    articles: list[Article] = (
        session.query(Article)
        .filter(Article.id.in_(article_ids))
        .all()
    )

    if not articles:
        logger.warning("Cluster #%d has no articles; skipping.", cluster.id)
        return None

    category = cluster.category or "general"
    source_names = list({a.source_name for a in articles})

    user_prompt = _build_user_prompt(articles, category)

    try:
        response = _openai_client.chat.completions.create(
            model=config.OPENAI_CHAT_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=600,
        )
        raw_text = response.choices[0].message.content or ""
    except Exception as exc:
        logger.error("GPT-4o error for cluster #%d: %s", cluster.id, exc)
        return None

    headline, body = _parse_response(raw_text)

    if not headline or not body:
        logger.warning(
            "Could not parse GPT response for cluster #%d. Raw: %s",
            cluster.id,
            raw_text[:200],
        )
        return None

    logger.info(
        "Generated article for cluster #%d [%s]: %s",
        cluster.id,
        category,
        headline[:60],
    )

    return EditorialResult(
        cluster_id=cluster.id,
        headline=headline,
        body=body,
        sources=source_names,
        category=category,
    )

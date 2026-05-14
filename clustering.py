"""
clustering.py — Embeds articles with OpenAI text-embedding-3-small and groups
                articles covering the same story into StoryClusters.

Algorithm:
  1. Fetch all non-filtered articles that have no embedding yet → embed them.
  2. Fetch all non-filtered, unassigned articles with embeddings.
  3. Compute pairwise cosine similarity.
  4. Use a greedy single-linkage merge: if any existing cluster centroid is
     within threshold of an article, add the article to that cluster;
     otherwise start a new candidate cluster.
  5. Persist clusters that have ≥ MIN_SOURCES distinct source_name values.
"""

from __future__ import annotations

import json
import logging
import math
import time
from typing import Optional

import numpy as np
from openai import OpenAI

import config
from database import Article, ArticleCluster, StoryCluster, get_db

logger = logging.getLogger(__name__)

_openai_client = OpenAI(api_key=config.OPENAI_API_KEY)

# ── Category keyword map ──────────────────────────────────────────────────────
# Used to derive a category label without calling the LLM.

_CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "security": [
        "צבאי", "ביטחון", "צה\"ל", "מלחמה", "לוחמה", "טיל", "רקטה", "גדה",
        "עזה", "חיזבאללה", "חמאס", "מחבל", "פיגוע", "כוחות", "תקיפה",
        "military", "war", "attack", "strike", "idf", "soldier", "troops",
        "missile", "rocket", "hamas", "hezbollah", "terror", "combat",
    ],
    "political": [
        "ממשלה", "כנסת", "שר", "בחירות", "קואליציה", "אופוזיציה", "חוק",
        "פוליטי", "נשיא", "ראש ממשלה",
        "government", "parliament", "minister", "election", "coalition",
        "opposition", "law", "policy", "president", "prime minister",
    ],
    "economy": [
        "כלכלה", "שקל", "אינפלציה", "תקציב", "בנק", "שוק ההון", "מניות",
        "economy", "inflation", "budget", "bank", "stock", "market", "gdp",
        "finance", "trade",
    ],
    "tech": [
        "טכנולוגיה", "הייטק", "סטארטאפ", "בינה מלאכותית", "AI", "ענן",
        "technology", "tech", "startup", "artificial intelligence", "cloud",
        "software", "cyber", "cybersecurity",
    ],
    "culture": [
        "תרבות", "סרט", "מוזיקה", "אמנות", "תיאטרון", "ספר",
        "culture", "film", "music", "art", "theater", "book",
    ],
    "sports": [
        "ספורט", "כדורגל", "כדורסל", "אולימפיאדה", "מונדיאל",
        "sport", "football", "soccer", "basketball", "olympic", "world cup",
    ],
}


def detect_category(title: str, summary: str = "") -> str:
    """Return the best-matching category label or 'general'."""
    text = f"{title} {summary}".lower()
    scores: dict[str, int] = {}
    for cat, keywords in _CATEGORY_KEYWORDS.items():
        scores[cat] = sum(1 for kw in keywords if kw.lower() in text)
    best = max(scores, key=lambda c: scores[c])
    return best if scores[best] > 0 else "general"


# ── Embedding helpers ─────────────────────────────────────────────────────────

def _embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Call OpenAI Embeddings API in batches of 100.
    Returns a list of embedding vectors (one per input text).
    """
    all_embeddings: list[list[float]] = []
    batch_size = 100

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        # Retry once on transient error
        for attempt in range(2):
            try:
                response = _openai_client.embeddings.create(
                    model=config.OPENAI_EMBEDDING_MODEL,
                    input=batch,
                )
                all_embeddings.extend([d.embedding for d in response.data])
                break
            except Exception as exc:
                if attempt == 0:
                    logger.warning("Embedding API error (retrying): %s", exc)
                    time.sleep(2)
                else:
                    logger.error("Embedding API failed after retry: %s", exc)
                    raise

    return all_embeddings


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity between two 1-D numpy arrays."""
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


# ── Main pipeline step ────────────────────────────────────────────────────────

def run_clustering() -> int:
    """
    Embed new articles and create/update StoryClusters.
    Returns the number of new clusters created this run.
    """
    _embed_pending_articles()
    new_clusters = _cluster_articles()
    logger.info("Clustering complete. New clusters created: %d", new_clusters)
    return new_clusters


def _embed_pending_articles() -> None:
    """Embed all articles that don't have an embedding yet."""
    with get_db() as session:
        pending: list[Article] = (
            session.query(Article)
            .filter(
                Article.is_filtered == False,  # noqa: E712
                Article.embedding_json == None,  # noqa: E711
            )
            .all()
        )

        if not pending:
            logger.debug("No articles pending embedding.")
            return

        logger.info("Embedding %d articles…", len(pending))

        texts = [f"{a.title}. {a.summary or ''}" for a in pending]
        try:
            embeddings = _embed_texts(texts)
        except Exception as exc:
            logger.error("Skipping embedding step due to API failure: %s", exc)
            return

        for article, vector in zip(pending, embeddings):
            article.embedding_json = json.dumps(vector)
            # Also detect category at embedding time
            if not article.category:
                article.category = detect_category(article.title, article.summary or "")


def _load_vector(article: Article) -> Optional[np.ndarray]:
    if not article.embedding_json:
        return None
    return np.array(json.loads(article.embedding_json), dtype=np.float32)


def _cluster_articles() -> int:
    """
    Greedy clustering of embedded, unassigned articles.
    Returns count of new StoryClusters persisted.
    """
    with get_db() as session:
        # Articles with embeddings not yet assigned to any cluster
        assigned_ids: set[int] = {
            row[0]
            for row in session.query(ArticleCluster.article_id).all()
        }

        candidates: list[Article] = (
            session.query(Article)
            .filter(
                Article.is_filtered == False,  # noqa: E712
                Article.embedding_json != None,  # noqa: E711
            )
            .all()
        )

        unassigned = [a for a in candidates if a.id not in assigned_ids]

        if not unassigned:
            logger.debug("No unassigned embedded articles to cluster.")
            return 0

        logger.info("Clustering %d unassigned articles…", len(unassigned))

        # Load existing cluster centroids for possible merging
        existing_clusters: list[StoryCluster] = session.query(StoryCluster).all()
        cluster_centroids: dict[int, np.ndarray] = {}
        cluster_members: dict[int, list[int]] = {}  # cluster_id -> [article_ids]

        for sc in existing_clusters:
            if sc.centroid_json:
                cluster_centroids[sc.id] = np.array(
                    json.loads(sc.centroid_json), dtype=np.float32
                )
            # Load existing member article IDs
            member_ids = [
                link.article_id for link in sc.article_links
            ]
            cluster_members[sc.id] = member_ids

        # candidate_clusters: list of (member_articles, centroid_vector)
        # These are NEW clusters built from unassigned articles this run.
        candidate_clusters: list[tuple[list[Article], np.ndarray]] = []

        for article in unassigned:
            vec = _load_vector(article)
            if vec is None:
                continue

            # 1. Try to attach to an existing DB cluster
            best_existing_id: Optional[int] = None
            best_existing_sim = 0.0
            for cid, centroid in cluster_centroids.items():
                sim = _cosine_similarity(vec, centroid)
                if sim >= config.CLUSTERING_SIMILARITY_THRESHOLD and sim > best_existing_sim:
                    best_existing_sim = sim
                    best_existing_id = cid

            if best_existing_id is not None:
                # Attach article to existing cluster and update centroid
                link = ArticleCluster(
                    article_id=article.id,
                    cluster_id=best_existing_id,
                    similarity_score=best_existing_sim,
                )
                session.add(link)
                cluster_members[best_existing_id].append(article.id)
                # Recompute centroid as running mean
                n = len(cluster_members[best_existing_id])
                cluster_centroids[best_existing_id] = (
                    cluster_centroids[best_existing_id] * (n - 1) + vec
                ) / n
                continue

            # 2. Try to attach to a candidate cluster built this run
            best_cand_idx: Optional[int] = None
            best_cand_sim = 0.0
            for idx, (members, centroid) in enumerate(candidate_clusters):
                sim = _cosine_similarity(vec, centroid)
                if sim >= config.CLUSTERING_SIMILARITY_THRESHOLD and sim > best_cand_sim:
                    best_cand_sim = sim
                    best_cand_idx = idx

            if best_cand_idx is not None:
                members, centroid = candidate_clusters[best_cand_idx]
                members.append(article)
                n = len(members)
                new_centroid = (centroid * (n - 1) + vec) / n
                candidate_clusters[best_cand_idx] = (members, new_centroid)
            else:
                # Start a new candidate cluster
                candidate_clusters.append(([article], vec.copy()))

        # Persist candidate clusters that meet the minimum source requirement
        new_cluster_count = 0
        for members, centroid in candidate_clusters:
            distinct_sources = {a.source_name for a in members}
            if len(distinct_sources) < config.CLUSTERING_MIN_SOURCES:
                logger.debug(
                    "Candidate cluster with %d articles / %d sources skipped (below min %d).",
                    len(members),
                    len(distinct_sources),
                    config.CLUSTERING_MIN_SOURCES,
                )
                continue

            # Pick category from the plurality of member categories
            categories = [a.category for a in members if a.category]
            category = max(set(categories), key=categories.count) if categories else "general"

            story_cluster = StoryCluster(
                representative_title=members[0].title,
                category=category,
                centroid_json=json.dumps(centroid.tolist()),
            )
            session.add(story_cluster)
            session.flush()  # get story_cluster.id

            for article in members:
                link = ArticleCluster(
                    article_id=article.id,
                    cluster_id=story_cluster.id,
                )
                session.add(link)

            new_cluster_count += 1
            logger.info(
                "Created cluster #%d [%s]: %d articles from %d sources",
                story_cluster.id,
                category,
                len(members),
                len(distinct_sources),
            )

    return new_cluster_count

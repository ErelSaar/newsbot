"""
database.py — SQLAlchemy models and PostgreSQL session management.

Tables:
  - articles         : raw ingested articles from RSS feeds
  - story_clusters   : groups of articles covering the same story
  - article_cluster  : many-to-many join between articles and clusters
  - published_stories: record of clusters already sent to Telegram
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from datetime import datetime
from typing import Generator

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker

import config

logger = logging.getLogger(__name__)


# ── Engine & Session factory ─────────────────────────────────────────────────

_is_sqlite = config.DATABASE_URL.startswith("sqlite")

engine = create_engine(
    config.DATABASE_URL,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
    pool_pre_ping=not _is_sqlite,
    **({} if _is_sqlite else {"pool_size": 5, "max_overflow": 10}),
    echo=False,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


# ── Base ─────────────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


# ── Models ───────────────────────────────────────────────────────────────────

class Article(Base):
    __tablename__ = "articles"

    id = Column(Integer, primary_key=True, index=True)
    hash = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(Text, nullable=False)
    summary = Column(Text, nullable=True)
    url = Column(Text, nullable=False)
    source_name = Column(String(128), nullable=False)
    source_language = Column(String(8), nullable=False, default="he")
    category = Column(String(64), nullable=True)
    published_at = Column(DateTime, nullable=True)
    ingested_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    is_filtered = Column(Boolean, nullable=False, default=False)
    embedding_json = Column(Text, nullable=True)  # JSON-serialised list[float]

    cluster_links = relationship("ArticleCluster", back_populates="article")

    def __repr__(self) -> str:
        return f"<Article id={self.id} source={self.source_name!r} title={self.title[:40]!r}>"


class StoryCluster(Base):
    __tablename__ = "story_clusters"

    id = Column(Integer, primary_key=True, index=True)
    representative_title = Column(Text, nullable=True)
    category = Column(String(64), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    centroid_json = Column(Text, nullable=True)  # JSON-serialised centroid vector

    article_links = relationship("ArticleCluster", back_populates="cluster")
    published = relationship("PublishedStory", back_populates="cluster", uselist=False)

    def __repr__(self) -> str:
        return f"<StoryCluster id={self.id} category={self.category!r}>"


class ArticleCluster(Base):
    """Many-to-many join table between Article and StoryCluster."""

    __tablename__ = "article_cluster"
    __table_args__ = (
        UniqueConstraint("article_id", "cluster_id", name="uq_article_cluster"),
    )

    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(Integer, ForeignKey("articles.id"), nullable=False, index=True)
    cluster_id = Column(Integer, ForeignKey("story_clusters.id"), nullable=False, index=True)
    similarity_score = Column(Float, nullable=True)

    article = relationship("Article", back_populates="cluster_links")
    cluster = relationship("StoryCluster", back_populates="article_links")


class PublishedStory(Base):
    __tablename__ = "published_stories"

    id = Column(Integer, primary_key=True, index=True)
    cluster_id = Column(
        Integer, ForeignKey("story_clusters.id"), unique=True, nullable=False, index=True
    )
    telegram_message_id = Column(String(64), nullable=True)
    published_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    headline = Column(Text, nullable=True)

    cluster = relationship("StoryCluster", back_populates="published")

    def __repr__(self) -> str:
        return f"<PublishedStory cluster_id={self.cluster_id}>"


# ── Helpers ──────────────────────────────────────────────────────────────────

@contextmanager
def get_db() -> Generator[Session, None, None]:
    """Provide a transactional database session."""
    session: Session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db() -> None:
    """Create all tables if they do not already exist."""
    logger.info("Initialising database schema…")
    Base.metadata.create_all(bind=engine)
    logger.info("Database schema ready.")

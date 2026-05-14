"""
main.py — Entry point for the NewsBot pipeline.

Starts APScheduler and runs the full pipeline every N minutes (default 20).

Pipeline steps:
  1. Collect   — fetch RSS feeds, store new articles
  2. Filter    — mark security-alert articles as filtered
  3. Cluster   — embed articles, group by story
  4. Editorial — generate Hebrew articles via GPT-4o
  5. Publish   — send to Telegram channel
"""

from __future__ import annotations

import logging
import signal
import sys
import time

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

import config
from database import init_db

# ── Logging setup ─────────────────────────────────────────────────────────────

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


# ── Pipeline ──────────────────────────────────────────────────────────────────


def run_pipeline() -> None:
    """Execute all pipeline stages sequentially with full error isolation."""
    logger.info("=" * 60)
    logger.info("Pipeline run started.")
    logger.info("=" * 60)

    # Stage 1: Collection
    try:
        from collectors.scraper import run_collection
        new_articles = run_collection()
        logger.info("Stage 1 — Collection: %d new articles", new_articles)
    except Exception as exc:
        logger.exception("Stage 1 (Collection) failed: %s", exc)

    # Stage 2: Filtering
    try:
        from filters import run_filter
        filtered = run_filter()
        logger.info("Stage 2 — Filter: %d articles marked as alerts", filtered)
    except Exception as exc:
        logger.exception("Stage 2 (Filter) failed: %s", exc)

    # Stage 3: Clustering
    try:
        from clustering import run_clustering
        new_clusters = run_clustering()
        logger.info("Stage 3 — Clustering: %d new clusters", new_clusters)
    except Exception as exc:
        logger.exception("Stage 3 (Clustering) failed: %s", exc)

    # Stage 4: Editorial
    try:
        from editorial import run_editorial
        results = run_editorial()
        logger.info("Stage 4 — Editorial: %d articles generated", len(results))
    except Exception as exc:
        logger.exception("Stage 4 (Editorial) failed: %s", exc)
        results = []

    # Stage 5: Publishing
    try:
        from publisher import publish_results
        sent = publish_results(results)
        logger.info("Stage 5 — Publishing: %d messages sent", sent)
    except Exception as exc:
        logger.exception("Stage 5 (Publishing) failed: %s", exc)

    logger.info("Pipeline run finished.")
    logger.info("=" * 60)


# ── Scheduler ─────────────────────────────────────────────────────────────────

def main() -> None:
    logger.info("NewsBot starting up…")
    logger.info(
        "Pipeline interval: %d minutes", config.PIPELINE_INTERVAL_MINUTES
    )

    # Ensure DB schema exists
    init_db()

    # Run once immediately on startup
    logger.info("Running initial pipeline pass…")
    run_pipeline()

    # Schedule recurring runs
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(
        run_pipeline,
        trigger=IntervalTrigger(minutes=config.PIPELINE_INTERVAL_MINUTES),
        id="newsbot_pipeline",
        name="NewsBot full pipeline",
        replace_existing=True,
        misfire_grace_time=60,  # seconds
    )
    scheduler.start()
    logger.info(
        "Scheduler started. Next run in %d minutes.", config.PIPELINE_INTERVAL_MINUTES
    )

    # Graceful shutdown on SIGTERM / SIGINT
    def _shutdown(signum, frame):
        logger.info("Shutdown signal received (%s). Stopping scheduler…", signum)
        scheduler.shutdown(wait=False)
        logger.info("NewsBot stopped.")
        sys.exit(0)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    # Keep main thread alive
    try:
        while True:
            time.sleep(30)
    except (KeyboardInterrupt, SystemExit):
        _shutdown(None, None)


if __name__ == "__main__":
    main()

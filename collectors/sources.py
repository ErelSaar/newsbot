"""
collectors/sources.py — RSS feed definitions for all news sources.

Each collector class inherits from BaseCollector and only needs to declare
feed_url, source_name, and source_language.
"""

from __future__ import annotations

from collectors.base import BaseCollector


# ── Israeli sources (Hebrew) ──────────────────────────────────────────────────

class YnetCollector(BaseCollector):
    feed_url = "https://www.ynet.co.il/Integration/StoryRss2.xml"
    source_name = "Ynet"
    source_language = "he"


class HaaretzCollector(BaseCollector):
    feed_url = "https://www.haaretz.co.il/cmlink/1.1615829"
    source_name = "Haaretz"
    source_language = "he"


class WallaCollector(BaseCollector):
    feed_url = "https://rss.walla.co.il/feed/1"
    source_name = "Walla"
    source_language = "he"


class N12Collector(BaseCollector):
    feed_url = "https://www.mako.co.il/rss/31750a2610f26110VgnVCM1000005201000aRCRD.xml"
    source_name = "N12"
    source_language = "he"


class KanCollector(BaseCollector):
    feed_url = "https://www.kan.org.il/rss/news/"
    source_name = "Kan"
    source_language = "he"


class IsraelHayomCollector(BaseCollector):
    feed_url = "https://www.israelhayom.co.il/rss.xml"
    source_name = "Israel Hayom"
    source_language = "he"


class MaarivCollector(BaseCollector):
    feed_url = "https://www.maariv.co.il/rss/rss.aspx?cat=1"
    source_name = "Maariv"
    source_language = "he"


class CalcalistCollector(BaseCollector):
    feed_url = "https://www.calcalist.co.il/rss.xml"
    source_name = "Calcalist"
    source_language = "he"


class GeekTimeCollector(BaseCollector):
    feed_url = "https://www.geektime.co.il/feed/"
    source_name = "Geektime"
    source_language = "he"


class Sport5Collector(BaseCollector):
    feed_url = "https://www.sport5.co.il/rss.aspx"
    source_name = "Sport5"
    source_language = "he"


# ── Gulf / Middle East sources ────────────────────────────────────────────────

# Saudi Arabia
class ArabNewsCollector(BaseCollector):
    feed_url = "https://www.arabnews.com/rss.xml"
    source_name = "Arab News"
    source_language = "en"


class SaudiGazetteCollector(BaseCollector):
    feed_url = "https://saudigazette.com.sa/rss"
    source_name = "Saudi Gazette"
    source_language = "en"


class AlRiyadhCollector(BaseCollector):
    feed_url = "https://www.alriyadh.com/rss/rss.xml"
    source_name = "Al Riyadh"
    source_language = "ar"


class OkazCollector(BaseCollector):
    feed_url = "https://www.okaz.com.sa/rss/rss.xml"
    source_name = "Okaz"
    source_language = "ar"


# UAE / Dubai
class GulfNewsCollector(BaseCollector):
    feed_url = "https://gulfnews.com/rss/news"
    source_name = "Gulf News"
    source_language = "en"


class KhaleejTimesCollector(BaseCollector):
    feed_url = "https://www.khaleejtimes.com/rss"
    source_name = "Khaleej Times"
    source_language = "en"


class TheNationalCollector(BaseCollector):
    feed_url = "https://www.thenationalnews.com/rss"
    source_name = "The National"
    source_language = "en"


# Bahrain
class GulfDailyNewsCollector(BaseCollector):
    feed_url = "https://www.gdnonline.com/rss/"
    source_name = "Gulf Daily News"
    source_language = "en"


class AlAyamCollector(BaseCollector):
    feed_url = "https://www.alayam.com/rss"
    source_name = "Al Ayam"
    source_language = "ar"


# Pan-Arab
class AlArabiyaCollector(BaseCollector):
    feed_url = "https://www.alarabiya.net/tools/rss"
    source_name = "Al Arabiya"
    source_language = "ar"


class AsharqAlAwsatCollector(BaseCollector):
    feed_url = "https://english.aawsat.com/rss"
    source_name = "Asharq Al-Awsat"
    source_language = "en"


# ── International sources (English) ──────────────────────────────────────────

class BBCCollector(BaseCollector):
    feed_url = "https://feeds.bbci.co.uk/news/world/middle_east/rss.xml"
    source_name = "BBC"
    source_language = "en"


class ReutersCollector(BaseCollector):
    feed_url = "https://feeds.reuters.com/reuters/topNews"
    source_name = "Reuters"
    source_language = "en"


class APCollector(BaseCollector):
    feed_url = "https://feeds.apnews.com/rss/apf-topnews"
    source_name = "AP"
    source_language = "en"


class AlJazeeraCollector(BaseCollector):
    feed_url = "https://www.aljazeera.com/xml/rss/all.xml"
    source_name = "Al Jazeera"
    source_language = "en"


# ── Registry of all active collectors ────────────────────────────────────────

ALL_COLLECTORS: list[BaseCollector] = [
    # Israeli (Hebrew)
    YnetCollector(),
    HaaretzCollector(),
    WallaCollector(),
    N12Collector(),
    KanCollector(),
    IsraelHayomCollector(),
    MaarivCollector(),
    CalcalistCollector(),
    GeekTimeCollector(),
    Sport5Collector(),
    # Saudi Arabia
    ArabNewsCollector(),
    SaudiGazetteCollector(),
    AlRiyadhCollector(),
    OkazCollector(),
    # UAE / Dubai
    GulfNewsCollector(),
    KhaleejTimesCollector(),
    TheNationalCollector(),
    # Bahrain
    GulfDailyNewsCollector(),
    AlAyamCollector(),
    # Pan-Arab
    AlArabiyaCollector(),
    AsharqAlAwsatCollector(),
    # International
    BBCCollector(),
    ReutersCollector(),
    APCollector(),
    AlJazeeraCollector(),
]

# NewsBot — מערכת איסוף ופרסום חדשות אוטומטית

> מערכת Python לאיסוף חדשות מ-RSS, סינון, קלאסטרינג סמנטי ופרסום אוטומטי בטלגרם.

---

## תוכן עניינים / Table of Contents

- [עברית — הוראות הגדרה](#עברית--הוראות-הגדרה)
- [English — Setup Instructions](#english--setup-instructions)
- [Architecture](#architecture)
- [File Reference](#file-reference)

---

## עברית — הוראות הגדרה

### דרישות מקדימות

- Python 3.11 ומעלה
- PostgreSQL 14 ומעלה (מותקן ופועל)
- מפתח API של OpenAI (עם גישה ל-`text-embedding-3-small` ו-`gpt-4o`)
- בוט טלגרם (נוצר דרך [@BotFather](https://t.me/botfather)) עם הרשאות פרסום בערוץ

### שלב 1 — שיבוט ויצירת סביבה וירטואלית

```bash
git clone <repository-url> newsbot
cd newsbot

python3.11 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows
```

### שלב 2 — התקנת תלויות

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### שלב 3 — הגדרת קובץ סביבה

```bash
cp .env.example .env
```

ערוך את `.env` ומלא את הערכים הבאים:

| משתנה | תיאור |
|-------|-------|
| `DATABASE_URL` | כתובת חיבור PostgreSQL מלאה |
| `OPENAI_API_KEY` | מפתח API של OpenAI |
| `TELEGRAM_BOT_TOKEN` | טוקן הבוט מ-BotFather |
| `TELEGRAM_CHANNEL_ID` | מזהה ערוץ הטלגרם (`@channelusername` או `-100xxxxxxx`) |

### שלב 4 — יצירת מסד הנתונים

```bash
# יצירת מסד הנתונים ב-PostgreSQL
psql -U postgres -c "CREATE DATABASE newsbot;"
psql -U postgres -c "CREATE USER newsbot WITH PASSWORD 'yourpassword';"
psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE newsbot TO newsbot;"
```

הטבלאות נוצרות אוטומטית בהפעלה ראשונה.

### שלב 5 — הפעלה

```bash
python main.py
```

הבוט יפעיל מעבר ראשוני מיידי ולאחר מכן כל 20 דקות (ניתן לשנות ב-`PIPELINE_INTERVAL_MINUTES`).

### עצירה

לחץ `Ctrl+C` או שלח `SIGTERM` לתהליך — הבוט יתכסה בצורה מסודרת.

### לוגים

הלוגים מופיעים ב-stdout בפורמט:
```
2026-01-15 10:30:00  INFO      main  Pipeline run started.
```

לשינוי רמת הלוג, עדכן `LOG_LEVEL=DEBUG` בקובץ `.env`.

---

## English — Setup Instructions

### Prerequisites

- Python 3.11+
- PostgreSQL 14+ (installed and running)
- OpenAI API key (with access to `text-embedding-3-small` and `gpt-4o`)
- Telegram Bot token (created via [@BotFather](https://t.me/botfather)) with posting rights to a channel

### Step 1 — Clone and create virtual environment

```bash
git clone <repository-url> newsbot
cd newsbot

python3.11 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows
```

### Step 2 — Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### Step 3 — Configure environment

```bash
cp .env.example .env
```

Edit `.env` and fill in:

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | Full PostgreSQL connection URL |
| `OPENAI_API_KEY` | Your OpenAI API key |
| `TELEGRAM_BOT_TOKEN` | Bot token from BotFather |
| `TELEGRAM_CHANNEL_ID` | Channel identifier (`@channelusername` or `-100xxxxxxx`) |

### Step 4 — Create the database

```bash
psql -U postgres -c "CREATE DATABASE newsbot;"
psql -U postgres -c "CREATE USER newsbot WITH PASSWORD 'yourpassword';"
psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE newsbot TO newsbot;"
```

Tables are created automatically on first run.

### Step 5 — Run

```bash
python main.py
```

The bot runs an immediate first pass, then every 20 minutes (configurable via `PIPELINE_INTERVAL_MINUTES`).

### Stopping

Press `Ctrl+C` or send `SIGTERM` — the bot shuts down gracefully.

---

## Architecture

```
RSS Feeds (9 sources)
        │
        ▼
  collectors/scraper.py   — fetches feeds, deduplicates via SHA-256 hash, stores to DB
        │
        ▼
  filters.py              — marks security-alert articles (rocket/missile alerts) as filtered
        │
        ▼
  clustering.py           — embeds articles (text-embedding-3-small), groups by cosine
                            similarity ≥ 0.82; requires ≥ 3 distinct sources
        │
        ▼
  editorial.py            — sends cluster to GPT-4o, generates Hebrew headline + body
        │
        ▼
  publisher.py            — sends to Telegram channel, records to published_stories table
```

Pipeline runs every 20 minutes via APScheduler.

### Database tables

| Table | Purpose |
|-------|---------|
| `articles` | Raw RSS entries with embeddings and filter flags |
| `story_clusters` | Groups of related articles with centroid vector |
| `article_cluster` | Many-to-many join between articles and clusters |
| `published_stories` | Tracks which clusters have been sent to Telegram |

### News sources

| Source | Language |
|--------|----------|
| Ynet | Hebrew |
| Haaretz | Hebrew |
| Walla | Hebrew |
| N12 | Hebrew |
| Kan | Hebrew |
| BBC | English |
| Reuters | English |
| AP | English |
| Al Jazeera | English |

---

## File Reference

```
newsbot/
├── main.py                  Entry point, APScheduler setup
├── config.py                Environment variable loader
├── database.py              SQLAlchemy models + session management
├── filters.py               Security-alert keyword filter
├── clustering.py            OpenAI embeddings + cosine similarity clustering
├── editorial.py             GPT-4o Hebrew article generation
├── publisher.py             Telegram publisher with deduplication
├── collectors/
│   ├── __init__.py
│   ├── base.py              Abstract RSS collector base class
│   ├── sources.py           Concrete collector classes + ALL_COLLECTORS registry
│   └── scraper.py           Orchestrates all collectors, persists to DB
├── .env.example             Template for environment variables
├── requirements.txt         Python dependencies
└── README.md                This file
```

---

## Notes

- The bot adds the Telegram bot to the channel as an **administrator** with "Post Messages" permission.
- For private channels, use the numeric ID format: `-100xxxxxxxxxx`.
- All times stored in UTC.
- Embeddings are stored as JSON arrays in the `articles` table. For large deployments consider using `pgvector`.
- The clustering algorithm is greedy single-linkage. For higher accuracy at scale, consider HDBSCAN.

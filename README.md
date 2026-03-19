# JobScout Uganda 🇺🇬

> **One platform for all Uganda job listings.** Jobs aggregated from BrighterMonday, ReliefWeb, UN Jobs, New Vision, and more.

---

## Overview

JobScout is a full-stack job aggregation platform for East Africa. It automatically scrapes jobs from multiple sources every few hours and presents them in a clean, searchable interface.

### Features
- 🔍 **Smart search & filtering** — by keyword, company, location, country, job type
- 📌 **Save jobs** — bookmark jobs for later
- 📋 **Application tracker** — track every job you apply for
- ⚡ **Live job aggregation** — background scraper keeps listings fresh
- 🔐 **JWT authentication** — secure login with auto-refresh tokens
- 🏥 **Health endpoint** — deep checks for DB & Redis connectivity

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | Next.js 16, React 19, Tailwind CSS 4 |
| **Backend** | Python 3.9, Flask, Flask-SQLAlchemy |
| **Database** | PostgreSQL (production), SQLite (development) |
| **Auth** | Flask-JWT-Extended |
| **Task Queue** | Celery + Redis (optional) |
| **Scraper** | `requests`, `feedparser`, `BeautifulSoup`, `playwright` |

---

## Quick Start

### Prerequisites
- Python 3.9+
- Node.js 18+
- PostgreSQL (for production)

### Backend
```bash
cd backend
python -m venv myenv
myenv\Scripts\activate      # Windows
pip install -r requirements.txt

# Copy and fill in .env
cp .env.example .env

# Run migrations
flask db upgrade

# Start the API
flask run
```

### Frontend
```bash
cd frontend
npm install
cp .env.example .env.local    # set NEXT_PUBLIC_API_URL
npm run dev
```

### Background Scraper
```bash
# Seed the database now (run once):
cd backend
python run_scraper_daemon.py --once

# Or run the continuous daemon (every 4 hours):
python run_scraper_daemon.py --interval 4
```

On Windows, double-click **`start_scraper.bat`** in the project root.

---

## Project Structure

```
jobscout/
├── backend/                  # Flask API
│   ├── app/
│   │   ├── models.py         # SQLAlchemy models
│   │   ├── routes/           # API blueprints
│   │   ├── scrapers/         # Job source scrapers
│   │   └── tasks/            # Background worker logic
│   ├── migrations/           # Alembic migrations
│   ├── tests/                # Pytest test suite
│   ├── run_scraper_daemon.py # Standalone background scraper
│   └── requirements.txt
├── frontend/                 # Next.js app
│   └── src/
│       ├── app/              # Pages (App Router)
│       ├── components/       # UI components
│       └── lib/              # API client & auth
├── start_scraper.bat         # Windows dev launcher
├── docker-compose.yml        # Production deployment
└── DEPLOYMENT.md             # Full deployment guide
```

---

## Deployment

See **[DEPLOYMENT.md](./DEPLOYMENT.md)** for full production setup, including Docker Compose, environment variables, and systemd service configuration.

---

## License

MIT

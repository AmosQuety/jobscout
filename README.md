# JobScout 🇺🇬

> **Every job in Uganda and East Africa, in one place.** JobScout gathers openings from
> UN agencies, NGOs, job boards and company career pages, so job seekers search once,
> get email alerts, and track their applications.

## Features

- 🔍 **Search that works**: every word must match, filters for country, town, job type,
  source, remote and "posted in the last N days", shareable URLs
- 🔔 **Job alerts**: save any search and get a daily or weekly email with new matches
  (one-click unsubscribe)
- 📌 **Saved jobs** with notes, and an **application tracker** (applied → interviewing →
  offer …) with notes per application
- 🔐 **Accounts**: JWT sign-in with silent refresh, password reset by email, change
  password, delete account
- 🧹 **Clean data**: plain-text descriptions, normalised job types, country and remote
  detection, closing dates, spam filter and cross-board de-duplication
- 🌐 **Polite, legal sourcing**: official APIs and published feeds only, honest
  User-Agent, robots.txt respected ([docs/SOURCES.md](./docs/SOURCES.md))
- 🛠️ **Admin**: source health page, hide or feature listings
- 📱 Works on phones (responsive layout, mobile menu)

## Tech stack

| Layer | Technology |
|---|---|
| **Frontend** | Next.js 16, React 19, Tailwind CSS 4, TypeScript |
| **Backend** | Python 3.11+, Flask 3, SQLAlchemy 2, Alembic |
| **Database** | PostgreSQL (production), SQLite (development) |
| **Auth** | Flask-JWT-Extended, bcrypt, signed reset links |
| **Background work** | `run_scraper_daemon.py` (no Redis needed) or Celery + Redis |
| **Sources** | `requests`, `feedparser`, BeautifulSoup |

## Quick start (local)

### 1. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # defaults work for local use

flask --app run.py db upgrade     # create the database (SQLite by default)
flask --app run.py seed-jobs      # optional: sample jobs for trying the UI (never in production)
flask --app run.py run            # API on http://localhost:5000
```

Fetch real jobs (with network access):

```bash
flask --app run.py test-scraper            # dry run: what each source would add
flask --app run.py scrape-jobs             # fetch and save now
python run_scraper_daemon.py --once        # same, plus expiry and alert emails
python run_scraper_daemon.py               # keep running, every 4 hours
```

Make yourself an admin: `flask --app run.py create-admin --email you@example.com`.

Emails (password reset, alerts) are printed to the log until you set `MAIL_SERVER`.

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env.local        # NEXT_PUBLIC_API_URL=http://localhost:5000
npm run dev                       # http://localhost:3000
```

### Tests

```bash
cd backend && pytest              # 83 tests, coverage report
cd frontend && npm run lint && npm run build
```

## Project structure

```
jobscout/
├── backend/
│   ├── app/
│   │   ├── models.py           # User, Job, SavedJob, JobApplication, SavedSearch, JobFetchLog
│   │   ├── routes/             # auth, jobs, alerts, admin blueprints
│   │   ├── sources/            # ReliefWeb, RSS, Remotive, Greenhouse, Lever adapters
│   │   ├── services/           # ingest pipeline, search, alerts, email, tokens
│   │   └── tasks/              # optional Celery tasks
│   ├── migrations/             # Alembic migrations
│   ├── tests/                  # pytest suite (HTTP mocked, no network)
│   └── run_scraper_daemon.py   # background worker
├── frontend/src/
│   ├── app/                    # pages: jobs, job detail, saved, applications, alerts, account, admin…
│   ├── components/
│   └── lib/                    # API client, session, helpers
├── docs/SOURCES.md             # where jobs come from and how to add a source
├── docker-compose.yml
└── DEPLOYMENT.md
```

## API overview

All under `/api/v1`:

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/forgot-password`, `/auth/reset-password`; `GET/PUT/DELETE /auth/profile` |
| Jobs | `GET /jobs`, `/jobs/<id>`, `/jobs/<id>/similar`, `/jobs/facets`, `/jobs/sources`, `/jobs/stats` |
| Saved | `POST/PUT /jobs/<id>/save`, `DELETE /jobs/<id>/unsave`, `GET /jobs/saved`, `/jobs/saved/ids` |
| Applications | `POST /jobs/<id>/apply`, `GET /jobs/applications`, `PUT/DELETE /jobs/applications/<id>` |
| Alerts | `GET/POST /alerts`, `PUT/DELETE /alerts/<id>`, `POST /alerts/unsubscribe` |
| Admin | `GET /admin/scraper-health`, `/admin/overview`, `PATCH /admin/jobs/<id>` |

`GET /health` checks the database and Redis.

## Deployment

See **[DEPLOYMENT.md](./DEPLOYMENT.md)**.

## License

MIT

# Deploying JobScout

JobScout has three parts: the **API** (Flask), the **scraper** (fetches jobs, retires
expired ones, sends alert emails) and the **frontend** (Next.js). They share one
PostgreSQL database.

## What you need before going live

| Item | Why | Where |
|---|---|---|
| `SECRET_KEY`, `JWT_SECRET_KEY` | sessions and signed links; the app refuses to start without them in production | `python -c "import secrets; print(secrets.token_hex(32))"` |
| PostgreSQL | the database | any managed Postgres, or the `db` service in compose |
| SMTP account | password reset and job alerts | Brevo, Mailgun, Resend, Amazon SES, or a Gmail app password |
| `RELIEFWEB_APPNAME` | the biggest source of NGO/UN jobs | request at <https://apidoc.reliefweb.int/> |
| `CORS_ORIGINS`, `FRONTEND_URL` | the frontend's public URL | your domain |

Behind a reverse proxy (Render, nginx, Caddy …) set `PROXY_FIX_HOPS=1` so rate limits see
each visitor's IP rather than the proxy's.

Optional: Redis via `REDIS_URL` (shared rate limits across API workers), Sentry (`SENTRY_DSN`),
company boards (`GREENHOUSE_BOARDS`, `LEVER_COMPANIES`).

## Option A: Docker Compose (one server)

```bash
cp backend/.env.example backend/.env       # fill in: secrets, CORS_ORIGINS, FRONTEND_URL, MAIL_*
export POSTGRES_PASSWORD=$(python3 -c "import secrets; print(secrets.token_hex(16))")
export NEXT_PUBLIC_API_URL=https://api.yourdomain.com
export NEXT_PUBLIC_SITE_URL=https://yourdomain.com
docker compose up --build -d
docker compose exec backend flask create-admin --email you@yourdomain.com
```

The backend container applies migrations on start. The `scraper` service runs every
`SCRAPER_INTERVAL_HOURS` (default 4). Put a reverse proxy with HTTPS (Caddy, nginx +
Let's Encrypt) in front of ports 3000 and 5000. Postgres is only reachable from the
server itself.

## Option B: Managed platform (e.g. Render, Railway, Fly.io)

- **API** – web service, root `backend`, build `pip install -r requirements.txt`,
  start `flask --app run.py db upgrade && gunicorn --config gunicorn.conf.py run:app`.
  Set `FLASK_ENV=production` and the variables above. `DATABASE_URL` may be in the
  `postgres://` form. Small instances: set `WEB_CONCURRENCY=2`.
- **Scraper** – either a background worker running `python run_scraper_daemon.py`, or
  a cron job every 4 hours running `python run_scraper_daemon.py --once`. Same
  environment as the API.
- **Frontend** – root `frontend`, build `npm ci && npm run build`, start
  `node .next/standalone/server.js` (or deploy to Vercel/Netlify). Set
  `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_SITE_URL` **before** building.

Check pricing first: background workers and cron jobs are paid on some platforms.

## Upgrading an existing JobScout database

```bash
flask --app run.py db upgrade
```

This works whether the database was made with `flask db upgrade` or with the older
`flask init-db` / `db.create_all()`: the first migration only creates what is missing,
and the second adds the new columns, fills in each job's country from its source and
creates the alerts table.

## Day-to-day

```bash
flask --app run.py test-scraper              # check sources without saving
flask --app run.py scrape-jobs --source unjobs_ug
flask --app run.py send-alerts               # send due alerts now
python run_scraper_daemon.py --once --force  # one full cycle, ignoring rate limits
```

The Admin page shows each source's last run, counts and errors.

### Backups

`backend/scripts/backup_db.sh` keeps 14 days of compressed dumps. Add to cron:

```bash
0 2 * * * /path/to/jobscout/backend/scripts/backup_db.sh
```

Restore:

```bash
gunzip -c backup.sql.gz | docker compose exec -T db psql -U jobscout_user jobscout_db
```

### Rollback

1. Deploy the previous git tag.
2. If a migration ran, restore the latest backup (migrations are not rolled back
   automatically).

## Production checklist

- [ ] `FLASK_ENV=production`, strong `SECRET_KEY` and `JWT_SECRET_KEY`
- [ ] `CORS_ORIGINS` and `FRONTEND_URL` set to your real domain (HTTPS)
- [ ] `MAIL_*` set and a test reset email received
- [ ] `RELIEFWEB_APPNAME` approved and set; `flask test-scraper` shows jobs
- [ ] Scraper running (Admin page shows recent successful runs)
- [ ] `seed-jobs` **not** run (it refuses in production; sample jobs are made up)
- [ ] Backups scheduled
- [ ] Sentry (or another error monitor) receiving events

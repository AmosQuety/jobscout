# JobScout Uganda — Deployment Guide

This guide covers the steps required to deploy JobScout to a production environment.

## 1. Prerequisites
- Docker and Docker Compose installed
- A domain name (e.g., jobscout.ug)
- SSL Certificate (e.g., via Let's Encrypt)
- SMTP credentials for email (if optional email features enabled)

## 2. Environment Setup
1. Copy `.env.example` files:
   ```bash
   cp backend/.env.example backend/.env
   cp frontend/.env.example frontend/.env
   ```
2. Fill in the values in `backend/.env`. **CRITICAL**: Change `SECRET_KEY`, `JWT_SECRET_KEY`, and `POSTGRES_PASSWORD`.
3. Set `NEXT_PUBLIC_API_URL` in `frontend/.env` to your backend API URL (e.g., `https://api.jobscout.ug`).

## 3. Deployment Steps
1. Build and start containers:
   ```bash
   docker-compose up --build -d
   ```
2. Run database migrations:
   ```bash
   docker-compose exec backend flask db upgrade
   ```
3. Create the initial admin user:
   ```bash
   docker-compose exec backend flask create-admin
   ```
4. Seed initial data (optional but recommended for first launch):
   ```bash
   docker-compose exec backend flask seed-jobs
   ```

## 4. Maintenance & Backups
### Database Backups
A backup script is provided at `backend/scripts/backup_db.sh`. It is configured to keep 14 days of backups.
Add it to your cron:
```bash
0 2 * * * /path/to/jobscout/backend/scripts/backup_db.sh
```

### Scraping Schedule
Scrapers should be scheduled via Celery Beat (configured in `docker-compose.yml`) or via a manual cron job:
```bash
0 * * * * docker-compose exec -T backend flask scrape-jobs
```

## 5. Rollback Procedure
If a deployment fails:
1. Revert to the previous git tag/commit.
2. Re-run `docker-compose up --build -d`.
3. If database changes were made, you may need to restore from the latest backup:
   ```bash
   gunzip -c backup.sql.gz | docker-compose exec -T db psql -U jobscout_user jobscout_db
   ```

## 6. Production Checklist
- [ ] Debug mode is OFF.
- [ ] No hardcoded secrets in the codebase.
- [ ] CORS origins restricted to production domains.
- [ ] Security headers confirmed via `curl -I`.
- [ ] Monitoring (e.g., Sentry) is active.

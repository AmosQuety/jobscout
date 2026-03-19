# JobScout — Production Readiness Agent Prompt
# For use in: Cursor, VS Code (Cline / Continue / Copilot Agent / Aider)
# Paste the relevant phase block into the agent chat when ready to execute it.
# Complete each phase fully before starting the next. Commit after each phase.

---

# ═══════════════════════════════════════════════
# GLOBAL CONTEXT (paste this before every phase)
# ═══════════════════════════════════════════════

```
You are working on JobScout — an East Africa job aggregation platform.

Project layout:
  JobScout/
  ├── backend/          # Python 3.9 · Flask 3.0 · SQLAlchemy 2.0 · Celery 5.3
  │   ├── app/
  │   │   ├── __init__.py          # App factory (create_app)
  │   │   ├── models.py            # User, Job, SavedJob, JobApplication, JobFetchLog
  │   │   ├── extensions.py        # JWT, Limiter, Celery instances
  │   │   ├── routes/
  │   │   │   ├── auth.py          # /api/v1/auth/*
  │   │   │   └── jobs.py          # /api/v1/jobs/*
  │   │   ├── scrapers/
  │   │   │   └── uganda_scrapers.py   # All 13 source scrapers
  │   │   ├── tasks/
  │   │   │   └── job_worker.py    # Celery tasks
  │   │   └── utils/
  │   │       └── decorators.py
  │   ├── migrations/              # Alembic migrations
  │   ├── config.py                # DevelopmentConfig / ProductionConfig / TestingConfig
  │   ├── run.py                   # Flask dev server entrypoint
  │   ├── run_scraper_daemon.py    # Redis-free background scraper daemon
  │   └── requirements.txt
  └── frontend/         # Next.js 16.1.6 · React 19 · TypeScript · Tailwind CSS 4
      └── src/
          ├── app/
          │   ├── page.tsx         # Homepage
          │   ├── layout.tsx       # Root layout
          │   ├── jobs/            # Job listing page
          │   ├── login/           # Login page
          │   ├── register/        # Register page
          │   ├── saved/           # Saved jobs page
          │   └── applications/    # Applications page
          ├── components/
          │   ├── Navbar.tsx
          │   └── JobCard.tsx
          ├── lib/
          │   └── api.ts           # Axios instance with JWT interceptors
          └── types/               # TypeScript types

Rules for this session:
- Never use print() for errors — use logger.exception() or app.logger.error()
- Never store secrets in code — all secrets must come from environment variables
- Always use the existing db session (db.session) — never create new sessions
- Keep all existing API routes and their URL paths — do not break the frontend contract
- After every file change, confirm the change and explain what it does
- If you need to create a new file, state the full path before creating it
- Do not install any packages not already in requirements.txt unless the phase explicitly asks for it
```

---

# ═══════════════════════════════════════════════════════
# PHASE 1 — Critical Security & Foundation (Week 1–3)
# ═══════════════════════════════════════════════════════

```
## PHASE 1 GOAL
Fix all critical security gaps, remove the committed database, create the
deployment foundation. No new features. By the end of this phase the app
must be deployable to a Linux server with PostgreSQL.

## TASKS — complete in this exact order:

### 1.1 — Remove jobs.db from version control
- Add the following lines to backend/.gitignore (create the file if it doesn't exist):
    jobs.db
    instance/
    __pycache__/
    *.pyc
    .env
    .env.*
    !.env.example
- Run: git rm --cached backend/jobs.db backend/instance/ --ignore-unmatch
- Confirm the file is no longer tracked.

### 1.2 — Fix ProductionConfig secret enforcement
In backend/config.py:
- The BaseConfig class has hardcoded fallback values for SECRET_KEY and
  JWT_SECRET_KEY. These fallbacks must stay for development but must be
  ENFORCED at startup in production.
- In backend/app/__init__.py inside the create_app() function, after
  app.config.from_object(config_by_name[config_name]), add:
    if config_name == 'production':
        cfg = config_by_name['production']
        if hasattr(cfg, 'init_app'):
            cfg.init_app(app)
- Verify that ProductionConfig.init_app() raises ValueError if the dev
  defaults are still set.

### 1.3 — Fix CORS to never allow wildcard in production
In backend/config.py:
- Change the CORS_ORIGINS default from '*' to an empty string:
    CORS_ORIGINS = os.getenv('CORS_ORIGINS', '').split(',')
- In backend/app/__init__.py, wrap the CORS setup so that if origins is
  [''] or empty in production, raise a RuntimeError with the message:
  "CORS_ORIGINS must be set in production. Example: https://jobscout.ug"

### 1.4 — Fix view_count and application_count race conditions
In backend/app/models.py:
- Replace the increment_views() method on the Job model with an atomic
  SQL UPDATE using SQLAlchemy's update() construct:
    from sqlalchemy import update
    def increment_views(self):
        db.session.execute(
            update(Job).where(Job.id == self.id).values(view_count=Job.view_count + 1)
        )
        db.session.commit()
- Apply the same atomic pattern to application_count in jobs.py
  (currently does job.application_count += 1).

### 1.5 — Replace traceback.print_exc() with structured logging
In backend/app/routes/jobs.py and backend/app/routes/auth.py:
- Find every occurrence of traceback.print_exc() and import traceback
- Replace with: current_app.logger.exception('Unhandled error in <endpoint_name>')
- Remove the `import traceback` statements that are no longer needed.
- In jobs.py get_jobs() the bare except + traceback should become:
    except Exception:
        current_app.logger.exception('get_jobs failed')
        return jsonify({"error": "Failed to fetch jobs"}), 500

### 1.6 — Create .env.example
Create the file backend/.env.example with this exact content
(values are placeholders — never real secrets):

    # ── Flask ────────────────────────────────────────────────────
    FLASK_ENV=production

    # Generate with: python -c "import secrets; print(secrets.token_hex(32))"
    SECRET_KEY=your-secret-key-here-generate-a-new-one
    JWT_SECRET_KEY=your-jwt-secret-here-generate-a-new-one

    # ── Database ─────────────────────────────────────────────────
    # PostgreSQL DSN (required in production)
    DATABASE_URL=postgresql://jobscout_user:password@localhost:5432/jobscout_db

    # ── Redis ─────────────────────────────────────────────────────
    REDIS_URL=redis://localhost:6379/0
    CELERY_BROKER_URL=redis://localhost:6379/0
    CELERY_RESULT_BACKEND=redis://localhost:6379/0

    # ── CORS ──────────────────────────────────────────────────────
    # Comma-separated list of allowed frontend origins (no trailing slash)
    CORS_ORIGINS=https://jobscout.ug,https://www.jobscout.ug

    # ── Monitoring ────────────────────────────────────────────────
    # Get a free DSN at sentry.io
    SENTRY_DSN=https://your-sentry-dsn@sentry.io/project-id

    # ── Job Sources ───────────────────────────────────────────────
    # Register free at: https://reliefweb.int/developers
    RELIEFWEB_APPNAME=jobscout-app

    # ── Admin ─────────────────────────────────────────────────────
    ADMIN_EMAIL=admin@jobscout.ug
    # Change this immediately after first login
    ADMIN_PASSWORD=change-me-immediately

Also create frontend/.env.example:

    # Full URL to the backend API (no trailing slash)
    NEXT_PUBLIC_API_URL=https://api.jobscout.ug

### 1.7 — Create Dockerfile for the backend
Create backend/Dockerfile:

    FROM python:3.11-slim

    WORKDIR /app

    # System dependencies
    RUN apt-get update && apt-get install -y \
        gcc libpq-dev curl \
        && rm -rf /var/lib/apt/lists/*

    # Install Python dependencies
    COPY requirements.txt .
    RUN pip install --no-cache-dir -r requirements.txt

    # Copy application code
    COPY . .

    # Create non-root user
    RUN useradd --create-home appuser && chown -R appuser:appuser /app
    USER appuser

    EXPOSE 5000

    # Health check
    HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
        CMD curl -f http://localhost:5000/health || exit 1

    CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", \
         "--timeout", "120", "--access-logfile", "-", \
         "--error-logfile", "-", "run:app"]

### 1.8 — Create Dockerfile for the frontend
Create frontend/Dockerfile:

    FROM node:20-alpine AS builder
    WORKDIR /app
    COPY package*.json ./
    RUN npm ci
    COPY . .
    ARG NEXT_PUBLIC_API_URL
    ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
    RUN npm run build

    FROM node:20-alpine AS runner
    WORKDIR /app
    ENV NODE_ENV=production
    COPY --from=builder /app/.next/standalone ./
    COPY --from=builder /app/.next/static ./.next/static
    COPY --from=builder /app/public ./public
    EXPOSE 3000
    CMD ["node", "server.js"]

Also update frontend/next.config.ts to add:
    output: 'standalone'

### 1.9 — Create docker-compose.yml
Create docker-compose.yml in the project root (JobScout/):

    version: '3.9'

    services:
      db:
        image: postgres:15-alpine
        restart: unless-stopped
        environment:
          POSTGRES_DB: jobscout_db
          POSTGRES_USER: jobscout_user
          POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-changeme}
        volumes:
          - postgres_data:/var/lib/postgresql/data
        ports:
          - "5432:5432"
        healthcheck:
          test: ["CMD-SHELL", "pg_isready -U jobscout_user -d jobscout_db"]
          interval: 10s
          timeout: 5s
          retries: 5

      redis:
        image: redis:7-alpine
        restart: unless-stopped
        command: redis-server --appendonly yes
        volumes:
          - redis_data:/data
        ports:
          - "6379:6379"
        healthcheck:
          test: ["CMD", "redis-cli", "ping"]
          interval: 10s
          timeout: 5s
          retries: 5

      backend:
        build: ./backend
        restart: unless-stopped
        env_file: ./backend/.env
        environment:
          - FLASK_ENV=production
          - DATABASE_URL=postgresql://jobscout_user:${POSTGRES_PASSWORD:-changeme}@db:5432/jobscout_db
          - REDIS_URL=redis://redis:6379/0
          - CELERY_BROKER_URL=redis://redis:6379/0
          - CELERY_RESULT_BACKEND=redis://redis:6379/0
        ports:
          - "5000:5000"
        depends_on:
          db:
            condition: service_healthy
          redis:
            condition: service_healthy
        volumes:
          - ./backend:/app

      celery_worker:
        build: ./backend
        restart: unless-stopped
        command: celery -A app.extensions.celery worker --loglevel=info --concurrency=2
        env_file: ./backend/.env
        environment:
          - FLASK_ENV=production
          - DATABASE_URL=postgresql://jobscout_user:${POSTGRES_PASSWORD:-changeme}@db:5432/jobscout_db
          - REDIS_URL=redis://redis:6379/0
          - CELERY_BROKER_URL=redis://redis:6379/0
          - CELERY_RESULT_BACKEND=redis://redis:6379/0
        depends_on:
          - backend
          - redis
          - db

      frontend:
        build:
          context: ./frontend
          args:
            NEXT_PUBLIC_API_URL: ${NEXT_PUBLIC_API_URL:-http://localhost:5000}
        restart: unless-stopped
        ports:
          - "3000:3000"
        depends_on:
          - backend

    volumes:
      postgres_data:
      redis_data:

### 1.10 — Verify Phase 1
After completing all tasks above:
1. Run: docker-compose up --build -d
2. Run: docker-compose exec backend flask db upgrade
3. Run: docker-compose exec backend flask seed-jobs
4. Confirm http://localhost:3000 loads and shows seeded jobs
5. Confirm http://localhost:5000/health returns {"status": "healthy"}
6. Confirm secrets are NOT hardcoded anywhere in source files
7. Confirm jobs.db is not tracked by git: git status should not show it

Report back: list every file changed, created, or deleted in this phase.
```

---

# ═══════════════════════════════════════════════════════
# PHASE 2 — Scraper Reliability (Week 4–6)
# ═══════════════════════════════════════════════════════

```
## PHASE 2 GOAL
Fix all broken Ugandan job scrapers. After this phase every enabled source
must return at least 1 job when `flask scrape-jobs` is run. Dead sources
must be replaced with working alternatives.

## PREREQUISITE
Phase 1 must be complete. The app must be running with PostgreSQL.

## TASKS:

### 2.1 — Install Playwright for JavaScript-rendered sites
In backend/requirements.txt, add after the requests line:
    playwright==1.44.0

Create a new file backend/install_playwright.sh:
    #!/bin/bash
    pip install playwright
    playwright install chromium --with-deps

Update backend/Dockerfile — add after the pip install line:
    RUN pip install playwright && playwright install chromium --with-deps

### 2.2 — Fix Fuzu Uganda scraper (React SPA — needs headless browser)
In backend/app/scrapers/uganda_scrapers.py, replace the MyjobsUgandaScraper
class entirely with a Playwright-based implementation:

    class MyjobsUgandaScraper(BaseJobScraper):
        """
        Fuzu Uganda — React SPA, requires Playwright for rendering.
        Replaces the defunct myjobs.co.ug domain.
        """
        URL = 'https://fuzu.com/jobs?country=ug'

        def __init__(self):
            super().__init__('myjobs_ug')
            self.default_location = 'Uganda'

        def scrape(self) -> List[Dict]:
            logger.info(f"Scraping {self.source_name} via Playwright...")
            try:
                from playwright.sync_api import sync_playwright
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(headless=True)
                    page = browser.new_page()
                    page.set_extra_http_headers({'Accept-Language': 'en-US,en;q=0.9'})
                    page.goto(self.URL, wait_until='networkidle', timeout=30000)
                    # Wait for job cards to appear
                    try:
                        page.wait_for_selector('[class*="job"], article, [data-testid*="job"]',
                                               timeout=10000)
                    except Exception:
                        pass
                    html = page.content()
                    browser.close()

                soup = BeautifulSoup(html, 'html.parser')
                jobs = []
                seen = set()

                for a in soup.find_all('a', href=True):
                    href = a.get('href', '')
                    if '/jobs/' not in href:
                        continue
                    link = href if href.startswith('http') else f'https://fuzu.com{href}'
                    if link in seen:
                        continue
                    seen.add(link)

                    title_el = a.find(['h2', 'h3', 'h4', 'p', 'span'])
                    title = self.clean_text(title_el.get_text()) if title_el else self._title_from_url(link)
                    if not title or len(title) < 5:
                        continue

                    jobs.append({
                        'title': title,
                        'company': 'N/A',
                        'link': link,
                        'description': '',
                        'pub_date': datetime.now(timezone.utc),
                        'source': self.source_name,
                        'location': self.default_location,
                    })
                    if len(jobs) >= 40:
                        break

                logger.info(f"Scraped {len(jobs)} jobs from {self.source_name}")
                return jobs

            except ImportError:
                logger.warning("Playwright not installed — falling back to sitemap for myjobs_ug")
                return self.scrape_sitemap_job_links('https://fuzu.com', default_location='Uganda', limit=30)
            except Exception as e:
                logger.error(f"Playwright error for {self.source_name}: {e}")
                return []

### 2.3 — Fix New Vision scraper (Nuxt 3 SPA)
Replace the NewVisionUgandaScraper.scrape() method with a Playwright version:

    def scrape(self) -> List[Dict]:
        logger.info(f"Scraping {self.source_name} via Playwright...")
        try:
            from playwright.sync_api import sync_playwright
            TARGET_URL = 'https://www.newvision.co.ug/opportunities'
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                page = browser.new_page()
                page.goto(TARGET_URL, wait_until='networkidle', timeout=30000)
                try:
                    page.wait_for_selector('article, .article-card, a[href*="opportunit"]',
                                           timeout=10000)
                except Exception:
                    pass
                html = page.content()
                browser.close()

            soup = BeautifulSoup(html, 'html.parser')
            jobs = []
            seen = set()

            for a in soup.find_all('a', href=True):
                href = a.get('href', '')
                if not any(kw in href.lower() for kw in ['opportunit', 'job', 'vacanc', 'career']):
                    continue
                link = href if href.startswith('http') else f'https://www.newvision.co.ug{href}'
                if link in seen:
                    continue
                seen.add(link)

                text = self.clean_text(a.get_text(' '))
                title = text if len(text) >= 8 else self._title_from_url(link)

                jobs.append({
                    'title': title,
                    'company': self._company_from_title(title),
                    'link': link,
                    'description': '',
                    'pub_date': datetime.now(timezone.utc),
                    'source': self.source_name,
                    'location': 'Uganda',
                })
                if len(jobs) >= 40:
                    break

            logger.info(f"Scraped {len(jobs)} jobs from {self.source_name}")
            return jobs

        except ImportError:
            logger.warning("Playwright not installed — falling back for newvision_ug")
            return self.scrape_sitemap_job_links(self.base_url, default_location='Uganda', limit=30)
        except Exception as e:
            logger.error(f"Playwright error for {self.source_name}: {e}")
            return []

### 2.4 — Replace NGO Recruitment with Devex.com RSS
Replace the NGORecruitmentScraper class entirely:

    class NGORecruitmentScraper(BaseJobScraper):
        """
        Devex.com — international development jobs RSS.
        Replaces defunct ngorecruitment.net and Impactpool (no public RSS).
        Filters to Uganda-relevant entries.
        """
        RSS_URLS = [
            'https://www.devex.com/jobs/rss',
            'https://devex.com/rss/jobs',
        ]
        UGANDA_KEYWORDS = [
            'uganda', 'kampala', 'gulu', 'mbarara', 'arua', 'entebbe',
            'east africa', 'eastern africa', 'great lakes',
        ]

        def __init__(self):
            super().__init__('ngorecruitment')

        def scrape(self) -> List[Dict]:
            logger.info(f"Scraping {self.source_name} via Devex RSS...")
            for url in self.RSS_URLS:
                resp = self.fetch(url)
                if not resp or not resp.content:
                    continue
                result = feedparser.parse(resp.content)
                if not result.entries:
                    continue

                jobs = []
                for entry in result.entries[:80]:
                    try:
                        title = self.clean_text(entry.get('title', ''))
                        link = entry.get('link', '')
                        if not title or not link:
                            continue
                        summary = self.clean_text(
                            BeautifulSoup(entry.get('summary', ''), 'html.parser').get_text()
                        )
                        combined = f"{title} {summary}".lower()
                        if not any(kw in combined for kw in self.UGANDA_KEYWORDS):
                            continue
                        jobs.append({
                            'title': title,
                            'company': self.clean_text(entry.get('author', '')) or 'N/A',
                            'link': link,
                            'description': summary[:2000],
                            'pub_date': self.parse_date(entry.get('published', '')),
                            'source': self.source_name,
                            'location': 'Uganda',
                        })
                    except Exception as e:
                        logger.debug(f"Devex entry error: {e}")

                logger.info(f"Scraped {len(jobs)} Uganda jobs from Devex RSS")
                return jobs

            logger.warning("All Devex RSS URLs failed")
            return []

### 2.5 — Replace CSC Uganda scraper with UgandaJobline.com
Replace the CSCUgandaScraper class:

    class CSCUgandaScraper(BaseJobScraper):
        """
        UgandaJobline.com — replaces defunct csc.go.ug / psc.go.ug.
        Covers public sector, government, and civil service vacancies.
        """
        URLS_TO_TRY = [
            'https://www.ugandajobline.com/category/government-jobs/',
            'https://www.ugandajobline.com/',
            'https://ugandajobline.com/jobs/',
        ]
        RSS_URL = 'https://www.ugandajobline.com/feed/'
        BASE_URL = 'https://www.ugandajobline.com'

        def __init__(self):
            super().__init__('csc_ug')

        def scrape(self) -> List[Dict]:
            logger.info(f"Scraping {self.source_name} (UgandaJobline)...")
            # Try RSS first (WordPress site)
            resp = self.fetch(self.RSS_URL)
            if resp and resp.content:
                feed = feedparser.parse(resp.content)
                if feed.entries:
                    jobs = []
                    for entry in feed.entries[:40]:
                        title = self.clean_text(entry.get('title', ''))
                        link = entry.get('link', '')
                        if not title or not link:
                            continue
                        jobs.append({
                            'title': title,
                            'company': 'Uganda Civil Service',
                            'link': link,
                            'description': self.clean_text(
                                BeautifulSoup(entry.get('summary', ''), 'html.parser').get_text()
                            )[:2000],
                            'pub_date': self.parse_date(entry.get('published', '')),
                            'source': self.source_name,
                            'location': 'Uganda',
                            'job_type': 'Full-time',
                        })
                    logger.info(f"Scraped {len(jobs)} jobs from {self.source_name} RSS")
                    return jobs

            # Fallback to HTML
            for url in self.URLS_TO_TRY:
                resp = self.fetch(url)
                if not resp:
                    continue
                soup = BeautifulSoup(resp.content, 'html.parser')
                jobs = self.extract_jobs_from_anchor_patterns(
                    soup, self.BASE_URL, default_location='Uganda', limit=40
                )
                if jobs:
                    logger.info(f"Scraped {len(jobs)} jobs from {self.source_name} HTML")
                    return jobs

            return self.scrape_sitemap_job_links(self.BASE_URL, default_location='Uganda', limit=30)

### 2.6 — Replace DailyMonitor/DevNetJobs with Joblist Uganda RSS
Replace the DailyMonitorScraper class:

    class DailyMonitorScraper(BaseJobScraper):
        """
        JoblistUganda.com — replaces defunct Daily Monitor and unreliable DevNetJobs.
        Active Uganda job board with a working WordPress RSS feed.
        """
        RSS_URLS = [
            'https://www.joblistuganda.com/feed/',
            'https://joblistuganda.com/feed/',
            'https://www.joblistuganda.com/jobs/feed/',
        ]
        BASE_URL = 'https://www.joblistuganda.com'

        def __init__(self):
            super().__init__('dailymonitor_ug')

        def scrape(self) -> List[Dict]:
            logger.info(f"Scraping {self.source_name} (JoblistUganda)...")
            for url in self.RSS_URLS:
                resp = self.fetch(url)
                if not resp or not resp.content:
                    continue
                feed = feedparser.parse(resp.content)
                if not feed.entries:
                    continue
                jobs = []
                for entry in feed.entries[:50]:
                    try:
                        title = self.clean_text(entry.get('title', ''))
                        link = entry.get('link', '')
                        if not title or not link:
                            continue
                        summary = self.clean_text(
                            BeautifulSoup(entry.get('summary', ''), 'html.parser').get_text()
                        )
                        company_match = re.search(r'at\s+([\w\s&]+?)(?:\s*[-–,]|$)', title, re.I)
                        company = self.clean_text(company_match.group(1)) if company_match else 'N/A'
                        jobs.append({
                            'title': title,
                            'company': company,
                            'link': link,
                            'description': summary[:2000],
                            'pub_date': self.parse_date(entry.get('published', '')),
                            'source': self.source_name,
                            'location': 'Uganda',
                        })
                    except Exception as e:
                        logger.debug(f"JoblistUganda entry error: {e}")
                logger.info(f"Scraped {len(jobs)} jobs from {self.source_name}")
                return jobs

            logger.warning(f"All JoblistUganda URLs failed for {self.source_name}")
            return self.scrape_sitemap_job_links(self.BASE_URL, default_location='Uganda', limit=30)

### 2.7 — Wire up JobFetchLog for every scraper run
In backend/app/tasks/job_worker.py, find the function or loop that calls
scrapers. After each scraper run, write a JobFetchLog entry:

    import time
    from app.models import JobFetchLog

    # Wrap every scraper call like this:
    start = time.time()
    log = JobFetchLog(source=source_name, status='running', jobs_found=0, jobs_added=0)
    db.session.add(log)
    db.session.commit()

    try:
        jobs = scraper.scrape()
        added = 0
        for job_data in jobs:
            # ... existing save logic ...
            added += 1
        log.status = 'success'
        log.jobs_found = len(jobs)
        log.jobs_added = added
    except Exception as e:
        log.status = 'failed'
        log.error_message = str(e)[:500]
        logger.exception(f"Scraper failed: {source_name}")
    finally:
        log.duration_seconds = round(time.time() - start, 2)
        db.session.commit()

Apply the same pattern in run_scraper_daemon.py's run_scraper_cycle() function.

### 2.8 — Add scraper health admin endpoint
In backend/app/routes/jobs.py, add a new endpoint at the bottom:

    from app.utils.decorators import admin_required  # create this if needed

    @jobs_bp.route('/admin/scraper-health', methods=['GET'])
    @jwt_required()
    def scraper_health():
        """Admin: return scraper health stats for last 7 days."""
        from app.models import JobFetchLog
        from sqlalchemy import func

        current_user_id = get_current_user_id()
        from app.models import User
        user = User.query.get(current_user_id)
        if not user or not user.is_admin:
            return jsonify({"error": "Admin access required"}), 403

        cutoff = datetime.now(timezone.utc) - timedelta(days=7)
        logs = JobFetchLog.query.filter(JobFetchLog.fetch_date >= cutoff)\
                                .order_by(JobFetchLog.fetch_date.desc()).all()

        by_source = {}
        for log in logs:
            src = log.source
            if src not in by_source:
                by_source[src] = {'last_run': None, 'last_status': None,
                                  'total_runs': 0, 'failures': 0,
                                  'total_jobs_added': 0}
            s = by_source[src]
            s['total_runs'] += 1
            s['total_jobs_added'] += log.jobs_added or 0
            if log.status == 'failed':
                s['failures'] += 1
            if s['last_run'] is None:
                s['last_run'] = log.fetch_date.isoformat() if log.fetch_date else None
                s['last_status'] = log.status

        return jsonify({'sources': by_source, 'period_days': 7}), 200

### 2.9 — Verify Phase 2
1. Run: flask scrape-jobs
2. For each source, confirm jobs_found > 0 in the output
3. Check the database: SELECT source, COUNT(*) FROM jobs GROUP BY source;
4. Confirm new scrapers (CSC/Daily Monitor/NGO) are returning results
5. Confirm JobFetchLog table has entries after the scrape run
6. Hit GET /api/v1/jobs/admin/scraper-health with an admin JWT — confirm 200 response

Report back: list every scraper, its result count, and any that still return 0.
```

---

# ═══════════════════════════════════════════════════════
# PHASE 3 — Testing & Code Quality (Week 7–9)
# ═══════════════════════════════════════════════════════

```
## PHASE 3 GOAL
Build a test suite from zero. Every critical path must be covered.
Target: 70%+ coverage on routes and scrapers.

## PREREQUISITE
Phases 1 and 2 must be complete.

## TASKS:

### 3.1 — Set up test infrastructure
Create backend/tests/__init__.py (empty).

Create backend/tests/conftest.py:

    import pytest
    from app import create_app
    from app.models import db as _db, User, Job
    from datetime import datetime, timezone

    @pytest.fixture(scope='session')
    def app():
        app = create_app('testing')
        with app.app_context():
            _db.create_all()
            yield app
            _db.drop_all()

    @pytest.fixture(scope='function')
    def db(app):
        with app.app_context():
            yield _db
            _db.session.rollback()
            for table in reversed(_db.metadata.sorted_tables):
                _db.session.execute(table.delete())
            _db.session.commit()

    @pytest.fixture
    def client(app):
        return app.test_client()

    @pytest.fixture
    def sample_user(db):
        user = User(email='test@example.com', first_name='Test', last_name='User')
        user.set_password('password123')
        db.session.add(user)
        db.session.commit()
        return user

    @pytest.fixture
    def admin_user(db):
        user = User(email='admin@example.com', first_name='Admin',
                    last_name='User', is_admin=True)
        user.set_password('adminpass123')
        db.session.add(user)
        db.session.commit()
        return user

    @pytest.fixture
    def sample_job(db):
        job = Job(
            title='Software Developer',
            company='Test Corp',
            location='Kampala',
            link='https://example.com/jobs/1',
            source='brightermonday_ug',
            description='A great job',
            pub_date=datetime.now(timezone.utc),
        )
        db.session.add(job)
        db.session.commit()
        return job

    def auth_headers(client, email='test@example.com', password='password123'):
        """Helper: log in and return Authorization header dict."""
        r = client.post('/api/v1/auth/login',
                        json={'email': email, 'password': password})
        token = r.get_json()['access_token']
        return {'Authorization': f'Bearer {token}'}

### 3.2 — Auth endpoint tests
Create backend/tests/test_auth.py covering:
- POST /api/v1/auth/register — success (201), duplicate email (409),
  invalid email format (400), password too short (400)
- POST /api/v1/auth/login — success (200), wrong password (401),
  unknown email (401)
- POST /api/v1/auth/refresh — valid refresh token (200), invalid token (401)
- GET /api/v1/auth/me — authenticated (200), no token (401)
- PUT /api/v1/auth/me — update name (200), update password (200),
  password too short (400)

For each test: assert response status code, assert key fields in response JSON.

### 3.3 — Job endpoint tests
Create backend/tests/test_jobs.py covering:
- GET /api/v1/jobs — returns list + pagination metadata
- GET /api/v1/jobs?search=developer — filters correctly
- GET /api/v1/jobs?country=UG — returns only UG sources
- GET /api/v1/jobs?per_page=5 — respects per_page
- GET /api/v1/jobs/<id> — returns single job, increments view_count
- GET /api/v1/jobs/<id> on non-existent ID — returns 404
- POST /api/v1/jobs/<id>/save — authenticated saves job (201)
- POST /api/v1/jobs/<id>/save again — duplicate returns 409
- DELETE /api/v1/jobs/<id>/unsave — removes saved job (200)
- GET /api/v1/jobs/saved — returns user's saved jobs
- POST /api/v1/jobs/<id>/apply — records application (201)
- GET /api/v1/jobs/stats — returns total_jobs, by_source, by_country

### 3.4 — Scraper unit tests with mocked HTTP
Create backend/tests/test_scrapers.py:
Install responses library (add to requirements.txt: responses==0.24.1)

    import responses as rsps
    from app.scrapers.uganda_scrapers import (
        BrighterMondayUgandaScraper,
        ReliefWebUgandaScraper,
        UNJobsUgandaScraper,
    )

    SAMPLE_RSS = """<?xml version="1.0"?>
    <rss version="2.0"><channel>
      <item>
        <title>Software Developer at Test Co</title>
        <link>https://example.com/jobs/1</link>
        <pubDate>Mon, 01 Jan 2024 00:00:00 +0000</pubDate>
        <description>Great opportunity in Kampala.</description>
      </item>
    </channel></rss>"""

    @rsps.activate
    def test_brightermonday_rss_success():
        rsps.add(rsps.GET, 'https://www.brightermonday.co.ug/jobs/feed/', body=SAMPLE_RSS)
        scraper = BrighterMondayUgandaScraper()
        jobs = scraper.scrape()
        assert len(jobs) == 1
        assert jobs[0]['title'] == 'Software Developer at Test Co'
        assert jobs[0]['source'] == 'brightermonday_ug'

    @rsps.activate
    def test_scraper_returns_empty_on_network_failure():
        rsps.add(rsps.GET, 'https://www.brightermonday.co.ug/jobs/feed/',
                 body=Exception('Connection refused'))
        # Should not raise — must return empty list gracefully
        scraper = BrighterMondayUgandaScraper()
        jobs = scraper.scrape()
        assert isinstance(jobs, list)

    # Add similar tests for ReliefWebUgandaScraper (mock the API POST endpoint)
    # and UNJobsUgandaScraper (mock the RSS endpoint)

### 3.5 — Create pytest.ini and coverage config
Create backend/pytest.ini:

    [pytest]
    testpaths = tests
    python_files = test_*.py
    python_classes = Test*
    python_functions = test_*
    addopts = --cov=app --cov-report=term-missing --cov-fail-under=60

### 3.6 — Create GitHub Actions CI workflow
Create .github/workflows/ci.yml:

    name: CI

    on:
      push:
        branches: [main, develop]
      pull_request:
        branches: [main]

    jobs:
      backend-test:
        runs-on: ubuntu-latest
        services:
          postgres:
            image: postgres:15
            env:
              POSTGRES_DB: jobscout_test
              POSTGRES_USER: test_user
              POSTGRES_PASSWORD: test_pass
            ports: ["5432:5432"]
            options: >-
              --health-cmd pg_isready
              --health-interval 10s
              --health-timeout 5s
              --health-retries 5

        steps:
          - uses: actions/checkout@v4
          - uses: actions/setup-python@v5
            with:
              python-version: '3.11'
          - name: Install dependencies
            working-directory: ./backend
            run: pip install -r requirements.txt
          - name: Run tests
            working-directory: ./backend
            env:
              FLASK_ENV: testing
              DATABASE_URL: postgresql://test_user:test_pass@localhost:5432/jobscout_test
            run: pytest

      frontend-lint:
        runs-on: ubuntu-latest
        steps:
          - uses: actions/checkout@v4
          - uses: actions/setup-node@v4
            with:
              node-version: '20'
          - run: npm ci
            working-directory: ./frontend
          - run: npm run lint
            working-directory: ./frontend

### 3.7 — Fix N+1 query in get_jobs
In backend/app/routes/jobs.py, the get_jobs() endpoint currently does:
    saved = SavedJob.query.filter_by(user_id=current_user_id).all()
    applications = JobApplication.query.filter_by(user_id=current_user_id).all()

This loads ALL saved/applied records for a user, even if the page only shows 20 jobs.
Replace with a join that fetches only what's relevant to the current page:

    if current_user_id:
        job_ids = [job.id for job in paginated.items]
        saved_records = SavedJob.query.filter(
            SavedJob.user_id == current_user_id,
            SavedJob.job_id.in_(job_ids)
        ).all()
        applied_records = JobApplication.query.filter(
            JobApplication.user_id == current_user_id,
            JobApplication.job_id.in_(job_ids)
        ).all()
        saved_job_ids = {sj.job_id for sj in saved_records}
        applied_job_ids = {app.job_id for app in applied_records}

### 3.8 — Verify Phase 3
1. Run: cd backend && pytest
2. All tests must pass
3. Coverage report must show >= 60% (target 70%)
4. GitHub Actions workflow file must be valid YAML (run: yamllint .github/workflows/ci.yml)

Report back: test count, pass/fail breakdown, coverage percentage per module.
```

---

# ═══════════════════════════════════════════════════════
# PHASE 4 — Frontend Polish & Security (Week 10–12)
# ═══════════════════════════════════════════════════════

```
## PHASE 4 GOAL
Make the frontend production-quality: error boundaries, proper loading states,
SEO metadata, fix the hardcoded values, and improve auth token storage security.

## PREREQUISITE
Phases 1–3 must be complete.

## TASKS:

### 4.1 — Create a global Error Boundary component
Create frontend/src/components/ErrorBoundary.tsx:

    'use client';
    import { Component, ReactNode } from 'react';

    interface Props { children: ReactNode; fallback?: ReactNode; }
    interface State { hasError: boolean; error?: Error; }

    export default class ErrorBoundary extends Component<Props, State> {
      constructor(props: Props) {
        super(props);
        this.state = { hasError: false };
      }
      static getDerivedStateFromError(error: Error): State {
        return { hasError: true, error };
      }
      render() {
        if (this.state.hasError) {
          return this.props.fallback ?? (
            <div className="flex flex-col items-center justify-center min-h-[40vh] text-center px-4">
              <div className="text-4xl mb-4">⚠️</div>
              <h2 className="text-xl font-bold text-slate-800 mb-2">Something went wrong</h2>
              <p className="text-slate-500 mb-6 text-sm">
                {this.state.error?.message ?? 'An unexpected error occurred.'}
              </p>
              <button
                onClick={() => this.setState({ hasError: false })}
                className="bg-green-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-green-500"
              >
                Try again
              </button>
            </div>
          );
        }
        return this.props.children;
      }
    }

Wrap every page-level component in frontend/src/app/layout.tsx with:
    <ErrorBoundary>
      {children}
    </ErrorBoundary>

### 4.2 — Create a JobCardSkeleton loading component
Create frontend/src/components/JobCardSkeleton.tsx — a placeholder that
looks like JobCard but with pulsing grey bars instead of content.
Use Tailwind's `animate-pulse` class. Show 6 skeletons while jobs are loading.

Update the jobs listing page and homepage to show skeletons during the
initial API fetch instead of an empty div.

### 4.3 — Create custom 404 and error pages
Create frontend/src/app/not-found.tsx:
- Show the JobScout logo/brand colours
- Message: "Page not found"
- Link back to /jobs

Create frontend/src/app/error.tsx (Next.js error boundary page):
- Show a user-friendly error message
- Include a "Try again" button that calls reset()

### 4.4 — Fix hardcoded values on homepage
In frontend/src/app/page.tsx:
- The stats bar hardcodes `value: 3` for "Job Sources".
  Replace with a useEffect that calls GET /api/v1/jobs/sources and counts
  the returned sources array length.
- The "Sectors: 8" value can stay approximate but should be derived from
  a constant, not an inline magic number. Create:
    const SECTOR_COUNT = 8; // Approximate — updated manually each quarter

### 4.5 — Add SEO metadata
In frontend/src/app/layout.tsx, add proper Next.js metadata:

    export const metadata = {
      title: { default: 'JobScout Uganda', template: '%s | JobScout Uganda' },
      description: 'Find jobs in Uganda from BrighterMonday, ReliefWeb, UN Jobs, New Vision and more. One platform for all Uganda job listings.',
      keywords: ['Uganda jobs', 'Kampala jobs', 'East Africa jobs', 'NGO jobs Uganda', 'tech jobs Uganda'],
      openGraph: {
        type: 'website',
        locale: 'en_UG',
        url: 'https://jobscout.ug',
        siteName: 'JobScout Uganda',
        title: 'JobScout Uganda — All Uganda Jobs in One Place',
        description: 'Find jobs in Uganda from BrighterMonday, ReliefWeb, UN Jobs and more.',
      },
      twitter: { card: 'summary', title: 'JobScout Uganda', description: 'All Uganda jobs in one place.' },
      robots: { index: true, follow: true },
    };

Add per-page metadata to the jobs listing page and job detail page.

### 4.6 — Add environment variable validation at build time
In frontend/next.config.ts, add a startup check:

    if (!process.env.NEXT_PUBLIC_API_URL && process.env.NODE_ENV === 'production') {
      throw new Error('NEXT_PUBLIC_API_URL must be set in production. See .env.example');
    }

### 4.7 — Add email verification placeholder endpoints (backend)
In backend/app/routes/auth.py, add two stubbed endpoints that are
ready to wire up to a mail provider:

    @auth_bp.route('/forgot-password', methods=['POST'])
    @limiter.limit("5 per hour")
    def forgot_password():
        """Send password reset email (stub — ready for mail provider integration)."""
        data = request.get_json() or {}
        email = data.get('email', '').lower().strip()
        # Always return 200 to prevent email enumeration
        # TODO: Generate a reset token, store in DB, send email via Resend/Mailgun
        return jsonify({"message": "If that email exists, a reset link has been sent."}), 200

    @auth_bp.route('/reset-password', methods=['POST'])
    @limiter.limit("10 per hour")
    def reset_password():
        """Reset password using a token (stub)."""
        # TODO: Validate token from DB, update password, invalidate token
        return jsonify({"message": "Password reset — not yet implemented."}), 501

### 4.8 — Verify Phase 4
1. Run: npm run build in the frontend directory — must succeed with 0 errors
2. Run: npm run lint — must pass with 0 errors
3. Open the app in a browser and confirm:
   - Loading skeletons appear before job cards
   - The 404 page is branded (navigate to /nonexistent)
   - The stats bar shows the real source count from the API
   - No console errors on any page
4. Run Lighthouse on the homepage — target Performance > 70, SEO > 90

Report back: build output, Lighthouse scores (if available), any lint warnings.
```

---

# ═══════════════════════════════════════════════════════
# PHASE 5 — Launch Preparation (Week 13–16)
# ═══════════════════════════════════════════════════════

```
## PHASE 5 GOAL
Harden the deployment for production traffic. By the end of this phase,
JobScout is ready for a real public launch.

## PREREQUISITE
Phases 1–4 must be complete and all tests passing.

## TASKS:

### 5.1 — Add database backup script
Create backend/scripts/backup_db.sh:

    #!/bin/bash
    # Daily PostgreSQL backup — add to cron: 0 2 * * * /app/scripts/backup_db.sh
    set -e
    TIMESTAMP=$(date +%Y%m%d_%H%M%S)
    BACKUP_DIR=${BACKUP_DIR:-/backups}
    mkdir -p "$BACKUP_DIR"
    pg_dump "$DATABASE_URL" | gzip > "$BACKUP_DIR/jobscout_$TIMESTAMP.sql.gz"
    # Keep last 14 days
    find "$BACKUP_DIR" -name "jobscout_*.sql.gz" -mtime +14 -delete
    echo "Backup complete: jobscout_$TIMESTAMP.sql.gz"

Add a backup service to docker-compose.yml that runs this on a schedule.

### 5.2 — Create Gunicorn config file
Create backend/gunicorn.conf.py:

    import multiprocessing
    bind = "0.0.0.0:5000"
    workers = multiprocessing.cpu_count() * 2 + 1
    worker_class = "sync"
    timeout = 120
    keepalive = 5
    max_requests = 1000
    max_requests_jitter = 100
    accesslog = "-"
    errorlog = "-"
    loglevel = "info"
    preload_app = True

Update backend/Dockerfile CMD to use this config:
    CMD ["gunicorn", "--config", "gunicorn.conf.py", "run:app"]

### 5.3 — Add a deep health check endpoint
In backend/app/__init__.py, replace the simple /health endpoint with one
that checks database AND Redis connectivity:

    @app.route('/health')
    def health_check():
        import time
        checks = {}
        status_code = 200

        # Database check
        try:
            start = time.time()
            db.session.execute(db.text('SELECT 1'))
            checks['database'] = {'status': 'ok', 'latency_ms': round((time.time()-start)*1000, 1)}
        except Exception as e:
            checks['database'] = {'status': 'error', 'error': str(e)}
            status_code = 503

        # Redis check (if configured)
        redis_url = app.config.get('RATELIMIT_STORAGE_URI', '')
        if redis_url and redis_url != 'memory://':
            try:
                import redis as redis_lib
                start = time.time()
                r = redis_lib.from_url(redis_url, socket_connect_timeout=2)
                r.ping()
                checks['redis'] = {'status': 'ok', 'latency_ms': round((time.time()-start)*1000, 1)}
            except Exception as e:
                checks['redis'] = {'status': 'error', 'error': str(e)}
                status_code = 503
        else:
            checks['redis'] = {'status': 'not_configured'}

        return jsonify({
            'status': 'healthy' if status_code == 200 else 'degraded',
            'environment': config_name,
            'checks': checks,
        }), status_code

### 5.4 — Add security headers middleware
In backend/app/__init__.py, add after CORS setup:

    @app.after_request
    def add_security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        if not app.debug:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        return response

### 5.5 — Run security audit
Run the following and fix any HIGH severity findings:
    cd backend && pip install bandit && bandit -r app/ -ll
    cd frontend && npm audit --audit-level=high

For bandit: fix any B105 (hardcoded passwords), B106 (hardcoded password
in function call), B108 (probable insecure temp file), B501-B506 (TLS issues).
For npm audit: run npm audit fix for auto-fixable issues.

### 5.6 — Create DEPLOYMENT.md
Create DEPLOYMENT.md in the project root with clear step-by-step instructions:
1. Prerequisites (Docker, domain, SSL cert)
2. Environment setup (copy .env.example, fill in values)
3. First deployment (docker-compose up --build)
4. Database migration (docker-compose exec backend flask db upgrade)
5. Create admin user (docker-compose exec backend flask create-admin)
6. Seed initial data (docker-compose exec backend flask seed-jobs)
7. Schedule scraper (cron job or Celery Beat setup)
8. SSL / Nginx reverse proxy config (include a sample nginx.conf snippet)
9. Backup verification (how to test the backup script)
10. Rollback procedure (how to roll back a bad deployment)

### 5.7 — Final production checklist
Verify ALL of the following before marking Phase 5 complete:

SECURITY:
  [ ] No secrets in any source file (git grep -r "changeme\|dev-secret\|password123")
  [ ] CORS_ORIGINS is not '*' in production
  [ ] Security headers present on all API responses
  [ ] bandit audit shows 0 HIGH severity issues
  [ ] npm audit shows 0 HIGH severity vulnerabilities

DATABASE:
  [ ] PostgreSQL is running (not SQLite)
  [ ] flask db upgrade runs without errors
  [ ] jobs.db is NOT tracked by git
  [ ] Backup script runs and creates a .sql.gz file

SCRAPERS:
  [ ] flask scrape-jobs returns > 0 jobs from at least 6 sources
  [ ] JobFetchLog table has entries after scrape
  [ ] GET /api/v1/jobs/admin/scraper-health returns data

TESTING:
  [ ] pytest passes with >= 60% coverage
  [ ] GitHub Actions CI workflow file is present

INFRASTRUCTURE:
  [ ] docker-compose up --build succeeds
  [ ] Health check returns {"status": "healthy"} with DB + Redis checks
  [ ] Frontend builds with npm run build (0 errors)
  [ ] DEPLOYMENT.md exists and is accurate

FRONTEND:
  [ ] No hardcoded values (no "Job Sources: 3" magic number)
  [ ] Error boundaries on all pages
  [ ] Loading skeletons present
  [ ] Custom 404 page exists
  [ ] SEO metadata on all pages
  [ ] npm run lint passes with 0 errors

When all boxes are checked, JobScout is ready for production launch. 🚀
```

---
# END OF AGENT PROMPTS
# Each phase is self-contained. Run one at a time. Commit after each phase.
# Estimated total effort: 12–16 weeks (solo developer) / 6–8 weeks (2 devs)

# Job sources

JobScout only reads jobs through **official APIs** or **feeds a site publishes for
reuse**. Every request:

- sends an honest User-Agent, `JobScoutBot/2.0 (+SCRAPER_CONTACT)`, so site owners
  can see who is calling and how to reach you;
- checks `robots.txt` before reading a feed, and skips the feed if it is disallowed;
- retries temporary errors (429/5xx, timeouts) a few times with backoff, and waits
  between requests to the same site;
- links every job back to its original listing and names the source on the card.

Each run is recorded in `job_fetch_logs`; the **Admin** page (or
`GET /api/v1/admin/scraper-health`) shows the last result of every source.

## Built-in sources

| Name | Type | Country | On by default | Needs |
|---|---|---|---|---|
| `reliefweb_ug`, `reliefweb_ke`, `reliefweb_tz` | ReliefWeb API v2 | UG / KE / TZ | when `RELIEFWEB_APPNAME` is set | an approved appname |
| `unjobs_ug` | RSS (UNjobs Kampala + Uganda) | UG | yes | – |
| `jobweb_ug` | RSS (site feed) | UG | yes | – |
| `brightermonday_ug` | RSS (site feed, if published) | UG | yes | – |
| `remotive` | Remotive public API | remote | **no** | your decision, see below |
| `greenhouse_<slug>` | Greenhouse Job Board API | per company | when listed | `GREENHOUSE_BOARDS` |
| `lever_<slug>` | Lever Postings API | per company | when listed | `LEVER_COMPANIES` |

Turn feeds off with `SOURCE_UNJOBS_ENABLED=false` (and the `_JOBWEB_` /
`_BRIGHTERMONDAY_` equivalents) if one stops working or its owner asks.

### ReliefWeb

ReliefWeb (UN OCHA) is the best source of NGO, UN and development jobs in the region.
API v1 was switched off at the end of Q1 2026 and v2 only answers **approved**
appnames. Request one through the form on <https://apidoc.reliefweb.int/> (use
something specific, such as `jobscout-ug-<random>`), then set `RELIEFWEB_APPNAME`.

### Remotive

Remotive's public API terms (<https://github.com/remotive-com/remote-jobs-api>) ask you to:

- link to the Remotive job page and name Remotive as the source (JobScout does both);
- fetch only a few times a day (JobScout waits at least 6 hours between runs);
- **not** use its jobs to collect signups or email addresses.

Because JobScout has accounts and email alerts, it is off by default, and its jobs are
never included in alert emails. Read the terms and decide before setting
`SOURCE_REMOTIVE_ENABLED=true`. Only remote jobs open to Africa, EMEA or worldwide are kept.

### Company career boards (Greenhouse / Lever)

Many companies host their careers page on Greenhouse or Lever, which publish public
JSON APIs meant for showing those jobs elsewhere. Add the slug from the company's
careers URL:

```
# boards.greenhouse.io/<slug>  -> GREENHOUSE_BOARDS
# jobs.lever.co/<slug>         -> LEVER_COMPANIES
GREENHOUSE_BOARDS=examplecompany:UG,anothercompany
LEVER_COMPANIES=thirdcompany:KE
```

The optional `:UG` / `:KE` suffix sets the country of that company's jobs; without it the
country is guessed from each job's location.

## What happens to each job

1. HTML descriptions become clean plain text (paragraphs and bullets kept, scripts and
   tags removed).
2. Job types are normalised (Full-time, Part-time, Contract, Internship, Consultancy,
   Volunteer), and country and "remote" are detected from the location.
3. Spam ("pay to apply", "registration fee" ...), jobs older than 60 days and jobs past
   their closing date are dropped.
4. A job already stored under the same link is updated. The same vacancy posted on two
   boards (same title, company and country) is kept once.
5. Jobs expire at the source's closing date, or `JOB_TTL_DAYS` (45) after posting.

## Adding a source

1. Write a class in `backend/app/sources/` that subclasses `JobSource` and returns raw
   dicts from `fetch()` (`title` and `link` are required; see `base.py` for the rest).
2. Register its `type_name` in `app/sources/__init__.py`.
3. Add an entry to `JOB_SOURCES` in `backend/config.py`.
4. Add a test with mocked HTTP in `backend/tests/test_sources.py`.
5. Try it without saving anything: `flask test-scraper <name>`.

Only add sources that offer an API or feed, or whose terms allow reuse. Don't add
scrapers that pretend to be a web browser or get around blocks.

## Removed in v2

The old scrapers for New Vision, Fuzu, Uganda Jobline, Devex and DevNetJobs, and the
HTML/sitemap fallbacks for BrighterMonday and Jobweb, were removed. They pretended to be
Chrome, ran a headless browser (Playwright) or guessed links from sitemaps, and most were
failing. Jobs they already stored stay in the database until they expire. The code is in
git history if a site later offers an API or permission.

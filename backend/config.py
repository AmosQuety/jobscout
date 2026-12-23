"""JobScout configuration.

Every setting comes from the environment (a local ``.env`` file is loaded
automatically), so the API, the CLI commands and the scraper daemon all see
the same values.
"""
import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))

_DEV_SECRET = 'dev-secret-key-change-in-production'
_DEV_JWT_SECRET = 'dev-jwt-secret-change-in-production'


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


def _env_list(name: str) -> list:
    return [item.strip() for item in os.getenv(name, '').split(',') if item.strip()]


def _database_url(default=None):
    """Read DATABASE_URL, accepting the ``postgres://`` form Render/Heroku use."""
    url = os.getenv('DATABASE_URL', default)
    if url and url.startswith('postgres://'):
        url = 'postgresql://' + url[len('postgres://'):]
    return url


class BaseConfig:
    """Base configuration"""
    SECRET_KEY = os.getenv('SECRET_KEY', _DEV_SECRET)
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', _DEV_JWT_SECRET)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)
    # Ensure missing/invalid tokens return 401 for frontend interceptors
    JWT_ERROR_MESSAGE_KEY = 'error'
    JWT_UNAUTHORIZED_STATUS_CODE = 401
    JWT_INVALID_TOKEN_STATUS_CODE = 401
    JWT_EXPIRED_TOKEN_STATUS_CODE = 401

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': 300,
    }

    CORS_ORIGINS = _env_list('CORS_ORIGINS')

    RATELIMIT_STORAGE_URI = os.getenv('REDIS_URL', 'memory://')
    # Applies to routes without their own limit. A single page load makes a few
    # API calls, so this has to be generous for real users.
    RATELIMIT_DEFAULT = os.getenv('RATELIMIT_DEFAULT', '2000 per day;300 per hour')
    RATELIMIT_HEADERS_ENABLED = True

    # Number of reverse proxies in front of the API (Render, nginx, Caddy: 1).
    # Needed so rate limits see each visitor's real IP, not the proxy's.
    PROXY_FIX_HOPS = int(os.getenv('PROXY_FIX_HOPS', '0'))

    CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/0')
    CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')

    SENTRY_DSN = os.getenv('SENTRY_DSN', None)

    # Public URL of the frontend, used for links in emails (reset, alerts).
    FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:3000').rstrip('/')

    # ── Email ────────────────────────────────────────────────
    # With no MAIL_SERVER set, emails are written to the log instead of sent,
    # so password reset and alerts can be tried locally without an account.
    MAIL_SERVER = os.getenv('MAIL_SERVER', '')
    MAIL_PORT = int(os.getenv('MAIL_PORT', '587'))
    MAIL_USERNAME = os.getenv('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD', '')
    MAIL_USE_TLS = _env_bool('MAIL_USE_TLS', True)
    MAIL_USE_SSL = _env_bool('MAIL_USE_SSL', False)
    MAIL_FROM = os.getenv('MAIL_FROM', 'JobScout <no-reply@localhost>')

    PASSWORD_RESET_MAX_AGE = int(os.getenv('PASSWORD_RESET_MAX_AGE', str(60 * 60)))  # seconds


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    TESTING = False
    SQLALCHEMY_DATABASE_URI = _database_url('sqlite:///jobs.db')
    # Use memory storage for rate limiting in dev (no Redis needed)
    RATELIMIT_STORAGE_URI = 'memory://'
    RATELIMIT_ENABLED = True


class ProductionConfig(BaseConfig):
    DEBUG = False
    TESTING = False
    SQLALCHEMY_DATABASE_URI = _database_url()
    RATELIMIT_STORAGE_URI = os.getenv('REDIS_URL', 'memory://')

    # Enforce strong secret keys in production
    @classmethod
    def init_app(cls, app):
        if app.config.get('SECRET_KEY') in (None, '', _DEV_SECRET):
            raise ValueError("SECRET_KEY must be set in production")
        if app.config.get('JWT_SECRET_KEY') in (None, '', _DEV_JWT_SECRET):
            raise ValueError("JWT_SECRET_KEY must be set in production")
        if not app.config.get('SQLALCHEMY_DATABASE_URI'):
            raise ValueError("DATABASE_URL must be set in production")


class TestingConfig(BaseConfig):
    DEBUG = True
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    RATELIMIT_ENABLED = False
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=5)
    MAIL_SERVER = ''
    FRONTEND_URL = 'http://frontend.test'


config_by_name = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig,
}


# ==========================================
# JOB SOURCES
# ==========================================
#
# Every source uses an official API or a feed the site publishes for reuse.
# Sources that need a key or an account stay off until it is set.
# The scrapers that pretended to be a web browser (Playwright, sitemap and
# HTML guessing) were removed; see docs/SOURCES.md.

RELIEFWEB_APPNAME = os.getenv('RELIEFWEB_APPNAME', '').strip()

COUNTRY_NAMES = {
    'UG': 'Uganda',
    'KE': 'Kenya',
    'TZ': 'Tanzania',
    'RW': 'Rwanda',
}

JOB_SOURCES = {
    # ReliefWeb (UN OCHA) official API, v2. Needs an approved appname:
    # request one at https://apidoc.reliefweb.int/ and set RELIEFWEB_APPNAME.
    'reliefweb_ug': {
        'type': 'reliefweb',
        'enabled': bool(RELIEFWEB_APPNAME),
        'country': 'UG',
        'label': 'ReliefWeb',
        'description': 'UN, NGO and development jobs in Uganda (ReliefWeb API)',
        'params': {'country_iso3': 'uga'},
    },
    'reliefweb_ke': {
        'type': 'reliefweb',
        'enabled': bool(RELIEFWEB_APPNAME),
        'country': 'KE',
        'label': 'ReliefWeb Kenya',
        'description': 'UN, NGO and development jobs in Kenya (ReliefWeb API)',
        'params': {'country_iso3': 'ken'},
    },
    'reliefweb_tz': {
        'type': 'reliefweb',
        'enabled': bool(RELIEFWEB_APPNAME),
        'country': 'TZ',
        'label': 'ReliefWeb Tanzania',
        'description': 'UN, NGO and development jobs in Tanzania (ReliefWeb API)',
        'params': {'country_iso3': 'tza'},
    },
    # Public RSS feeds published by the job boards themselves.
    'unjobs_ug': {
        'type': 'rss',
        'enabled': _env_bool('SOURCE_UNJOBS_ENABLED', True),
        'country': 'UG',
        'label': 'UN Jobs',
        'description': 'UN system vacancies in Kampala and Uganda (UNjobs RSS)',
        'params': {
            'urls': [
                'https://unjobs.org/duty_stations/kampala.rss',
                'https://unjobs.org/tags/uganda.rss',
            ],
            'default_location': 'Kampala, Uganda',
            'title_company_separator': ' - ',
        },
    },
    'jobweb_ug': {
        'type': 'rss',
        'enabled': _env_bool('SOURCE_JOBWEB_ENABLED', True),
        'country': 'UG',
        'label': 'Jobweb Uganda',
        'description': 'Uganda job board (site RSS feed)',
        'params': {
            'urls': ['https://jobwebuganda.com/feed/'],
            'default_location': 'Uganda',
        },
    },
    'brightermonday_ug': {
        'type': 'rss',
        'enabled': _env_bool('SOURCE_BRIGHTERMONDAY_ENABLED', True),
        'country': 'UG',
        'label': 'BrighterMonday',
        'description': 'BrighterMonday Uganda (site RSS feed, if published)',
        'params': {
            'urls': ['https://www.brightermonday.co.ug/jobs/feed/'],
            'default_location': 'Uganda',
        },
    },
    # Remotive public API. Its terms ask for attribution and a link back, at
    # most ~4 fetches a day, and forbid using its jobs to collect signups or
    # emails, so it is off unless you choose to switch it on.
    'remotive': {
        'type': 'remotive',
        'enabled': _env_bool('SOURCE_REMOTIVE_ENABLED', False),
        'country': None,
        'label': 'Remotive',
        'description': 'Remote jobs open to Africa or worldwide (Remotive API)',
        'params': {'category': os.getenv('REMOTIVE_CATEGORY', '')},
        'min_interval_hours': 6,
        'exclude_from_alerts': True,
    },
}

# Company career pages hosted on Greenhouse or Lever expose official public
# JSON APIs. List the board/company slugs to follow, e.g.
#   GREENHOUSE_BOARDS=andela:KE,flutterwave
#   LEVER_COMPANIES=safeboda:UG
# An optional ":CC" suffix sets the country for that company's jobs.
for _entry in _env_list('GREENHOUSE_BOARDS'):
    _slug, _, _cc = _entry.partition(':')
    JOB_SOURCES[f'greenhouse_{_slug.lower()}'] = {
        'type': 'greenhouse',
        'enabled': True,
        'country': _cc.upper() or None,
        'label': f'{_slug} careers',
        'description': f'{_slug} jobs from its Greenhouse job board',
        'params': {'board': _slug},
    }

for _entry in _env_list('LEVER_COMPANIES'):
    _slug, _, _cc = _entry.partition(':')
    JOB_SOURCES[f'lever_{_slug.lower()}'] = {
        'type': 'lever',
        'enabled': True,
        'country': _cc.upper() or None,
        'label': f'{_slug} careers',
        'description': f'{_slug} jobs from its Lever job board',
        'params': {'company': _slug},
    }

# Labels for sources that older versions of JobScout stored jobs under.
LEGACY_SOURCE_LABELS = {
    'newvision_ug': 'New Vision',
    'ngorecruitment': 'Devex',
    'csc_ug': 'Uganda Jobline',
    'dailymonitor_ug': 'Daily Monitor',
    'myjobs_ug': 'Fuzu Uganda',
    'brightermonday_ke': 'BrighterMonday Kenya',
    'fuzu_ke': 'Fuzu Kenya',
    'sample': 'Sample data',
}

# Country of each legacy source, used to backfill Job.country.
LEGACY_SOURCE_COUNTRIES = {
    'newvision_ug': 'UG', 'ngorecruitment': 'UG', 'csc_ug': 'UG',
    'dailymonitor_ug': 'UG', 'myjobs_ug': 'UG',
    'brightermonday_ke': 'KE', 'fuzu_ke': 'KE',
}


def source_label(source_name: str) -> str:
    cfg = JOB_SOURCES.get(source_name)
    if cfg:
        return cfg.get('label') or source_name
    return LEGACY_SOURCE_LABELS.get(source_name, source_name)


# ==========================================
# FILTERS
# ==========================================

# Jobs matching any of these are dropped as spam.
NEGATIVE_KEYWORDS = [
    'casino', 'gambling', 'poker', 'betting',
    'make money fast', 'earn from home', 'mlm', 'pyramid scheme',
    'registration fee', 'pay to apply',
]

# A remote job is kept only if its location restriction allows East Africa.
REMOTE_ALLOWED_LOCATION_TERMS = [
    'worldwide', 'anywhere', 'global', 'africa', 'emea', 'uganda', 'kenya',
    'tanzania', 'rwanda', 'east africa',
]

LOCATION_HINTS = {
    'UG': ['uganda', 'kampala', 'entebbe', 'jinja', 'mbarara', 'gulu', 'arua',
           'lira', 'mbale', 'masaka', 'soroti', 'fort portal', 'hoima', 'kabale'],
    'KE': ['kenya', 'nairobi', 'mombasa', 'kisumu', 'eldoret', 'nakuru', 'kakuma'],
    'TZ': ['tanzania', 'dar es salaam', 'arusha', 'dodoma', 'mwanza', 'zanzibar'],
    'RW': ['rwanda', 'kigali'],
}


# ==========================================
# WORKER CONFIG
# ==========================================

WORKER_CONFIG = {
    'REQUEST_TIMEOUT': int(os.getenv('SCRAPER_TIMEOUT', '30')),   # seconds
    'REQUEST_DELAY': float(os.getenv('SCRAPER_DELAY', '2')),      # seconds between sources
    'STALE_THRESHOLD_DAYS': 60,      # skip jobs posted longer ago than this
    'JOB_TTL_DAYS': int(os.getenv('JOB_TTL_DAYS', '45')),  # expiry when a source gives no closing date
    # An honest User-Agent so site owners can see who is calling and how to
    # reach you. Set SCRAPER_CONTACT to your site or email.
    'USER_AGENT': 'JobScoutBot/2.0 (+{})'.format(
        os.getenv('SCRAPER_CONTACT', 'https://github.com/AmosQuety/jobscout')
    ),
}

import os
from datetime import timedelta


class BaseConfig:
    """Base configuration"""
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'dev-jwt-secret-change-in-production')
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

    CORS_ORIGINS = os.getenv('CORS_ORIGINS', '').split(',')

    RATELIMIT_STORAGE_URI = os.getenv('REDIS_URL', 'memory://')
    RATELIMIT_DEFAULT = '200 per day;50 per hour'

    CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/0')
    CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')

    SENTRY_DSN = os.getenv('SENTRY_DSN', None)


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    TESTING = False
    SQLALCHEMY_DATABASE_URI = os.getenv(
        'DATABASE_URL',
        'sqlite:///jobs.db'
    )
    # Use memory storage for rate limiting in dev (no Redis needed)
    RATELIMIT_STORAGE_URI = 'memory://'
    RATELIMIT_ENABLED = True


class ProductionConfig(BaseConfig):
    DEBUG = False
    TESTING = False
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL')
    RATELIMIT_STORAGE_URI = os.getenv('REDIS_URL', 'memory://')

    # Enforce strong secret keys in production
    @classmethod
    def init_app(cls, app):
        if cls.SECRET_KEY == 'dev-secret-key-change-in-production':
            raise ValueError("SECRET_KEY must be set in production")
        if cls.JWT_SECRET_KEY == 'dev-jwt-secret-change-in-production':
            raise ValueError("JWT_SECRET_KEY must be set in production")


class TestingConfig(BaseConfig):
    DEBUG = True
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    RATELIMIT_ENABLED = False
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=5)


config_by_name = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig,
}


# ==========================================
# JOB SOURCES CONFIG
# ==========================================

JOB_SOURCES = {
    'brightermonday_ug': {
        'type': 'scrape',
        'enabled': True,
        'country': 'UG',
        'country_name': 'Uganda',
        'description': 'BrighterMonday Uganda - primary Uganda job board',
    },
    'reliefweb_ug': {
        'type': 'api',
        'enabled': True,
        'country': 'UG',
        'country_name': 'Uganda',
        'description': 'ReliefWeb Uganda - UN/NGO/development sector jobs (open API)',
    },
    'newvision_ug': {
        'type': 'scrape',
        'enabled': True,
        'country': 'UG',
        'country_name': 'Uganda',
        'description': 'New Vision Uganda - newspaper job listings',
    },
    'jobweb_ug': {
        'type': 'scrape',
        'enabled': True,
        'country': 'UG',
        'country_name': 'Uganda',
        'description': 'Jobweb Uganda - dedicated Uganda job board',
    },
    'ngorecruitment': {
        'type': 'rss',
        'enabled': True,
        'country': 'UG',
        'country_name': 'Uganda',
        'description': 'Impactpool (Uganda-filtered) - NGO/development roles',
    },
    'unjobs_ug': {
        'type': 'rss',
        'enabled': True,
        'country': 'UG',
        'country_name': 'Uganda',
        'description': 'UNJobs Kampala/Uganda feeds',
    },
    'csc_ug': {
        'type': 'scrape',
        'enabled': True,
        'country': 'UG',
        'country_name': 'Uganda',
        'description': 'Uganda civil/public service vacancies',
    },
    'dailymonitor_ug': {
        'type': 'rss',
        'enabled': True,
        'country': 'UG',
        'country_name': 'Uganda',
        'description': 'DevNetJobs Uganda-filtered opportunities',
    },
    'myjobs_ug': {
        'type': 'scrape',
        'enabled': True,
        'country': 'UG',
        'country_name': 'Uganda',
        'description': 'Fuzu Uganda listings',
    },

    # Other countries (initial expansion)
    'brightermonday_ke': {
        'type': 'scrape',
        'enabled': True,
        'country': 'KE',
        'country_name': 'Kenya',
        'description': 'BrighterMonday Kenya listings',
    },
    'fuzu_ke': {
        'type': 'scrape',
        'enabled': True,
        'country': 'KE',
        'country_name': 'Kenya',
        'description': 'Fuzu Kenya listings',
    },
    'reliefweb_ke': {
        'type': 'api',
        'enabled': True,
        'country': 'KE',
        'country_name': 'Kenya',
        'description': 'ReliefWeb Kenya - NGO/development sector jobs',
    },
    'reliefweb_tz': {
        'type': 'api',
        'enabled': True,
        'country': 'TZ',
        'country_name': 'Tanzania',
        'description': 'ReliefWeb Tanzania - NGO/development sector jobs',
    },
}


# ==========================================
# KEYWORD FILTERS
# ==========================================

POSITIVE_KEYWORDS = [
    # Tech roles
    'developer', 'engineer', 'programmer', 'software', 'frontend', 'backend',
    'fullstack', 'full-stack', 'full stack', 'mobile', 'android', 'ios',
    'devops', 'data', 'analyst', 'machine learning', 'ai', 'artificial intelligence',
    'cloud', 'aws', 'azure', 'gcp', 'python', 'javascript', 'java', 'php',
    'react', 'node', 'django', 'flask', 'api', 'database', 'sql', 'mongodb',
    'cybersecurity', 'security', 'network', 'sysadmin', 'system administrator',

    # Business & Finance
    'accountant', 'finance', 'financial', 'auditor', 'procurement',
    'banking', 'microfinance', 'credit', 'loans', 'investment',

    # Management
    'manager', 'director', 'officer', 'coordinator', 'supervisor',
    'head of', 'chief', 'vp', 'vice president', 'team lead',

    # NGO / Development sector (common in Uganda)
    'project', 'program', 'monitoring', 'evaluation', 'M&E',
    'field officer', 'community', 'outreach', 'ngo', 'unicef', 'usaid',
    'world bank', 'undp', 'who', 'health', 'education', 'agriculture',

    # Other common Uganda roles
    'driver', 'nurse', 'doctor', 'teacher', 'lecturer', 'consultant',
    'sales', 'marketing', 'customer service', 'logistics', 'supply chain',
    'human resources', 'hr', 'receptionist', 'secretary', 'administrator',
]

NEGATIVE_KEYWORDS = [
    # Gambling / adult content
    'casino', 'gambling', 'poker', 'betting',
    # Country-specific high-barrier roles
    'us only', 'uk only', 'eu only', 'canada only',
    # Spam patterns
    'make money fast', 'earn from home', 'mlm', 'pyramid',
]

PRIORITY_LOCATIONS = [
    'kampala', 'entebbe', 'jinja', 'mbarara', 'gulu', 'fort portal',
    'mbale', 'lira', 'arua', 'soroti', 'masaka', 'uganda',
    'nairobi', 'kenya', 'east africa', 'remote', 'anywhere',
]


# ==========================================
# WORKER CONFIG
# ==========================================

WORKER_CONFIG = {
    'REQUEST_TIMEOUT': 30,       # seconds
    'REQUEST_DELAY': 2,          # seconds between source fetches
    'STALE_THRESHOLD_DAYS': 60,  # skip jobs older than this
    'USER_AGENTS': [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
        '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
        '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 '
        '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    ],
}

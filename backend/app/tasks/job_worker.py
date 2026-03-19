# app/tasks/job_worker.py - Celery-based job scraping worker
import os
import sys
import logging
import time
import random
from datetime import datetime, timedelta, timezone
from typing import List, Dict
import feedparser
from dateutil import parser
import requests
import re

# Add project root to path to resolve imports when running as a script
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app import create_app, db
from app.models import Job, JobFetchLog
from app.scrapers.uganda_scrapers import get_scraper
from config import (
    JOB_SOURCES, 
    POSITIVE_KEYWORDS, 
    NEGATIVE_KEYWORDS,
    PRIORITY_LOCATIONS,
    WORKER_CONFIG
)
from app.extensions import celery

logger = logging.getLogger(__name__)


# ==========================================
# FILTERING & RELEVANCE LOGIC
# ==========================================

def is_relevant(title: str, description: str, location: str = '') -> bool:
    """
    Check if job is relevant based on keywords and location
    """
    text = (title + " " + description + " " + location).lower()
    
    # Compile regex patterns for performance
    positive_pattern = re.compile(r'\b(' + '|'.join([re.escape(k) for k in POSITIVE_KEYWORDS]) + r')\b')
    negative_pattern = re.compile(r'\b(' + '|'.join([re.escape(k) for k in NEGATIVE_KEYWORDS]) + r')\b')
    
    # Check for negative keywords first (exclusions)
    if negative_pattern.search(text):
        return False
    
    # Check for positive keywords
    if positive_pattern.search(text):
        return True
    
    # Check for priority locations configured for this platform
    location_pattern = re.compile(r'\b(' + '|'.join([re.escape(k) for k in PRIORITY_LOCATIONS]) + r')\b', re.I)
    if location_pattern.search(text):
        return True
    
    return False


def filter_by_location_reality(job_data: Dict, source_country: str = '') -> bool:
    """
    Filter jobs that are realistically accessible for the source market.
    """
    text = (job_data.get('title', '') + " " + 
            job_data.get('description', '') + " " + 
            job_data.get('location', '')).lower()

    source_country = (source_country or '').upper()
    country_indicators = {
        'UG': ['uganda', 'kampala', 'entebbe', 'jinja', 'mbarara', 'gulu'],
        'KE': ['kenya', 'nairobi', 'mombasa', 'kisumu', 'eldoret'],
        'TZ': ['tanzania', 'dar es salaam', 'arusha', 'dodoma', 'mwanza'],
    }
    
    # Must have remote or Uganda/East Africa
    good_indicators = ['remote', 'anywhere', 'africa', 'east africa']
    good_indicators.extend(country_indicators.get(source_country, []))
    if any(indicator in text for indicator in good_indicators):
        return True
    
    # Exclude jobs that clearly require relocation
    blocking_terms = [
        'must be located in', 'must be based in', 'must relocate',
        'on-site only', 'no remote', 'office based', 'must have work authorization',
        'us citizen', 'eu citizen', 'eligible to work in'
    ]
    
    if any(term in text for term in blocking_terms):
        return False

    # For curated country-specific sources, allow entries even when location text is sparse.
    return source_country in country_indicators


def is_stale(pub_date: datetime, threshold_days: int = WORKER_CONFIG['STALE_THRESHOLD_DAYS']) -> bool:
    """Check if job is too old"""
    threshold = datetime.now(timezone.utc) - timedelta(days=threshold_days)
    return pub_date < threshold


# ==========================================
# RSS FEED PROCESSING
# ==========================================

def process_rss_feed(source_name: str, url: str, source_country: str = '') -> List[Dict]:
    """
    Process an RSS feed and extract job data
    """
    logger.info(f"Processing RSS feed: {source_name}")
    
    try:
        # Fetch feed with random User-Agent
        headers = {
            'User-Agent': random.choice(WORKER_CONFIG['USER_AGENTS'])
        }
        response = requests.get(
            url, 
            headers=headers, 
            timeout=WORKER_CONFIG['REQUEST_TIMEOUT']
        )  # nosec B113
        response.raise_for_status()
        
        feed = feedparser.parse(response.content)
        
        if feed.bozo:
            logger.warning(f"Malformed feed from {source_name}: {feed.bozo_exception}")
        
        jobs = []
        for entry in feed.entries:
            try:
                # Parse publication date
                try:
                    pub_date = parser.parse(entry.published).astimezone(timezone.utc)
                except (parser.ParserError, TypeError, KeyError, AttributeError):
                    pub_date = datetime.now(timezone.utc)
                
                # Skip stale jobs
                if is_stale(pub_date):
                    continue
                
                # Extract company and title
                company, clean_title = extract_company_and_title(entry, source_name)
                
                # Get description
                description = entry.get('summary', '') or entry.get('description', '')
                
                # Get location
                location = entry.get('location', '') or extract_location_from_text(clean_title + " " + description)
                
                job_data = {
                    'title': clean_title,
                    'company': company,
                    'link': entry.link,
                    'description': description,
                    'location': location,
                    'pub_date': pub_date,
                    'source': source_name,
                }
                
                # Apply relevance filters with explicit string casting for type safety
                title_str = str(job_data.get('title', ''))
                desc_str = str(job_data.get('description', ''))
                loc_str = str(job_data.get('location', ''))

                if is_relevant(title_str, desc_str, loc_str):
                    # Market-aware location filter
                    if filter_by_location_reality(job_data, source_country=source_country):
                        jobs.append(job_data)
                
            except Exception as e:
                logger.error(f"Error processing RSS entry from {source_name}: {e}")
                continue
        
        logger.info(f"Extracted {len(jobs)} relevant jobs from {source_name}")
        return jobs
        
    except Exception as e:
        logger.error(f"Failed to process RSS feed {source_name}: {e}")
        return []


def extract_company_and_title(entry, source):
    """Extract company name and clean title from feed entry"""
    original_title = entry.get("title", "")
    clean_title = original_title
    company = "N/A"
    
    # Check for dedicated company field
    if 'company' in entry and entry.get('company'):
        return entry['company'], clean_title
    
    # Source-specific extraction
    if source == 'weworkremotely':
        if ':' in original_title:
            parts = original_title.split(':', 1)
            company = parts[0].strip()
            clean_title = parts[1].strip()
            return company, clean_title
    
    elif source == 'remoteok':
        if 'description' in entry:
            match = re.search(r"at\s+([\w\s&]+?)\s*(\(|-|,|\.)", entry['description'])
            if match:
                company = match.group(1).strip()
                return company, clean_title
    
    # Check author field
    if 'author' in entry and entry.get('author'):
        company = entry['author']
        return company, clean_title
    
    return company, clean_title


def extract_location_from_text(text: str) -> str:
    """Extract location from text"""
    # Priority locations for Uganda
    locations = [
        'Kampala', 'Entebbe', 'Jinja', 'Mbarara', 'Gulu', 'Uganda',
        'Nairobi', 'Kenya', 'Remote', 'Anywhere'
    ]
    
    text_lower = text.lower()
    for loc in locations:
        if loc.lower() in text_lower:
            return loc
    
    return 'Remote'


# ==========================================
# CELERY TASKS
# ==========================================

@celery.task(bind=True, name='app.tasks.fetch_jobs_from_source')
def fetch_jobs_from_source(self, source_name: str, source_config: Dict):
    """
    Celery task to fetch jobs from a single source
    """
    start_time = time.time()
    app = create_app()
    
    with app.app_context():
        logger.info(f"Starting job fetch from {source_name}")
        
        fetch_log = JobFetchLog(
            source=source_name,
            fetch_date=datetime.now(timezone.utc),
            status='running'
        )
        
        try:
            jobs = []
            source_type = source_config.get('type', 'scrape')
            source_country = source_config.get('country', '')
            
            if source_type == 'rss':
                rss_url = source_config.get('url')
                if rss_url:
                    jobs = process_rss_feed(source_name, rss_url, source_country=source_country)
                else:
                    scraper = get_scraper(source_name)
                    if scraper:
                        scraped_jobs = scraper.scrape()
                        for job_data in scraped_jobs:
                            # Use explicit string casting for type safety
                            t_str = str(job_data.get('title', ''))
                            d_str = str(job_data.get('description', ''))
                            l_str = str(job_data.get('location', ''))
                            
                            if is_relevant(t_str, d_str, l_str):
                                if filter_by_location_reality(job_data, source_country=source_country):
                                    jobs.append(job_data)
            
            elif source_type in {'scrape', 'api'}:
                scraper = get_scraper(source_name)
                if scraper:
                    scraped_jobs = scraper.scrape()
                    # Apply same filters as RSS
                    for job_data in scraped_jobs:
                        # Use explicit string casting for type safety
                        t_str = str(job_data.get('title', ''))
                        d_str = str(job_data.get('description', ''))
                        l_str = str(job_data.get('location', ''))

                        if is_relevant(t_str, d_str, l_str):
                            if filter_by_location_reality(job_data, source_country=source_country):
                                jobs.append(job_data)

            else:
                scraper = get_scraper(source_name)
                if scraper:
                    scraped_jobs = scraper.scrape()
                    for job_data in scraped_jobs:
                        # Use explicit string casting for type safety
                        t_str = str(job_data.get('title', ''))
                        d_str = str(job_data.get('description', ''))
                        l_str = str(job_data.get('location', ''))

                        if is_relevant(t_str, d_str, l_str):
                            if filter_by_location_reality(job_data, source_country=source_country):
                                jobs.append(job_data)
            
            # Add jobs to database
            jobs_added = 0
            for job_data in jobs:
                # Check if job already exists
                existing = Job.query.filter_by(link=job_data['link']).first()
                if not existing:
                    # Set default expiry date (30 days from pub_date or now)
                    if not job_data.get('expiry_date'):
                        base_date = job_data.get('pub_date') or datetime.now(timezone.utc)
                        job_data['expiry_date'] = base_date + timedelta(days=30)
                    
                    new_job = Job(**job_data)
                    db.session.add(new_job)
                    jobs_added += 1
            
            db.session.commit()
            
            # Update fetch log
            duration = time.time() - start_time
            fetch_log.jobs_found = len(jobs)
            fetch_log.jobs_added = jobs_added
            fetch_log.status = 'success'
            fetch_log.duration_seconds = duration
            
            db.session.add(fetch_log)
            db.session.commit()
            
            logger.info(f"Successfully fetched {jobs_added} new jobs from {source_name} in {duration:.2f}s")
            
            return {
                'source': source_name,
                'jobs_found': len(jobs),
                'jobs_added': jobs_added,
                'duration': duration
            }
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error fetching jobs from {source_name}: {e}", exc_info=True)
            
            # Update fetch log
            fetch_log.status = 'failed'
            fetch_log.error_message = str(e)
            fetch_log.duration_seconds = time.time() - start_time
            
            db.session.add(fetch_log)
            db.session.commit()
            
            raise


@celery.task(name='app.tasks.fetch_all_jobs')
def fetch_all_jobs():
    """
    Celery task to fetch jobs from all enabled sources
    """
    app = create_app()
    
    with app.app_context():
        logger.info("Starting job fetch from all sources")
        
        results = []
        for source_name, source_config in JOB_SOURCES.items():
            if not source_config.get('enabled', True):
                logger.info(f"Skipping disabled source: {source_name}")
                continue
            
            # Dispatch task for each source
            result = fetch_jobs_from_source.delay(source_name, source_config)
            results.append(result)
            
            # Rate limiting between sources
            time.sleep(WORKER_CONFIG['REQUEST_DELAY'])
        
        logger.info(f"Dispatched {len(results)} job fetch tasks")
        return {'tasks_dispatched': len(results)}


@celery.task(name='app.tasks.cleanup_old_jobs')
def cleanup_old_jobs(days: int = 90):
    """
    Celery task to deactivate old jobs
    """
    app = create_app()
    
    with app.app_context():
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
        
        old_jobs = Job.query.filter(
            Job.is_active == True,
            Job.pub_date < cutoff_date
        ).all()
        
        count = 0
        for job in old_jobs:
            job.is_active = False
            count += 1
        
        db.session.commit()
        logger.info(f"Deactivated {count} jobs older than {days} days")
        
        return {'jobs_deactivated': count}


# ==========================================
# CELERY BEAT SCHEDULE (Periodic Tasks)
# ==========================================

celery.conf.beat_schedule = {
    'fetch-jobs-every-hour': {
        'task': 'app.tasks.fetch_all_jobs',
        'schedule': 3600.0,  # Every hour
    },
    'cleanup-old-jobs-daily': {
        'task': 'app.tasks.cleanup_old_jobs',
        'schedule': 86400.0,  # Every 24 hours
        'kwargs': {'days': 90}
    },
}
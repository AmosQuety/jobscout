"""Helpers that turn messy source data into clean, comparable values."""
import hashlib
import re
import unicodedata
from datetime import datetime, timezone
from typing import Optional

from bs4 import BeautifulSoup
from dateutil import parser as date_parser

from config import LOCATION_HINTS

_WS = re.compile(r'[ \t\r\f\v]+')
_BLANK_LINES = re.compile(r'\n{3,}')

_BLOCK_TAGS = {'p', 'div', 'br', 'li', 'ul', 'ol', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
               'tr', 'table', 'section', 'article', 'blockquote'}


def clean_text(text: Optional[str]) -> str:
    """Collapse all whitespace to single spaces."""
    if not text:
        return ''
    return re.sub(r'\s+', ' ', str(text)).strip()


def html_to_text(html: Optional[str], max_length: int = 20000) -> str:
    """Convert an HTML job description into readable plain text.

    Paragraphs and list items keep their line breaks, so the description still
    reads well when shown with ``white-space: pre-wrap``. Scripts, styles and
    every tag are removed, which also makes the text safe to display.
    """
    if not html:
        return ''
    soup = BeautifulSoup(str(html), 'html.parser')
    for bad in soup(['script', 'style', 'noscript', 'iframe']):
        bad.decompose()
    for li in soup.find_all('li'):
        li.insert_before('\n• ')
    for tag in soup.find_all(_BLOCK_TAGS):
        tag.insert_after('\n')
    text = soup.get_text()
    lines = [_WS.sub(' ', line).strip() for line in text.split('\n')]
    text = '\n'.join(lines)
    text = _BLANK_LINES.sub('\n\n', text).strip()
    if len(text) > max_length:
        text = text[:max_length].rsplit(' ', 1)[0] + '…'
    return text


def parse_datetime(value) -> Optional[datetime]:
    """Parse a date string (or datetime) into an aware UTC datetime, or None."""
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = date_parser.parse(str(value))
        except (ValueError, OverflowError, TypeError):
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


_JOB_TYPE_PATTERNS = [
    ('Internship', re.compile(r'\b(intern(ship)?|attachment|trainee|graduate trainee)\b', re.I)),
    ('Volunteer', re.compile(r'\b(volunteer(ing)?|unv)\b', re.I)),
    ('Consultancy', re.compile(r'\b(consultan(cy|t))\b', re.I)),
    ('Part-time', re.compile(r'\bpart[\s_-]?time\b', re.I)),
    ('Contract', re.compile(r'\b(contract(or)?|fixed[\s_-]?term|temporary|freelance)\b', re.I)),
    ('Full-time', re.compile(r'\b(full[\s_-]?time|permanent)\b', re.I)),
]

JOB_TYPES = ['Full-time', 'Part-time', 'Contract', 'Internship', 'Consultancy', 'Volunteer']


def normalize_job_type(raw: Optional[str], title: str = '') -> Optional[str]:
    """Map the many ways sources spell job types onto one small set.

    The source's own type wins; the title is only a fallback.
    """
    for candidate in (raw or '', title or ''):
        if not candidate:
            continue
        for label, pattern in _JOB_TYPE_PATTERNS:
            if pattern.search(candidate):
                return label
    # ReliefWeb calls ordinary vacancies simply "Job".
    if raw and raw.strip().lower() == 'job':
        return 'Full-time'
    return None


_REMOTE = re.compile(r'\b(remote|work from home|home[\s-]?based|anywhere|telecommut\w*)\b', re.I)


def looks_remote(*texts: str) -> bool:
    return any(_REMOTE.search(t or '') for t in texts)


def detect_country(*texts: str) -> Optional[str]:
    """Guess an East African country code from location or title text."""
    blob = ' '.join(t or '' for t in texts).lower()
    for code, terms in LOCATION_HINTS.items():
        for term in terms:
            if re.search(r'\b' + re.escape(term) + r'\b', blob):
                return code
    return None


def _norm_for_hash(value: Optional[str]) -> str:
    value = unicodedata.normalize('NFKD', value or '').encode('ascii', 'ignore').decode()
    value = value.lower()
    value = re.sub(r'\b(ltd|limited|inc|plc|co|company|the|uganda|kenya|tanzania)\b', ' ', value)
    return re.sub(r'[^a-z0-9]+', '', value)


def job_fingerprint(title: str, company: Optional[str], country: Optional[str]) -> str:
    """A key that is the same for one vacancy posted on several boards."""
    key = '|'.join([_norm_for_hash(title), _norm_for_hash(company), (country or '').upper()])
    return hashlib.sha1(key.encode()).hexdigest()

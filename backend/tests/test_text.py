from datetime import timezone

from app.utils.text import (
    detect_country,
    html_to_text,
    job_fingerprint,
    looks_remote,
    normalize_job_type,
    parse_datetime,
)


def test_html_to_text_keeps_structure_and_drops_tags():
    html = ('<p>We are hiring.</p><ul><li>Python</li><li>SQL</li></ul>'
            '<script>alert(1)</script><p>Apply &amp; join</p>')
    text = html_to_text(html)
    assert '<' not in text and 'alert' not in text
    assert 'We are hiring.' in text
    assert '• Python' in text and '• SQL' in text
    assert 'Apply & join' in text


def test_html_to_text_truncates():
    text = html_to_text('word ' * 10000, max_length=100)
    assert len(text) <= 101 and text.endswith('…')


def test_normalize_job_type():
    assert normalize_job_type('full_time') == 'Full-time'
    assert normalize_job_type('Part Time') == 'Part-time'
    assert normalize_job_type('Consultancy') == 'Consultancy'
    assert normalize_job_type('Job') == 'Full-time'
    assert normalize_job_type(None, 'Graduate Trainee - Finance') == 'Internship'
    assert normalize_job_type(None, 'Accountant') is None


def test_detect_country_and_remote():
    assert detect_country('Gulu, Uganda') == 'UG'
    assert detect_country('Nairobi') == 'KE'
    assert detect_country('Dar es Salaam') == 'TZ'
    assert detect_country('Berlin') is None
    assert looks_remote('Remote (Africa)')
    assert not looks_remote('Kampala')


def test_fingerprint_ignores_noise():
    a = job_fingerprint('Software Engineer', 'MTN Uganda Ltd', 'UG')
    b = job_fingerprint('software  engineer!', 'MTN', 'ug')
    c = job_fingerprint('Software Engineer', 'Airtel', 'UG')
    assert a == b
    assert a != c


def test_parse_datetime():
    dt = parse_datetime('2026-12-01T10:00:00+03:00')
    assert dt.tzinfo == timezone.utc and dt.hour == 7
    assert parse_datetime('not a date') is None
    assert parse_datetime(None) is None
    assert parse_datetime('2026-12-01').tzinfo == timezone.utc

# app/__init__.py - Application Factory Pattern
import os
import logging
from flask import Flask, jsonify
from flask_cors import CORS
from flask_migrate import Migrate

from config import config_by_name
from app.models import db, bcrypt
from app.extensions import jwt, limiter, celery, init_celery


def create_app(config_name=None):
    """
    Application factory pattern
    """
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'development')
    
    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    # Enforce production hardening
    if config_name == 'production':
        cfg = config_by_name['production']
        if hasattr(cfg, 'init_app'):
            cfg.init_app(app)

    # Initialize extensions
    db.init_app(app)
    bcrypt.init_app(app)
    jwt.init_app(app)
    limiter.init_app(app)
    
    # Initialize Celery
    init_celery(app, celery)
    
    # Setup CORS
    origins = app.config.get('CORS_ORIGINS', [])
    # Reject empty or wildcard origins in production
    if config_name == 'production':
        effective = [o for o in origins if o.strip()]
        if not effective:
            raise RuntimeError(
                'CORS_ORIGINS must be set in production. '
                'Example: https://jobscout.ug'
            )
    CORS(app, resources={
        r"/api/*": {
            "origins": origins,
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"]
        }
    })
    
    # Setup migrations
    Migrate(app, db)
    
    # Register blueprints
    from app.routes.auth import auth_bp
    from app.routes.jobs import jobs_bp
    from app.routes.admin import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(jobs_bp)
    app.register_blueprint(admin_bp)
    
    # Register error handlers
    register_error_handlers(app)
    
    # Setup logging
    setup_logging(app)
    
    # Initialize Sentry (if configured)
    if app.config.get('SENTRY_DSN'):
        import sentry_sdk
        from sentry_sdk.integrations.flask import FlaskIntegration
        
        sentry_sdk.init(
            dsn=app.config['SENTRY_DSN'],
            integrations=[FlaskIntegration()],
            environment=config_name,
            traces_sample_rate=0.1
        )
    
    # Deep health check endpoint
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

    @app.after_request
    def add_security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        if not app.debug and not app.testing:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        return response
    
    # API info endpoint
    @app.route('/api/v1')
    def api_info():
        return jsonify({
            'name': 'JobScout API',
            'version': '1.0.0',
            'description': 'East Africa and remote job aggregation platform',
            'endpoints': {
                'auth': '/api/v1/auth',
                'jobs': '/api/v1/jobs',
                'health': '/health',
                'docs': '/api/v1/docs'
            }
        }), 200
    
    # CLI commands
    register_cli_commands(app)
    
    return app


def register_error_handlers(app):
    """Register error handlers"""
    
    @app.errorhandler(400)
    def bad_request(error):
        return jsonify({
            'error': 'Bad Request',
            'message': str(error)
        }), 400
    
    @app.errorhandler(401)
    def unauthorized(error):
        return jsonify({
            'error': 'Unauthorized',
            'message': 'Authentication required'
        }), 401
    
    @app.errorhandler(403)
    def forbidden(error):
        return jsonify({
            'error': 'Forbidden',
            'message': 'You do not have permission to access this resource'
        }), 403
    
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({
            'error': 'Not Found',
            'message': 'The requested resource was not found'
        }), 404
    
    @app.errorhandler(429)
    def rate_limit_exceeded(error):
        return jsonify({
            'error': 'Rate Limit Exceeded',
            'message': 'Too many requests. Please try again later.'
        }), 429
    
    @app.errorhandler(500)
    def internal_server_error(error):
        db.session.rollback()
        app.logger.error(f'Internal Server Error: {error}', exc_info=True)
        return jsonify({
            'error': 'Internal Server Error',
            'message': 'An unexpected error occurred'
        }), 500
    
    @app.errorhandler(Exception)
    def handle_exception(error):
        db.session.rollback()
        app.logger.error(f'Unhandled Exception: {error}', exc_info=True)
        return jsonify({
            'error': 'Internal Server Error',
            'message': 'An unexpected error occurred'
        }), 500


def setup_logging(app):
    """Setup application logging"""
    if not app.debug and not app.testing:
        # Production logging
        from pythonjsonlogger import jsonlogger
        
        handler = logging.StreamHandler()
        formatter = jsonlogger.JsonFormatter(
            '%(asctime)s %(levelname)s %(name)s %(message)s'
        )
        handler.setFormatter(formatter)
        app.logger.addHandler(handler)
        app.logger.setLevel(logging.INFO)
        app.logger.info('JobScout API startup')


def register_cli_commands(app):
    """Register CLI commands"""
    
    @app.cli.command('init-db')
    def init_db():
        """Initialize the database"""
        db.create_all()
        print('[OK] Database initialized')
    
    @app.cli.command('create-admin')
    def create_admin():
        """Create an admin user"""
        from app.models import User
        
        email = os.getenv('ADMIN_EMAIL', 'admin@jobscout.com')
        password = os.getenv('ADMIN_PASSWORD', 'changeme123')
        
        existing = User.query.filter_by(email=email).first()
        if existing:
            print(f'[SKIP] Admin user {email} already exists')
            return
        
        admin = User(
            email=email,
            first_name='Admin',
            last_name='User',
            is_admin=True
        )
        admin.set_password(password)
        
        db.session.add(admin)
        db.session.commit()
        
        print(f'[OK] Admin user created: {email}')
        print(f'  Password: {password}')
        print('  [!] CHANGE THIS PASSWORD IMMEDIATELY!')
    
    @app.cli.command('seed-jobs')
    def seed_jobs():
        """Seed database with realistic Uganda job data for development/testing"""
        from app.models import Job
        from datetime import datetime, timezone, timedelta

        now = datetime.now(timezone.utc)

        sample_jobs = [
            # --- Tech ---
            {'title': 'Software Developer (Python/Django)', 'company': 'Outbox Uganda', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'brightermonday_ug', 'link': 'https://example.com/jobs/1', 'pub_date': now - timedelta(days=1), 'description': 'Outbox Uganda is looking for a Python/Django developer to build and maintain web applications for our growing portfolio of digital products. You will work in an agile team with designers and product managers.'},
            {'title': 'Frontend Developer (React)', 'company': 'Andela Uganda', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'brightermonday_ug', 'link': 'https://example.com/jobs/2', 'pub_date': now - timedelta(days=2), 'description': 'Join Andela Uganda as a React frontend developer. You will build high-quality user interfaces for global clients. Strong JavaScript skills required.'},
            {'title': 'Mobile Developer (Android)', 'company': 'SafeBoda', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'brightermonday_ug', 'link': 'https://example.com/jobs/3', 'pub_date': now - timedelta(days=3), 'description': 'SafeBoda is hiring an Android developer to work on our ride-hailing app used by millions in Uganda and Kenya. Experience with Kotlin required.'},
            {'title': 'Data Analyst', 'company': 'Yo Uganda Limited', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'brightermonday_ug', 'link': 'https://example.com/jobs/4', 'pub_date': now - timedelta(days=4), 'description': 'Analyze mobile money transaction data to generate business insights. Proficiency in SQL and Excel required. Experience with Python or R is a plus.'},
            {'title': 'IT Support Engineer', 'company': 'MTN Uganda', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'brightermonday_ug', 'link': 'https://example.com/jobs/5', 'pub_date': now - timedelta(days=5), 'description': 'Provide end-user IT support, troubleshoot hardware/software issues, and maintain network infrastructure at MTN Uganda headquarters.'},
            {'title': 'UI/UX Designer', 'company': 'Xente Uganda', 'location': 'Remote', 'job_type': 'Contract', 'source': 'brightermonday_ug', 'link': 'https://example.com/jobs/6', 'pub_date': now - timedelta(days=6), 'description': 'Design intuitive user experiences for Xente\'s fintech platform. Portfolio required. Figma proficiency essential.'},
            {'title': 'DevOps Engineer', 'company': 'Rocket Health', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'brightermonday_ug', 'link': 'https://example.com/jobs/7', 'pub_date': now - timedelta(days=7), 'description': 'Manage CI/CD pipelines, AWS infrastructure, and deployments for Uganda\'s leading telemedicine platform.'},

            # --- Finance / Banking ---
            {'title': 'Credit Officer', 'company': 'DFCU Bank', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'brightermonday_ug', 'link': 'https://example.com/jobs/8', 'pub_date': now - timedelta(days=2), 'description': 'Assess loan applications, conduct credit analysis, and manage a portfolio of SME clients. CPA or ACCA qualification preferred.'},
            {'title': 'Accountant', 'company': 'Stanbic Bank Uganda', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'brightermonday_ug', 'link': 'https://example.com/jobs/9', 'pub_date': now - timedelta(days=3), 'description': 'Prepare financial statements, manage reconciliations, and support month-end close processes at Stanbic Uganda.'},
            {'title': 'Finance Manager', 'company': 'Jumia Uganda', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'newvision_ug', 'link': 'https://example.com/jobs/10', 'pub_date': now - timedelta(days=8), 'description': 'Lead financial planning and analysis for Jumia Uganda\'s operations. CPA required with at least 5 years of experience.'},

            # --- NGO / Development ---
            {'title': 'Project Officer – WASH', 'company': 'World Vision Uganda', 'location': 'Gulu', 'job_type': 'Full-time', 'source': 'reliefweb_ug', 'link': 'https://example.com/jobs/11', 'pub_date': now - timedelta(days=1), 'description': 'Implement water, sanitation and hygiene projects in Northern Uganda. Work with communities to improve access to clean water.'},
            {'title': 'Monitoring & Evaluation Officer', 'company': 'UNICEF Uganda', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'reliefweb_ug', 'link': 'https://example.com/jobs/12', 'pub_date': now - timedelta(days=2), 'description': 'Design M&E frameworks, collect data, and report on program outcomes for UNICEF Uganda\'s health and nutrition programs.'},
            {'title': 'Field Officer – Livelihoods', 'company': 'Action Against Hunger', 'location': 'Arua', 'job_type': 'Full-time', 'source': 'reliefweb_ug', 'link': 'https://example.com/jobs/13', 'pub_date': now - timedelta(days=4), 'description': 'Support refugee households in the West Nile region with cash-based interventions and agricultural livelihood activities.'},
            {'title': 'Communications Officer', 'company': 'UNDP Uganda', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'reliefweb_ug', 'link': 'https://example.com/jobs/14', 'pub_date': now - timedelta(days=5), 'description': 'Manage internal and external communications for UNDP Uganda, including social media, press releases, and stakeholder reports.'},
            {'title': 'Grants Manager', 'company': 'Mercy Corps Uganda', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'reliefweb_ug', 'link': 'https://example.com/jobs/15', 'pub_date': now - timedelta(days=9), 'description': 'Oversee sub-grant management, compliance, and reporting for Mercy Corps Uganda\'s multi-donor portfolio.'},

            # --- Health ---
            {'title': 'Medical Officer', 'company': 'Aga Khan Health Services', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'newvision_ug', 'link': 'https://example.com/jobs/16', 'pub_date': now - timedelta(days=3), 'description': 'Provide outpatient and inpatient medical care at Aga Khan Hospital Kampala. MBChB and full registration with the Uganda Medical and Dental Practitioners Council required.'},
            {'title': 'Nurse – ICU', 'company': 'International Hospital Kampala', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'newvision_ug', 'link': 'https://example.com/jobs/17', 'pub_date': now - timedelta(days=6), 'description': 'Provide high-quality nursing care in the ICU. Diploma in Nursing and valid registration required. ICU experience preferred.'},

            # --- Logistics / Supply Chain ---
            {'title': 'Logistics Officer', 'company': 'WFP Uganda', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'reliefweb_ug', 'link': 'https://example.com/jobs/18', 'pub_date': now - timedelta(days=4), 'description': 'Coordinate food commodity movement, warehouse management, and fleet operations for WFP Uganda\'s humanitarian supply chain.'},
            {'title': 'Procurement Officer', 'company': 'Makerere University', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'newvision_ug', 'link': 'https://example.com/jobs/19', 'pub_date': now - timedelta(days=7), 'description': 'Manage procurement processes in compliance with PPDA regulations. Chartered Institute of Procurement & Supply (CIPS) certification is an advantage.'},

            # --- Sales / Marketing ---
            {'title': 'Sales Representative', 'company': 'Airtel Uganda', 'location': 'Mbarara', 'job_type': 'Full-time', 'source': 'brightermonday_ug', 'link': 'https://example.com/jobs/20', 'pub_date': now - timedelta(days=2), 'description': 'Drive Airtel Uganda SIM card and data product sales in the Mbarara region. Motorcycle and valid riding permit required.'},
            {'title': 'Digital Marketing Specialist', 'company': 'Fenix International', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'brightermonday_ug', 'link': 'https://example.com/jobs/21', 'pub_date': now - timedelta(days=5), 'description': 'Plan and execute digital campaigns for ReadyPay Solar products across Uganda. Google Ads and Meta Ads experience required.'},

            # --- Education ---
            {'title': 'Secondary School Teacher (Mathematics)', 'company': 'Aga Khan Education Services', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'newvision_ug', 'link': 'https://example.com/jobs/22', 'pub_date': now - timedelta(days=10), 'description': 'Teach O and A Level Mathematics. Bachelor\'s degree in Education (Mathematics) and teaching experience required.'},
            {'title': 'University Lecturer – Computer Science', 'company': 'Makerere University', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'newvision_ug', 'link': 'https://example.com/jobs/23', 'pub_date': now - timedelta(days=12), 'description': 'Teach undergraduate and postgraduate Computer Science courses. PhD or MSc with significant research experience required.'},

            # --- HR / Admin ---
            {'title': 'Human Resources Officer', 'company': 'Movit Products Ltd', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'brightermonday_ug', 'link': 'https://example.com/jobs/24', 'pub_date': now - timedelta(days=6), 'description': 'Handle recruitment, performance management, and staff welfare for Movit Products. Degree in Human Resource Management required.'},
            {'title': 'Administrative Assistant', 'company': 'British High Commission Kampala', 'location': 'Kampala', 'job_type': 'Full-time', 'source': 'reliefweb_ug', 'link': 'https://example.com/jobs/25', 'pub_date': now - timedelta(days=8), 'description': 'Provide administrative support to the British High Commission team in Kampala. Excellent written English and organizational skills required.'},
        ]

        added = 0
        for job_data in sample_jobs:
            existing = Job.query.filter_by(link=job_data['link']).first()
            if not existing:
                db.session.add(Job(**job_data))
                added += 1

        db.session.commit()
        print(f'[OK] {added} sample jobs added ({len(sample_jobs) - added} already existed)')
    
    @app.cli.command('scrape-jobs')
    def scrape_jobs():
        """Run all scrapers and save jobs to the database (no Redis/Celery needed)"""
        from app.models import Job
        from config import JOB_SOURCES
        from app.scrapers.uganda_scrapers import get_scraper

        source_names = [
            name for name, cfg in JOB_SOURCES.items()
            if cfg.get('enabled', True)
        ]
        scrapers = [scraper for scraper in (get_scraper(name) for name in source_names) if scraper]

        total_added = 0
        for scraper in scrapers:
            print(f'\nScraping {scraper.source_name}...')
            try:
                jobs = scraper.scrape()
                print(f'  Found {len(jobs)} jobs')
                added = 0
                for job_data in jobs:
                    if not job_data.get('link'):
                        continue
                    existing = Job.query.filter_by(link=job_data['link']).first()
                    if not existing:
                        job = Job(
                            title=job_data.get('title', 'Untitled'),
                            company=job_data.get('company'),
                            location=job_data.get('location'),
                            link=job_data['link'],
                            description=job_data.get('description'),
                            source=job_data.get('source', scraper.source_name),
                            job_type=job_data.get('job_type'),
                            pub_date=job_data.get('pub_date'),
                        )
                        db.session.add(job)
                        added += 1
                db.session.commit()
                print(f'  [OK] Saved {added} new jobs')
                total_added += added
            except Exception as e:
                db.session.rollback()
                print(f'  [FAIL] Error: {e}')

        print(f'\n✓ Done — {total_added} new jobs added to database')

    @app.cli.command('test-scraper')
    def test_scraper():
        """Test configured job scrapers"""
        from config import JOB_SOURCES
        from app.scrapers.uganda_scrapers import get_scraper

        source_names = [
            name for name, cfg in JOB_SOURCES.items()
            if cfg.get('enabled', True)
        ]
        scrapers = [scraper for scraper in (get_scraper(name) for name in source_names) if scraper]
        
        for scraper in scrapers:
            print(f'\nTesting {scraper.source_name}...')
            try:
                jobs = scraper.scrape()
                print(f'[OK] Found {len(jobs)} jobs')
                if jobs:
                    print(f'  Sample: {jobs[0]["title"]} at {jobs[0]["company"]}')
            except Exception as e:
                print(f'[FAIL] Error: {e}')
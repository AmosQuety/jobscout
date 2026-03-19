# JobScout - Uganda Job Aggregation Platform

A production-ready job aggregation platform focused on Ugandan and East African job markets, with support for remote opportunities.

## 🌟 Features

### Core Features
- **Job Aggregation**: Scrapes jobs from Uganda-specific job boards (BrighterMonday, Fuzu, New Vision)
- **Smart Filtering**: Keyword-based filtering focused on relevant tech jobs
- **Location Intelligence**: Prioritizes Uganda/East Africa and realistic remote opportunities
- **Authentication**: JWT-based secure authentication system
- **User Dashboard**: Save jobs, track applications, manage job search
- **RESTful API**: Clean, versioned API with comprehensive endpoints

### Technical Features
- **Production-Ready**: PostgreSQL, Redis, Celery for background tasks
- **Containerized**: Docker & Docker Compose setup
- **Scalable**: Async job scraping with Celery workers
- **Monitored**: Built-in logging, Sentry integration, Flower for Celery monitoring
- **Tested**: Pytest test suite with >80% coverage
- **Rate Limited**: Protection against abuse
- **CORS Enabled**: Ready for frontend integration

## 📋 Prerequisites

- Python 3.11+
- PostgreSQL 15+
- Redis 7+
- Docker & Docker Compose (optional but recommended)

## 🚀 Quick Start

### Option 1: Docker (Recommended)

```bash
# Clone the repository
git clone <your-repo>
cd jobscout

# Copy environment file
cp .env.example .env

# Edit .env with your settings
nano .env

# Build and start all services
docker-compose up -d

# Run migrations
docker-compose exec api flask db upgrade

# Create admin user
docker-compose exec api flask create-admin

# View logs
docker-compose logs -f api
```

Access:
- API: http://localhost:5000
- Flower (Celery Monitor): http://localhost:5555

### Option 2: Local Development

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Setup PostgreSQL and Redis (install separately)

# Copy and configure environment
cp .env.example .env
nano .env

# Initialize database
flask db init
flask db migrate
flask db upgrade

# Create admin user
flask create-admin

# Run development server
python run.py

# In separate terminals, start Celery:
celery -A app.tasks.job_worker.celery worker --loglevel=info
celery -A app.tasks.job_worker.celery beat --loglevel=info
```

## 📁 Project Structure

```
jobscout/
├── app/
│   ├── __init__.py           # Application factory
│   ├── models.py             # Database models
│   ├── extensions.py         # Flask extensions
│   ├── routes/
│   │   ├── auth.py          # Authentication endpoints
│   │   └── jobs.py          # Job endpoints
│   ├── scrapers/
│   │   └── uganda_scrapers.py  # Uganda job board scrapers
│   ├── tasks/
│   │   └── job_worker.py    # Celery tasks
│   └── utils/
│       └── decorators.py    # Custom decorators
├── tests/
│   ├── test_auth.py
│   └── test_jobs.py
├── migrations/              # Database migrations
├── config.py               # Configuration
├── run.py                  # Entry point
├── requirements.txt        # Python dependencies
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

## 🔑 API Endpoints

### Authentication
```
POST   /api/v1/auth/register      - Register new user
POST   /api/v1/auth/login         - Login
POST   /api/v1/auth/refresh       - Refresh token
GET    /api/v1/auth/me            - Get current user
PUT    /api/v1/auth/me            - Update profile
POST   /api/v1/auth/change-password - Change password
POST   /api/v1/auth/logout        - Logout
```

### Jobs
```
GET    /api/v1/jobs               - List jobs (with filters)
GET    /api/v1/jobs/:id           - Get single job
GET    /api/v1/jobs/stats         - Get job statistics
POST   /api/v1/jobs/:id/save      - Save job
DELETE /api/v1/jobs/:id/unsave    - Unsave job
GET    /api/v1/jobs/saved         - Get saved jobs
POST   /api/v1/jobs/:id/apply     - Record application
GET    /api/v1/jobs/applications  - Get applications
PUT    /api/v1/jobs/applications/:id - Update application
```

### Example: Get Jobs with Filters

```bash
curl -X GET "http://localhost:5000/api/v1/jobs?search=python&location=kampala&days=7&page=1&per_page=20" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

### Example: Register User

```bash
curl -X POST http://localhost:5000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "securepass123",
    "first_name": "John",
    "last_name": "Doe"
  }'
```

## 🔧 Configuration

Key environment variables in `.env`:

```bash
# Flask
FLASK_ENV=production
SECRET_KEY=your-secret-key
DEBUG=False

# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/jobscout_db

# JWT
JWT_SECRET_KEY=your-jwt-secret
JWT_ACCESS_TOKEN_EXPIRES=3600

# Redis & Celery
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0

# Job Sources (in config.py)
# Enable/disable sources
# Configure keywords for filtering
```

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/test_auth.py

# Run with verbose output
pytest -v
```

## 📊 Monitoring

### Celery Tasks
Access Flower dashboard: http://localhost:5555
- Monitor task execution
- View task history
- Retry failed tasks

### Application Logs
```bash
# Docker
docker-compose logs -f api

# Local
tail -f logs/app.log
```

### Database
```bash
# Connect to PostgreSQL
docker-compose exec db psql -U jobscout -d jobscout_db

# View job counts
SELECT source, COUNT(*) FROM jobs GROUP BY source;
```

## 🚀 Deployment

### Production Checklist

- [ ] Set strong `SECRET_KEY` and `JWT_SECRET_KEY`
- [ ] Use PostgreSQL (not SQLite)
- [ ] Configure Redis for production
- [ ] Set `FLASK_ENV=production`
- [ ] Enable HTTPS
- [ ] Configure Sentry for error tracking
- [ ] Set up database backups
- [ ] Configure proper CORS origins
- [ ] Use environment variables for all secrets
- [ ] Set up rate limiting with Redis
- [ ] Configure logging to external service
- [ ] Set up monitoring/alerts

### Deploy to Railway (Recommended for Uganda)

```bash
# Install Railway CLI
npm install -g @railway/cli

# Login
railway login

# Initialize project
railway init

# Add PostgreSQL
railway add --plugin postgresql

# Add Redis
railway add --plugin redis

# Deploy
railway up

# Set environment variables
railway variables set SECRET_KEY=xxx
railway variables set JWT_SECRET_KEY=xxx
```

### Deploy to Render

1. Create account at render.com
2. Create PostgreSQL database
3. Create Redis instance
4. Create Web Service:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn -w 4 -b 0.0.0.0:$PORT run:app`
5. Add environment variables
6. Create Background Worker for Celery
7. Deploy!

### Deploy to Heroku

```bash
# Install Heroku CLI
brew install heroku/brew/heroku

# Login
heroku login

# Create app
heroku create jobscout-uganda

# Add PostgreSQL
heroku addons:create heroku-postgresql:mini

# Add Redis
heroku addons:create heroku-redis:mini

# Set environment variables
heroku config:set SECRET_KEY=xxx
heroku config:set JWT_SECRET_KEY=xxx

# Deploy
git push heroku main

# Run migrations
heroku run flask db upgrade

# Create admin
heroku run flask create-admin

# Scale workers
heroku ps:scale web=1 worker=1
```

## 🔒 Security Best Practices

1. **Never commit secrets** - Use environment variables
2. **Use HTTPS in production** - Force SSL
3. **Rate limit endpoints** - Prevent abuse
4. **Validate all inputs** - Marshmallow schemas
5. **Hash passwords** - BCrypt (already implemented)
6. **Use JWT tokens** - Short-lived access tokens
7. **CORS configuration** - Whitelist origins
8. **SQL injection protection** - SQLAlchemy ORM
9. **Regular updates** - Keep dependencies updated
10. **Monitor logs** - Sentry integration

## 🐛 Troubleshooting

### Database connection failed
```bash
# Check PostgreSQL is running
docker-compose ps db

# View database logs
docker-compose logs db

# Reset database
docker-compose down -v
docker-compose up -d db
flask db upgrade
```

### Celery tasks not running
```bash
# Check Redis connection
docker-compose ps redis

# View Celery logs
docker-compose logs celery_worker

# Manually trigger task
flask shell
>>> from app.tasks.job_worker import fetch_all_jobs
>>> fetch_all_jobs.delay()
```

### Jobs not being scraped
```bash
# Test scrapers manually
flask test-scraper

# Check fetch logs
flask shell
>>> from app.models import JobFetchLog
>>> logs = JobFetchLog.query.order_by(JobFetchLog.fetch_date.desc()).limit(10).all()
>>> for log in logs: print(log.source, log.status, log.error_message)
```

## 📈 Performance Optimization

1. **Database Indexing** - Already configured on key columns
2. **Connection Pooling** - SQLAlchemy pool settings in config
3. **Redis Caching** - Implement for frequently accessed data
4. **Pagination** - Limit results per page
5. **Background Tasks** - Use Celery for heavy operations
6. **CDN for Static Files** - When you add frontend

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit changes (`git commit -m 'Add AmazingFeature'`)
4. Push to branch (`git push origin feature/AmazingFeature`)
5. Open Pull Request

## 📝 License

MIT License - feel free to use for personal or commercial projects

## 👨‍💻 Support

- **Issues**: GitHub Issues
- **Email**: your-email@example.com
- **Telegram**: @yourusername

## 🎯 Roadmap

- [ ] Email notifications for new jobs
- [ ] SMS alerts (via Africa's Talking)
- [ ] WhatsApp integration
- [ ] Mobile app (React Native)
- [ ] AI-powered job recommendations
- [ ] Company profiles
- [ ] Salary insights
- [ ] Job application tracking with interviews
- [ ] Resume builder

---

**Made with ❤️ in Kampala, Uganda** 🇺🇬
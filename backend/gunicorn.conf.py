import multiprocessing
import os

bind = f"0.0.0.0:{os.getenv('PORT', '5000')}"
# Small hosts (e.g. Render's free tier) run out of memory with many workers,
# so default to at most 4 and let WEB_CONCURRENCY override it.
workers = int(os.getenv('WEB_CONCURRENCY', min(multiprocessing.cpu_count() * 2 + 1, 4)))
worker_class = "sync"
timeout = 120
keepalive = 5
max_requests = 1000
max_requests_jitter = 100
accesslog = "-"
errorlog = "-"
loglevel = os.getenv('LOG_LEVEL', 'info').lower()
preload_app = True

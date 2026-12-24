from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from celery import Celery

jwt = JWTManager()

# Storage and default limits come from the app config (RATELIMIT_STORAGE_URI,
# RATELIMIT_DEFAULT). Passing them here would silently override the config,
# which is how production used to ignore Redis.
limiter = Limiter(key_func=get_remote_address)

celery = Celery(__name__)


def init_celery(app, celery_instance):
    """
    Bind a Celery instance to the Flask app so tasks run inside
    the application context.
    """
    celery_instance.conf.update(
        broker_url=app.config.get('CELERY_BROKER_URL', 'redis://localhost:6379/0'),
        result_backend=app.config.get('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0'),
        task_serializer='json',
        result_serializer='json',
        accept_content=['json'],
        timezone='Africa/Kampala',
        enable_utc=True,
    )

    class ContextTask(celery_instance.Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery_instance.Task = ContextTask
    return celery_instance


import os

from celery import Celery

# Tell Celery which Django settings module to use
os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings"
)

# Create Celery application
app = Celery("fixora")

# Load configuration from Django settings
app.config_from_object(
    "django.conf:settings",
    namespace="CELERY"
)

# Automatically discover tasks.py files inside Django apps
app.autodiscover_tasks()

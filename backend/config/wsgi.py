import os

from django.core.wsgi import get_wsgi_application

# Fail safe, not open: wsgi.py is the PRODUCTION entry point (gunicorn/uvicorn).
# Defaulting to dev here means a misconfigured deployment silently serves with
# DEBUG=True. Defaulting to prod means it refuses to start without real secrets.
# Local development goes through manage.py, which defaults to dev.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

application = get_wsgi_application()

import os

from django.core.asgi import get_asgi_application

# Fail safe, not open: asgi.py is the PRODUCTION entry point. Defaulting to dev
# means a misconfigured deployment silently serves with DEBUG=True. Defaulting
# to prod means it refuses to start without real secrets. Local development
# goes through manage.py, which defaults to dev.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

application = get_asgi_application()

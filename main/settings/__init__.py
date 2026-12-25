"""Default settings module (``main.settings``).

Behaviour is driven by the environment, exactly as before the split, so
manage.py, wsgi.py and passenger_wsgi.py keep working unchanged. Use
``main.settings.production`` to refuse to start with insecure values.
"""
from .base import *  # noqa: F401,F403

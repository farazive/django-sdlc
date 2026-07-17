"""WSGI config for the config project.

Nothing serves this today — there is no WSGI server in the dependencies. It's
kept as the entry point a future deploy would point at.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_wsgi_application()

# gunicorn announces itself in a Server header on every response and offers
# no setting to stop it. This file runs in the arbiter before the workers
# fork, so the patched method is what every worker uses.
import gunicorn.http.wsgi as _wsgi

_default_headers = _wsgi.Response.default_headers


def _quiet_headers(self):
    return [h for h in _default_headers(self) if not h.lower().startswith("server:")]


_wsgi.Response.default_headers = _quiet_headers

bind = "0.0.0.0:8080"
workers = 1
threads = 8

"""Small JSON API layer: routing by method, request context, validation and serialization."""
import datetime as dt
import json
import logging
import re
import uuid
from decimal import Decimal

from django.db.models.fields.files import FieldFile
from django.http import JsonResponse
from django.http.response import HttpResponseBase
from django.urls import path
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

log = logging.getLogger('saas')


class HttpError(Exception):
    def __init__(self, status, message, fields=None):
        super().__init__(message)
        self.status, self.message, self.fields = status, message, fields


def fail(status, message, fields=None):
    raise HttpError(status, message, fields)


def iso(value):
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value.astimezone(dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    return value.isoformat()


def jsonable(value):
    if isinstance(value, (dt.datetime, dt.date)):
        return iso(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, Decimal):
        return int(value)
    if isinstance(value, FieldFile):
        return value.name or None
    if isinstance(value, dict):
        return {k: jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    return value


def to_dict(obj, exclude=(), **extra):
    """Model instance → dict keyed by column names (foreign keys as `<name>_id`)."""
    data = {f.attname: jsonable(getattr(obj, f.attname)) for f in obj._meta.concrete_fields if f.attname not in exclude and f.name not in exclude}
    data.update({k: jsonable(v) for k, v in extra.items()})
    return data


class Ctx:
    def __init__(self, request, params, body):
        self.request = request
        self.method = request.method
        self.params = params
        self.body = body
        self.query = request.GET
        self.ip = request.META.get('REMOTE_ADDR')
        self.user_agent = request.META.get('HTTP_USER_AGENT', '')[:300]
        self.actor_type = None
        user = request.user if request.user.is_authenticated else None
        # Sessions issued before a forced sign-out (security.sessions_revoked) are rejected.
        if user and user.sessions_revoked_at and request.session.get('login_at', 0) < user.sessions_revoked_at.timestamp():
            from django.contrib.auth import logout
            logout(request)
            user = None
        self.user = user


class Router:
    def __init__(self):
        self.routes = {}

    def _add(self, method, pattern, csrf=True):
        def register(fn):
            entry = self.routes.setdefault(pattern, {'methods': {}, 'csrf': True})
            entry['methods'][method] = fn
            if not csrf:
                entry['csrf'] = False
            return fn
        return register

    def get(self, pattern):
        return self._add('GET', pattern)

    def post(self, pattern, csrf=True):
        return self._add('POST', pattern, csrf)

    def put(self, pattern):
        return self._add('PUT', pattern)

    def patch(self, pattern):
        return self._add('PATCH', pattern)

    def delete(self, pattern):
        return self._add('DELETE', pattern)

    def urls(self):
        out = []
        for pattern, entry in self.routes.items():
            view = _dispatcher(entry['methods'])
            if not entry['csrf']:
                view = csrf_exempt(view)
            out.append(path(pattern.lstrip('/'), view))
        return out


def _dispatcher(methods):
    def view(request, **params):
        handler = methods.get(request.method)
        if not handler:
            return JsonResponse({'error': 'Method not allowed.'}, status=405)
        try:
            body = {}
            if request.method != 'GET' and request.body:
                try:
                    body = json.loads(request.body)
                except ValueError:
                    fail(400, 'Invalid JSON.')
            result = handler(Ctx(request, params, body))
            if isinstance(result, HttpResponseBase):
                return result
            return JsonResponse(jsonable({'ok': True} if result is None else result), safe=False)
        except HttpError as e:
            return JsonResponse({'error': e.message, 'fields': e.fields}, status=e.status)
        except Exception:
            log.exception('Unhandled API error')
            return JsonResponse({'error': 'Something went wrong. Please try again.'}, status=500)
    return view


def csrf_failure(request, reason=''):
    return JsonResponse({'error': 'Your session has expired. Please refresh the page and try again.'}, status=403)


EMAIL_RE = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')


def validate(body, shape):
    """shape: {field: 'string!' | 'text' | 'email!' | 'int' | 'date!' | 'bool' | 'any' | [choices]}. `!` means required."""
    body = body if isinstance(body, dict) else {}
    out, errors = {}, {}
    for field, rule in shape.items():
        value = body.get(field)
        if isinstance(value, str):
            value = value.strip()
        choices = rule if isinstance(rule, (list, tuple)) else None
        required = isinstance(rule, str) and rule.endswith('!')
        kind = 'enum' if choices else rule.rstrip('!')
        if value is None or value == '':
            if required:
                errors[field] = 'Required.'
            else:
                out[field] = False if kind == 'bool' else None
            continue
        if kind in ('string', 'text'):
            if not isinstance(value, str):
                errors[field] = 'Must be text.'
            elif len(value) > (10000 if kind == 'text' else 300):
                errors[field] = 'Too long.'
            else:
                out[field] = value
        elif kind == 'email':
            if not isinstance(value, str) or not EMAIL_RE.match(value):
                errors[field] = 'Enter a valid email address.'
            else:
                out[field] = value.lower()
        elif kind == 'int':
            if isinstance(value, bool) or not (isinstance(value, int) or (isinstance(value, float) and value.is_integer()) or (isinstance(value, str) and value.isdigit())):
                errors[field] = 'Must be a whole number.'
            elif int(value) < 0:
                errors[field] = 'Must be a whole number.'
            else:
                out[field] = int(value)
        elif kind == 'date':
            try:
                out[field] = dt.date.fromisoformat(str(value)[:10])
            except ValueError:
                errors[field] = 'Enter a valid date.'
        elif kind == 'bool':
            out[field] = value in (True, 'true', 1, 'on')
        elif kind == 'any':
            out[field] = value
        else:
            if value not in choices:
                errors[field] = f"Must be one of: {', '.join(choices)}."
            else:
                out[field] = value
    if errors:
        fail(422, 'Please check the highlighted fields.', errors)
    return out


def now():
    return timezone.now()

import json
from functools import wraps

from django.http import JsonResponse
from django.views.csrf import csrf_failure as django_csrf_failure


def success(data, status=200):
    return JsonResponse({'ok': True, 'data': data}, status=status)


def failure(error, status, errors=None):
    body = {'ok': False, 'error': error}
    if errors:
        body['errors'] = errors
    return JsonResponse(body, status=status)


def parse_json_object(request):
    if not request.body:
        return {}, None
    if request.content_type != 'application/json':
        return None, failure('Content-Type must be application/json.', 400)
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, failure('Invalid JSON body.', 400)
    if not isinstance(data, dict):
        return None, failure('JSON body must be an object.', 400)
    return data, None


def api_endpoint(methods, *, auth=True, json_body=False):
    allowed_methods = tuple(method.upper() for method in methods)

    def decorate(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if request.method not in allowed_methods:
                response = failure('Method not allowed.', 405)
                response['Allow'] = ', '.join(allowed_methods)
                return response
            if auth and not request.user.is_authenticated:
                return failure('Authentication required.', 401)
            if json_body:
                payload, error_response = parse_json_object(request)
                if error_response:
                    return error_response
                request.api_data = payload
            return view_func(request, *args, **kwargs)

        wrapped.api_allowed_methods = allowed_methods
        return wrapped

    return decorate


def csrf_failure(request, reason=''):
    if request.path.startswith('/api/v1/'):
        if (
            not request.user.is_authenticated
            and request.path not in {
                '/api/v1/auth/login/',
                '/api/v1/auth/register/',
            }
        ):
            return failure('Authentication required.', 401)
        return failure('CSRF verification failed.', 403)
    return django_csrf_failure(request, reason=reason)

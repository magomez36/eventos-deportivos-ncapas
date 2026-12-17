"""Utilidades compartidas de la API JSON de ARENA (contrato común).

Los módulos importan desde aquí: json_body, ok, created, no_content, error,
not_found, parse_datetime_iso, iso, service_error y api_view.
"""
import json
from datetime import datetime
from functools import wraps
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime, parse_date

TZ_LOCAL = ZoneInfo('America/Guayaquil')

# Mensajes de servicio que indican conflicto con el estado actual de los datos.
_CONFLICT_HINTS = ('ya existe', 'ya está inscrito', 'no se puede eliminar', 'tiene eventos asociados')


class ApiError(Exception):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.fields = fields or {}


def ok(payload, status=200):
    return JsonResponse(payload, status=status, json_dumps_params={'ensure_ascii': False})


def items(seq):
    return ok({'items': list(seq)})


def item(obj, status=200):
    return ok({'item': obj}, status=status)


def created(obj):
    return item(obj, status=201)


def no_content():
    return HttpResponse(status=204)


def error(message, status=400, fields=None):
    return ok({'error': message, 'fields': fields or {}}, status=status)


def not_found(message='Recurso no encontrado'):
    return error(message, status=404)


def json_body(request):
    if not request.body:
        return {}
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        raise ApiError('El cuerpo de la petición no es JSON válido')
    if not isinstance(data, dict):
        raise ApiError('Se esperaba un objeto JSON')
    return data


def require_fields(data, *names):
    faltan = {n: 'Campo obligatorio' for n in names if data.get(n) in (None, '')}
    if faltan:
        raise ApiError('Faltan campos obligatorios', fields=faltan)


def as_int(value, field):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ApiError(f'{field} debe ser un número entero', fields={field: 'Entero requerido'})


def parse_datetime_iso(value, field='fecha'):
    """ISO 8601; si no trae zona se interpreta como America/Guayaquil."""
    if isinstance(value, datetime):
        dt = value
    else:
        dt = parse_datetime(str(value or '').strip())
    if dt is None:
        raise ApiError(f'{field} debe ser fecha/hora ISO 8601', fields={field: 'Formato ISO 8601'})
    if timezone.is_naive(dt):
        dt = dt.replace(tzinfo=TZ_LOCAL)
    return dt


def parse_date_iso(value, field='fecha'):
    if value in (None, ''):
        return None
    d = parse_date(str(value).strip())
    if d is None:
        raise ApiError(f'{field} debe ser fecha ISO (AAAA-MM-DD)', fields={field: 'Formato AAAA-MM-DD'})
    return d


def iso(dt):
    if dt is None:
        return None
    if isinstance(dt, datetime):
        return timezone.localtime(dt, TZ_LOCAL).isoformat() if timezone.is_aware(dt) else dt.isoformat()
    return dt.isoformat()


def service_error(exc):
    """Convierte ValidationError de un Service en respuesta JSON 400/404/409."""
    msgs = exc.messages if hasattr(exc, 'messages') else [str(exc)]
    msg = '; '.join(msgs)
    low = msg.lower()
    if low.startswith('no se encontró'):
        return error(msg, status=404)
    if any(h in low for h in _CONFLICT_HINTS):
        return error(msg, status=409)
    fields = getattr(exc, 'message_dict', None) if hasattr(exc, 'error_dict') else None
    return error(msg, status=400, fields=fields)


def api_view(handler):
    """Envuelve una vista JSON: traduce errores comunes sin ocultarlos."""
    @wraps(handler)
    def wrapper(request, *args, **kwargs):
        try:
            return handler(request, *args, **kwargs)
        except ApiError as exc:
            return error(exc.message, status=exc.status, fields=exc.fields)
        except ValidationError as exc:
            return service_error(exc)
        except ProtectedError:
            return error('El registro tiene datos dependientes y no puede eliminarse', status=409)
        except IntegrityError as exc:
            return error(f'Conflicto de integridad: {exc.__class__.__name__}', status=409)
    return wrapper


def method_not_allowed(allowed):
    resp = error('Método no permitido', status=405)
    resp['Allow'] = ', '.join(allowed)
    return resp

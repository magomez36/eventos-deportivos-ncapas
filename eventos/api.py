"""API JSON de catálogos comunes (capa de presentación HTTP → Service).

Las vistas no usan el ORM directamente: delegan en los Services originales,
que a su vez usan los Repositories.
"""
from django.db import connection
from django.views.decorators.csrf import ensure_csrf_cookie
from django.middleware.csrf import get_token

from .api_utils import (
    ApiError, api_view, as_int, created, error, item, items, iso, json_body,
    method_not_allowed, no_content, not_found, ok, parse_datetime_iso, require_fields,
)
from .services import DeporteService, EventoService, InscripcionService, ParticipanteService


# ----------------------------- serializadores ------------------------------

def deporte_dict(d):
    return {'id': d.id, 'nombre': d.nombre, 'descripcion': d.descripcion or '',
            'fecha_creacion': iso(d.fecha_creacion)}


def participante_dict(p):
    return {'id': p.id, 'nombre': p.nombre, 'apellido': p.apellido, 'nombre_completo': p.nombre_completo,
            'email': p.email, 'telefono': p.telefono or '', 'fecha_creacion': iso(p.fecha_creacion)}


def evento_dict(e):
    return {'id': e.id, 'nombre': e.nombre, 'deporte_id': e.deporte_id, 'deporte': e.deporte.nombre,
            'fecha': iso(e.fecha), 'lugar': e.lugar, 'descripcion': e.descripcion or '',
            'total_participantes': e.participantes.count(), 'fecha_creacion': iso(e.fecha_creacion)}


def inscripcion_dict(i):
    return {'id': i.id, 'evento_id': i.evento_id, 'evento': i.evento.nombre,
            'participante_id': i.participante_id, 'participante': i.participante.nombre_completo,
            'numero_inscripcion': i.numero_inscripcion or '', 'fecha_inscripcion': iso(i.fecha_inscripcion),
            'etiqueta': f'{i.participante.nombre_completo} — {i.evento.nombre}'}


# ------------------------------- sistema -----------------------------------

def health(request):
    return ok({'status': 'ok', 'service': 'negocio', 'framework': 'django'})


def health_db(request):
    try:
        with connection.cursor() as cur:
            cur.execute('SELECT 1')
            cur.fetchone()
        return ok({'status': 'ok', 'database': connection.vendor})
    except Exception as exc:  # sin exponer credenciales: solo el tipo de error
        return error(f'Base de datos no disponible ({exc.__class__.__name__})', status=503)


@ensure_csrf_cookie
def csrf(request):
    return ok({'csrfToken': get_token(request)})


# ------------------------------- deportes ----------------------------------

@api_view
def deportes(request):
    if request.method == 'GET':
        return items(deporte_dict(d) for d in DeporteService.obtener_todos())
    if request.method == 'POST':
        data = json_body(request)
        require_fields(data, 'nombre')
        return created(deporte_dict(DeporteService.crear(data['nombre'], data.get('descripcion') or None)))
    return method_not_allowed(['GET', 'POST'])


@api_view
def deporte_detalle(request, pk):
    d = DeporteService.obtener_por_id(pk)
    if not d:
        return not_found(f'No se encontró el deporte con ID {pk}')
    if request.method == 'GET':
        return item(deporte_dict(d))
    if request.method in ('PUT', 'PATCH'):
        data = json_body(request)
        return item(deporte_dict(DeporteService.actualizar(pk, data.get('nombre'), data.get('descripcion'))))
    if request.method == 'DELETE':
        DeporteService.eliminar(pk)
        return no_content()
    return method_not_allowed(['GET', 'PUT', 'PATCH', 'DELETE'])


# ----------------------------- participantes -------------------------------

@api_view
def participantes(request):
    if request.method == 'GET':
        return items(participante_dict(p) for p in ParticipanteService.obtener_todos())
    if request.method == 'POST':
        data = json_body(request)
        require_fields(data, 'nombre', 'apellido', 'email')
        p = ParticipanteService.crear(data['nombre'], data['apellido'], data['email'], data.get('telefono'))
        return created(participante_dict(p))
    return method_not_allowed(['GET', 'POST'])


@api_view
def participante_detalle(request, pk):
    p = ParticipanteService.obtener_por_id(pk)
    if not p:
        return not_found(f'No se encontró el participante con ID {pk}')
    if request.method == 'GET':
        return item(participante_dict(p))
    if request.method in ('PUT', 'PATCH'):
        data = json_body(request)
        p = ParticipanteService.actualizar(pk, data.get('nombre'), data.get('apellido'),
                                           data.get('email'), data.get('telefono'))
        return item(participante_dict(p))
    if request.method == 'DELETE':
        ParticipanteService.eliminar(pk)
        return no_content()
    return method_not_allowed(['GET', 'PUT', 'PATCH', 'DELETE'])


# -------------------------------- eventos ----------------------------------

@api_view
def eventos(request):
    if request.method == 'GET':
        if request.GET.get('deporte_id'):
            qs = EventoService.obtener_por_deporte(as_int(request.GET['deporte_id'], 'deporte_id'))
        elif request.GET.get('cuando') == 'futuros':
            qs = EventoService.obtener_futuros()
        elif request.GET.get('cuando') == 'pasados':
            qs = EventoService.obtener_pasados()
        else:
            qs = EventoService.obtener_todos()
        return items(evento_dict(e) for e in qs)
    if request.method == 'POST':
        data = json_body(request)
        require_fields(data, 'nombre', 'deporte_id', 'fecha', 'lugar')
        e = EventoService.crear(data['nombre'], as_int(data['deporte_id'], 'deporte_id'),
                                parse_datetime_iso(data['fecha']), data['lugar'], data.get('descripcion') or None)
        return created(evento_dict(EventoService.obtener_por_id(e.id)))
    return method_not_allowed(['GET', 'POST'])


@api_view
def evento_detalle(request, pk):
    e = EventoService.obtener_por_id(pk)
    if not e:
        return not_found(f'No se encontró el evento con ID {pk}')
    if request.method == 'GET':
        return item(evento_dict(e))
    if request.method in ('PUT', 'PATCH'):
        data = json_body(request)
        fecha = parse_datetime_iso(data['fecha']) if data.get('fecha') else None
        deporte_id = as_int(data['deporte_id'], 'deporte_id') if data.get('deporte_id') else None
        EventoService.actualizar(pk, data.get('nombre'), deporte_id, fecha, data.get('lugar'), data.get('descripcion'))
        return item(evento_dict(EventoService.obtener_por_id(pk)))
    if request.method == 'DELETE':
        EventoService.eliminar(pk)
        return no_content()
    return method_not_allowed(['GET', 'PUT', 'PATCH', 'DELETE'])


# ------------------------------ inscripciones ------------------------------

@api_view
def inscripciones(request):
    if request.method == 'GET':
        evento_id = request.GET.get('evento_id')
        evento_id = as_int(evento_id, 'evento_id') if evento_id else None
        return items(inscripcion_dict(i) for i in InscripcionService.obtener_todas(evento_id))
    if request.method == 'POST':
        data = json_body(request)
        require_fields(data, 'evento_id', 'participante_id')
        i = InscripcionService.inscribir(as_int(data['evento_id'], 'evento_id'),
                                         as_int(data['participante_id'], 'participante_id'),
                                         data.get('numero_inscripcion') or None)
        return created(inscripcion_dict(i))
    return method_not_allowed(['GET', 'POST'])


@api_view
def inscripcion_detalle(request, pk):
    i = InscripcionService.obtener_por_id(pk)
    if not i:
        return not_found(f'No se encontró la inscripción con ID {pk}')
    if request.method == 'GET':
        return item(inscripcion_dict(i))
    if request.method == 'DELETE':
        InscripcionService.eliminar(pk)
        return no_content()
    return method_not_allowed(['GET', 'DELETE'])


def api_not_found(request, **kwargs):
    return error('Ruta de API no encontrada o módulo aún no implementado', status=404)


__all__ = ['ApiError']

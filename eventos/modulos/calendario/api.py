"""Vistas JSON del Calendario (/api/calendario/). Sin ORM: delegan en el Service."""
from datetime import datetime, time, timedelta

from eventos.api_utils import (
    TZ_LOCAL, ApiError, api_view, as_int, created, item, items, iso, json_body,
    method_not_allowed, no_content, ok, parse_date_iso, parse_datetime_iso, require_fields,
)

from .services import EncuentroService


def encuentro_dict(e):
    return {
        'id': e.id, 'evento_id': e.evento_id, 'evento': e.evento.nombre, 'deporte': e.evento.deporte.nombre,
        'sede_id': e.sede_id, 'sede': e.sede.nombre,
        'equipo_local_id': e.equipo_local_id, 'equipo_local': e.equipo_local.nombre,
        'equipo_visitante_id': e.equipo_visitante_id, 'equipo_visitante': e.equipo_visitante.nombre,
        'inicio': iso(e.inicio), 'fin': iso(e.fin), 'estado': e.estado,
        'estado_etiqueta': e.get_estado_display(),
        'marcador_local': e.marcador_local, 'marcador_visitante': e.marcador_visitante,
    }


def _opt_int(v, campo):
    return None if v in (None, '') else as_int(v, campo)




def _extraer(data, parcial):
    """Convierte el cuerpo JSON a kwargs del Service."""
    obligatorios = ('evento_id', 'sede_id', 'equipo_local_id', 'equipo_visitante_id', 'inicio', 'fin')
    if not parcial:
        require_fields(data, *obligatorios)
    out = {}
    for campo in ('evento_id', 'sede_id', 'equipo_local_id', 'equipo_visitante_id'):
        if campo in data:
            out[campo] = as_int(data[campo], campo)
    for campo in ('inicio', 'fin'):
        if campo in data:
            out[campo] = parse_datetime_iso(data[campo], campo)
    if 'estado' in data and data['estado']:
        out['estado'] = data['estado']
    for campo in ('marcador_local', 'marcador_visitante'):
        if campo in data:
            out[campo] = _opt_int(data[campo], campo)
    return out


@api_view
def lista(request):
    if request.method == 'GET':
        g = request.GET
        desde = hasta = None
        if g.get('fecha'):
            dia = parse_date_iso(g['fecha'], 'fecha')
            desde = datetime.combine(dia, time.min, tzinfo=TZ_LOCAL)
            hasta = desde + timedelta(days=1)
        else:
            if g.get('desde'):
                desde = datetime.combine(parse_date_iso(g['desde'], 'desde'), time.min, tzinfo=TZ_LOCAL)
            if g.get('hasta'):
                hasta = datetime.combine(parse_date_iso(g['hasta'], 'hasta'), time.min, tzinfo=TZ_LOCAL) \
                    + timedelta(days=1)
        evento_id = as_int(g['evento_id'], 'evento_id') if g.get('evento_id') else None
        qs = EncuentroService.listar(evento_id, g.get('estado') or None, desde, hasta)
        return items(encuentro_dict(e) for e in qs)
    if request.method == 'POST':
        e = EncuentroService.crear(**_extraer(json_body(request), parcial=False))
        return created(encuentro_dict(EncuentroService.obtener(e.id)))
    return method_not_allowed(['GET', 'POST'])


@api_view
def detalle(request, pk):
    if request.method == 'GET':
        return item(encuentro_dict(EncuentroService.obtener(pk)))
    if request.method in ('PUT', 'PATCH'):
        data = json_body(request)
        if not data:
            raise ApiError('No hay campos para actualizar')
        EncuentroService.actualizar(pk, **_extraer(data, parcial=(request.method == 'PATCH')))
        return item(encuentro_dict(EncuentroService.obtener(pk)))
    if request.method == 'DELETE':
        EncuentroService.eliminar(pk)
        return no_content()
    return method_not_allowed(['GET', 'PUT', 'PATCH', 'DELETE'])


@api_view
def catalogos(request):
    """Catálogos de solo lectura para el formulario (sedes activas, equipos, eventos)."""
    if request.method != 'GET':
        return method_not_allowed(['GET'])
    c = EncuentroService.catalogos()
    return ok({
        'eventos': [{'id': e.id, 'nombre': e.nombre, 'deporte_id': e.deporte_id, 'deporte': e.deporte.nombre,
                     'fecha': iso(e.fecha)} for e in c['eventos']],
        'sedes': [{'id': s.id, 'nombre': s.nombre, 'ciudad': s.ciudad} for s in c['sedes']],
        'equipos': [{'id': q.id, 'nombre': q.nombre, 'deporte_id': q.deporte_id, 'deporte': q.deporte.nombre}
                    for q in c['equipos']],
    })

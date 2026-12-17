"""API JSON del módulo Sanciones: valida formato y traduce a HTTP (sin ORM)."""
from eventos.api_utils import (
    ApiError, api_view, as_int, created, item, items, iso, json_body, method_not_allowed, require_fields,
)

from .services import ConflictoEstado, SancionService

DESTINATARIO_KEYS = ('participante_id', 'equipo_id')


def incidencia_dict(i):
    if i.participante_id:
        dest_tipo, dest = 'participante', i.participante.nombre_completo
    elif i.equipo_id:
        dest_tipo, dest = 'equipo', i.equipo.nombre
    else:
        dest_tipo, dest = None, None
    return {
        'id': i.id,
        'evento_id': i.evento_id, 'evento': i.evento.nombre, 'deporte': i.evento.deporte.nombre,
        'tipo': i.tipo, 'tipo_label': i.get_tipo_display(),
        'gravedad': i.gravedad, 'gravedad_label': i.get_gravedad_display(),
        'estado': i.estado, 'estado_label': i.get_estado_display(),
        'descripcion': i.descripcion,
        'participante_id': i.participante_id, 'participante': i.participante.nombre_completo if i.participante_id else None,
        'equipo_id': i.equipo_id, 'equipo': i.equipo.nombre if i.equipo_id else None,
        'destinatario_tipo': dest_tipo, 'destinatario': dest,
        'fecha_creacion': iso(i.fecha_creacion),
    }


def _opt_int(data, key):
    valor = data.get(key)
    return None if valor in (None, '') else as_int(valor, key)


def _conflicto(fn, *args):
    try:
        return fn(*args)
    except ConflictoEstado as exc:
        raise ApiError(exc.messages[0], status=409)


@api_view
def incidencias(request):
    if request.method == 'GET':
        g = request.GET
        qs = SancionService.listar(evento_id=_opt_int(g, 'evento_id'), tipo=g.get('tipo') or None,
                                   gravedad=g.get('gravedad') or None, estado=g.get('estado') or None)
        return items(incidencia_dict(i) for i in qs)
    if request.method == 'POST':
        data = json_body(request)
        require_fields(data, 'evento_id', 'tipo', 'gravedad', 'descripcion')
        i = SancionService.registrar(
            evento_id=as_int(data['evento_id'], 'evento_id'), tipo=str(data['tipo']).strip(),
            gravedad=str(data['gravedad']).strip(), descripcion=str(data['descripcion']),
            participante_id=_opt_int(data, 'participante_id'), equipo_id=_opt_int(data, 'equipo_id'))
        return created(incidencia_dict(i))
    return method_not_allowed(['GET', 'POST'])


@api_view
def incidencia_detalle(request, pk):
    if request.method == 'GET':
        return item(incidencia_dict(SancionService.obtener(pk)))
    if request.method in ('PUT', 'PATCH'):
        data = json_body(request)
        if 'estado' in data:
            raise ApiError('El estado se cambia con las acciones resolver o reabrir',
                           fields={'estado': 'Use /resolver/ o /reabrir/'})
        cambios = {}
        if 'evento_id' in data:
            cambios['evento_id'] = as_int(data['evento_id'], 'evento_id')
        for key in ('tipo', 'gravedad', 'descripcion'):
            if key in data:
                cambios[key] = str(data[key] or '').strip()
        for key in DESTINATARIO_KEYS:
            if key in data:
                cambios[key] = _opt_int(data, key)
        return item(incidencia_dict(_conflicto(SancionService.actualizar, pk, cambios)))
    # Sin DELETE: el historial se conserva; se resuelve en lugar de borrar.
    return method_not_allowed(['GET', 'PUT', 'PATCH'])


@api_view
def resolver(request, pk):
    if request.method != 'POST':
        return method_not_allowed(['POST'])
    return item(incidencia_dict(_conflicto(SancionService.resolver, pk)))


@api_view
def reabrir(request, pk):
    if request.method != 'POST':
        return method_not_allowed(['POST'])
    return item(incidencia_dict(_conflicto(SancionService.reabrir, pk)))


@api_view
def opciones(request):
    if request.method != 'GET':
        return method_not_allowed(['GET'])
    datos = SancionService.opciones(_opt_int(request.GET, 'evento_id'))
    evento = datos['evento']
    return item({
        'tipos': [{'value': k, 'label': v} for k, v in datos['tipos'].items()],
        'gravedades': [{'value': k, 'label': v} for k, v in datos['gravedades'].items()],
        'estados': [{'value': k, 'label': v} for k, v in datos['estados'].items()],
        'evento': {'id': evento.id, 'nombre': evento.nombre, 'deporte': evento.deporte.nombre} if evento else None,
        'participantes': [{'id': p.id, 'nombre': p.nombre_completo} for p in datos['participantes']],
        'equipos': [{'id': e.id, 'nombre': e.nombre, 'deporte': e.deporte.nombre} for e in datos['equipos']],
    })

"""API JSON de Equipos (/api/equipos/). Sin ORM directo: delega en EquipoService."""
from eventos.api_utils import (
    api_view, as_int, created, item, items, iso, json_body, method_not_allowed, no_content, not_found,
    parse_date_iso, require_fields,
)

from .services import EquipoService


def equipo_dict(e, detalle=False):
    d = {'id': e.id, 'nombre': e.nombre, 'deporte_id': e.deporte_id, 'deporte': e.deporte.nombre,
         'ciudad': e.ciudad, 'fecha_fundacion': iso(e.fecha_fundacion), 'fecha_creacion': iso(e.fecha_creacion),
         'total_encuentros': getattr(e, 'total_local', 0) + getattr(e, 'total_visitante', 0),
         'total_incidencias': getattr(e, 'total_incidencias', 0),
         'etiqueta': f'{e.nombre} ({e.deporte.nombre})'}
    if detalle:
        d['ultimos_encuentros'] = [
            {'id': x.id, 'evento_id': x.evento_id, 'evento': x.evento.nombre, 'sede': x.sede.nombre,
             'inicio': iso(x.inicio), 'estado': x.estado,
             'rival': (x.equipo_visitante if x.equipo_local_id == e.id else x.equipo_local).nombre,
             'condicion': 'local' if x.equipo_local_id == e.id else 'visitante',
             'marcador': None if x.marcador_local is None or x.marcador_visitante is None
             else f'{x.marcador_local}-{x.marcador_visitante}'}
            for x in EquipoService.ultimos_encuentros(e.id)]
    return d


def _datos(data, parcial):
    out = {}
    for k in ('nombre', 'ciudad'):
        if k in data:
            out[k] = data[k]
    if 'deporte_id' in data:
        out['deporte_id'] = data['deporte_id']
    if 'fecha_fundacion' in data:
        out['fecha_fundacion'] = parse_date_iso(data['fecha_fundacion'], 'fecha_fundacion')
    return out


@api_view
def equipos(request):
    if request.method == 'GET':
        g = request.GET
        dep = as_int(g['deporte_id'], 'deporte_id') if g.get('deporte_id') else None
        return items(equipo_dict(e) for e in EquipoService.obtener_todos(g.get('q'), dep, g.get('ciudad')))
    if request.method == 'POST':
        data = json_body(request)
        require_fields(data, 'nombre', 'deporte_id', 'ciudad')
        d = _datos(data, parcial=False)
        e = EquipoService.crear(d['nombre'], d['deporte_id'], d['ciudad'], d.get('fecha_fundacion'))
        return created(equipo_dict(e))
    return method_not_allowed(['GET', 'POST'])


@api_view
def equipo_detalle(request, pk):
    e = EquipoService.obtener_por_id(pk)
    if not e:
        return not_found(f'No se encontró el equipo con ID {pk}')
    if request.method == 'GET':
        return item(equipo_dict(e, detalle=True))
    if request.method in ('PUT', 'PATCH'):
        data = json_body(request)
        if request.method == 'PUT':
            require_fields(data, 'nombre', 'deporte_id', 'ciudad')
            data.setdefault('fecha_fundacion', None)
        return item(equipo_dict(EquipoService.actualizar(pk, **_datos(data, parcial=True)), detalle=True))
    if request.method == 'DELETE':
        EquipoService.eliminar(pk)
        return no_content()
    return method_not_allowed(['GET', 'PUT', 'PATCH', 'DELETE'])

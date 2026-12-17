"""API JSON de Sedes (/api/sedes/). Sin ORM directo: delega en SedeService."""
from eventos.api_utils import (
    api_view, created, item, items, iso, json_body, method_not_allowed, no_content, not_found, require_fields,
)

from .services import SedeService

_EDITABLES = ('nombre', 'ciudad', 'direccion', 'capacidad', 'activa')


def sede_dict(s, detalle=False):
    d = {'id': s.id, 'nombre': s.nombre, 'ciudad': s.ciudad, 'direccion': s.direccion,
         'capacidad': s.capacidad, 'activa': s.activa, 'estado': 'activa' if s.activa else 'inactiva',
         'total_encuentros': getattr(s, 'total_encuentros', 0), 'etiqueta': f'{s.nombre} ({s.ciudad})'}
    if detalle:
        d['proximos_encuentros'] = [
            {'id': e.id, 'evento_id': e.evento_id, 'evento': e.evento.nombre, 'inicio': iso(e.inicio),
             'estado': e.estado, 'etiqueta': f'{e.equipo_local.nombre} vs {e.equipo_visitante.nombre}'}
            for e in SedeService.proximos_encuentros(s.id)]
    return d


@api_view
def sedes(request):
    if request.method == 'GET':
        g = request.GET
        return items(sede_dict(s) for s in SedeService.obtener_todas(g.get('q'), g.get('activa'), g.get('ciudad')))
    if request.method == 'POST':
        data = json_body(request)
        require_fields(data, 'nombre', 'ciudad', 'direccion', 'capacidad')
        s = SedeService.crear(data['nombre'], data['ciudad'], data['direccion'], data['capacidad'],
                              data.get('activa', True))
        return created(sede_dict(s))
    return method_not_allowed(['GET', 'POST'])


@api_view
def sede_detalle(request, pk):
    s = SedeService.obtener_por_id(pk)
    if not s:
        return not_found(f'No se encontró la sede con ID {pk}')
    if request.method == 'GET':
        return item(sede_dict(s, detalle=True))
    if request.method in ('PUT', 'PATCH'):
        data = json_body(request)
        if request.method == 'PUT':
            require_fields(data, 'nombre', 'ciudad', 'direccion', 'capacidad')
        cambios = {k: data[k] for k in _EDITABLES if k in data}
        return item(sede_dict(SedeService.actualizar(pk, **cambios), detalle=True))
    if request.method == 'DELETE':
        SedeService.eliminar(pk)
        return no_content()
    return method_not_allowed(['GET', 'PUT', 'PATCH', 'DELETE'])


@api_view
def sede_estado(request, pk):
    """POST {"activa": true|false}: activar o desactivar la sede."""
    if request.method != 'POST':
        return method_not_allowed(['POST'])
    if not SedeService.obtener_por_id(pk):
        return not_found(f'No se encontró la sede con ID {pk}')
    data = json_body(request)
    require_fields(data, 'activa')
    return item(sede_dict(SedeService.cambiar_estado(pk, data['activa']), detalle=True))

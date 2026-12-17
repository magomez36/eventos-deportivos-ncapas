"""Vistas JSON de Check-in (/api/checkin/). No exponen email ni teléfono del participante."""
from eventos.api_utils import (
    api_view, as_int, created, item, items, iso, json_body, method_not_allowed, require_fields,
)

from .services import AcreditacionService


def acreditacion_dict(a):
    i = a.inscripcion
    return {
        'id': a.id, 'codigo': a.codigo, 'inscripcion_id': i.id,
        'evento_id': i.evento_id, 'evento': i.evento.nombre,
        'participante_id': i.participante_id, 'participante': i.participante.nombre_completo,
        'numero_inscripcion': i.numero_inscripcion or '',
        'estado': a.estado, 'fecha_checkin': iso(a.fecha_checkin), 'fecha_creacion': iso(a.fecha_creacion),
    }


@api_view
def lista(request):
    if request.method == 'GET':
        g = request.GET
        evento_id = as_int(g['evento_id'], 'evento_id') if g.get('evento_id') else None
        qs = AcreditacionService.listar(evento_id, g.get('estado') or None, g.get('q'))
        return items(acreditacion_dict(a) for a in qs)
    if request.method == 'POST':
        data = json_body(request)
        require_fields(data, 'inscripcion_id')
        a = AcreditacionService.acreditar(as_int(data['inscripcion_id'], 'inscripcion_id'))
        return created(acreditacion_dict(a))
    return method_not_allowed(['GET', 'POST'])


@api_view
def detalle(request, pk):
    if request.method != 'GET':
        return method_not_allowed(['GET'])
    return item(acreditacion_dict(AcreditacionService.obtener(pk)))


@api_view
def registrar(request, pk):
    if request.method != 'POST':
        return method_not_allowed(['POST'])
    return item(acreditacion_dict(AcreditacionService.registrar(pk)))

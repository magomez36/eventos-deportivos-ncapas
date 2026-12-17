"""API JSON/CSV de Reportes (solo lectura, sin ORM)."""
import csv

from django.http import HttpResponse
from django.utils import timezone

from eventos.api_utils import TZ_LOCAL, api_view, as_int, item, iso, method_not_allowed

from .services import ReporteService

CSV_COLUMNAS = [
    ('evento', 'Evento'), ('deporte', 'Deporte'), ('fecha', 'Fecha'), ('inscritos', 'Inscritos'),
    ('acreditaciones', 'Acreditaciones'), ('checkins', 'Check-ins'), ('tasa_checkin', 'Tasa check-in (%)'),
    ('encuentros', 'Encuentros'), ('encuentros_finalizados', 'Encuentros finalizados'),
    ('incidencias_abiertas', 'Incidencias abiertas'), ('sanciones', 'Sanciones'),
]


def _evento_id(request):
    valor = request.GET.get('evento_id')
    return None if valor in (None, '') else as_int(valor, 'evento_id')


def _resumen(request):
    datos = ReporteService.resumen(_evento_id(request))
    datos['generado'] = iso(datos['generado'])
    for fila in datos['por_evento']:
        fila['fecha'] = iso(fila['fecha'])
    return datos


@api_view
def resumen(request):
    if request.method != 'GET':
        return method_not_allowed(['GET'])
    return item(_resumen(request))


@api_view
def exportar_csv(request):
    if request.method != 'GET':
        return method_not_allowed(['GET'])
    datos = _resumen(request)
    sufijo = f"evento-{datos['filtro']['evento_id']}" if datos['filtro']['evento_id'] else 'todos'
    nombre = f"reporte-arena-{sufijo}-{timezone.localtime(timezone.now(), TZ_LOCAL):%Y%m%d-%H%M}.csv"
    resp = HttpResponse(content_type='text/csv; charset=utf-8')
    resp['Content-Disposition'] = f'attachment; filename="{nombre}"'
    resp.write('\ufeff')  # BOM: Excel respeta tildes
    w = csv.writer(resp)
    w.writerow([titulo for _, titulo in CSV_COLUMNAS])
    for fila in datos['por_evento']:
        w.writerow([fila[k] for k, _ in CSV_COLUMNAS])
    return resp

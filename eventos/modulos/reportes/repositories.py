"""Consultas agregadas para Reportes (único lugar con ORM del módulo).

Las métricas por evento usan subconsultas correlacionadas (una por relación)
en lugar de varios JOIN sobre relaciones 1:N, lo que evita el doble conteo
(inscripciones × encuentros × incidencias) y el producto cartesiano.
"""
from typing import Optional

from django.db.models import Count, IntegerField, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce

from eventos.models import Acreditacion, Encuentro, Evento, EventoParticipante, Incidencia


def _por_evento(qs: QuerySet, campo: str, evento_id: Optional[int]) -> QuerySet:
    return qs.filter(**{campo: evento_id}) if evento_id is not None else qs


def _conteo(modelo, campo_evento: str, **filtros):
    """Coalesce(SELECT COUNT(*) FROM modelo WHERE campo_evento = evento.id AND filtros, 0)."""
    sub = (modelo.objects.filter(**{campo_evento: OuterRef('pk')}, **filtros)
           .order_by().values(campo_evento).annotate(n=Count('pk')).values('n'))
    return Coalesce(Subquery(sub, output_field=IntegerField()), 0)


class ReporteRepository:

    @staticmethod
    def obtener_evento(evento_id: int) -> Optional[Evento]:
        return Evento.objects.select_related('deporte').filter(pk=evento_id).first()

    @staticmethod
    def total_eventos(evento_id=None) -> int:
        return _por_evento(Evento.objects.all(), 'pk', evento_id).count()

    @staticmethod
    def inscripciones(evento_id=None) -> dict:
        return _por_evento(EventoParticipante.objects.all(), 'evento_id', evento_id).aggregate(
            inscripciones=Count('pk'), participantes=Count('participante', distinct=True))

    @staticmethod
    def acreditaciones(evento_id=None) -> dict:
        return _por_evento(Acreditacion.objects.all(), 'inscripcion__evento_id', evento_id).aggregate(
            emitidas=Count('pk'), checkins=Count('pk', filter=Q(fecha_checkin__isnull=False)))

    @staticmethod
    def encuentros_por_estado(evento_id=None) -> dict:
        qs = _por_evento(Encuentro.objects.all(), 'evento_id', evento_id)
        return {r['estado']: r['n'] for r in qs.order_by().values('estado').annotate(n=Count('pk'))}

    @staticmethod
    def incidencias_abiertas_por_gravedad(evento_id=None) -> dict:
        qs = _por_evento(Incidencia.objects.filter(estado='abierta'), 'evento_id', evento_id)
        return {r['gravedad']: r['n'] for r in qs.order_by().values('gravedad').annotate(n=Count('pk'))}

    @staticmethod
    def incidencias_resumen(evento_id=None) -> dict:
        return _por_evento(Incidencia.objects.all(), 'evento_id', evento_id).aggregate(
            abiertas=Count('pk', filter=Q(estado='abierta')),
            resueltas=Count('pk', filter=Q(estado='resuelta')),
            sanciones_abiertas=Count('pk', filter=Q(estado='abierta', tipo='sancion')))

    @staticmethod
    def metricas_por_evento(evento_id=None) -> QuerySet:
        qs = _por_evento(Evento.objects.select_related('deporte'), 'pk', evento_id)
        return qs.annotate(
            n_inscritos=_conteo(EventoParticipante, 'evento'),
            n_acreditaciones=_conteo(Acreditacion, 'inscripcion__evento'),
            n_checkins=_conteo(Acreditacion, 'inscripcion__evento', fecha_checkin__isnull=False),
            n_encuentros=_conteo(Encuentro, 'evento'),
            n_finalizados=_conteo(Encuentro, 'evento', estado='finalizado'),
            n_incidencias_abiertas=_conteo(Incidencia, 'evento', estado='abierta'),
            n_sanciones=_conteo(Incidencia, 'evento', tipo='sancion'),
        ).order_by('fecha', 'pk')

"""Reglas de Reportes: valida el filtro y arma las métricas agregadas."""
from django.core.exceptions import ValidationError
from django.utils import timezone

from eventos.models import Encuentro, Incidencia

from .repositories import ReporteRepository


def tasa(asistidos: int, inscritos: int) -> float:
    """Porcentaje de check-in (asistidos / inscritos); 0.0 si no hay inscritos."""
    return round(asistidos * 100.0 / inscritos, 1) if inscritos else 0.0


class ReporteService:

    @staticmethod
    def resumen(evento_id=None) -> dict:
        evento = None
        if evento_id is not None:
            evento = ReporteRepository.obtener_evento(evento_id)
            if not evento:
                raise ValidationError(f'No se encontró el evento con ID {evento_id}')

        ins = ReporteRepository.inscripciones(evento_id)
        acr = ReporteRepository.acreditaciones(evento_id)
        inc = ReporteRepository.incidencias_resumen(evento_id)
        enc = ReporteRepository.encuentros_por_estado(evento_id)
        grav = ReporteRepository.incidencias_abiertas_por_gravedad(evento_id)

        return {
            'filtro': {'evento_id': evento.id if evento else None, 'evento': evento.nombre if evento else None},
            'generado': timezone.now(),
            'totales': {
                'eventos': ReporteRepository.total_eventos(evento_id),
                'inscripciones': ins['inscripciones'],
                'participantes': ins['participantes'],
                'acreditaciones': acr['emitidas'],
                'checkins': acr['checkins'],
                'tasa_checkin': tasa(acr['checkins'], ins['inscripciones']),
                'encuentros': sum(enc.values()),
                'incidencias_abiertas': inc['abiertas'],
                'incidencias_resueltas': inc['resueltas'],
                'sanciones_abiertas': inc['sanciones_abiertas'],
            },
            'encuentros_por_estado': [
                {'estado': k, 'label': label, 'total': enc.get(k, 0)} for k, label in Encuentro.ESTADOS],
            'incidencias_abiertas_por_gravedad': [
                {'gravedad': k, 'label': label, 'total': grav.get(k, 0)} for k, label in Incidencia.GRAVEDADES],
            'por_evento': [ReporteService._fila(e) for e in ReporteRepository.metricas_por_evento(evento_id)],
        }

    @staticmethod
    def _fila(e) -> dict:
        return {
            'evento_id': e.id, 'evento': e.nombre, 'deporte': e.deporte.nombre, 'fecha': e.fecha,
            'inscritos': e.n_inscritos, 'acreditaciones': e.n_acreditaciones, 'checkins': e.n_checkins,
            'tasa_checkin': tasa(e.n_checkins, e.n_inscritos),
            'encuentros': e.n_encuentros, 'encuentros_finalizados': e.n_finalizados,
            'incidencias_abiertas': e.n_incidencias_abiertas, 'sanciones': e.n_sanciones,
        }

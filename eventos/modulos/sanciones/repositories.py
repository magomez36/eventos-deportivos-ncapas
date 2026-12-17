"""Acceso a datos del módulo Sanciones (único lugar con ORM del módulo)."""
from typing import Optional

from django.db.models import QuerySet

from eventos.models import Equipo, Evento, EventoParticipante, Incidencia, Participante


class IncidenciaRepository:
    """Consultas y escrituras sobre Incidencia y sus relaciones."""

    @staticmethod
    def _base() -> QuerySet:
        return Incidencia.objects.select_related('evento', 'evento__deporte', 'participante', 'equipo')

    @staticmethod
    def listar(evento_id=None, tipo=None, gravedad=None, estado=None) -> QuerySet:
        qs = IncidenciaRepository._base()
        if evento_id is not None:
            qs = qs.filter(evento_id=evento_id)
        if tipo:
            qs = qs.filter(tipo=tipo)
        if gravedad:
            qs = qs.filter(gravedad=gravedad)
        if estado:
            qs = qs.filter(estado=estado)
        return qs.order_by('-fecha_creacion', '-id')

    @staticmethod
    def obtener(incidencia_id: int) -> Optional[Incidencia]:
        return IncidenciaRepository._base().filter(pk=incidencia_id).first()

    @staticmethod
    def obtener_para_actualizar(incidencia_id: int) -> Optional[Incidencia]:
        """Bloquea la fila dentro de la transacción del Service."""
        return Incidencia.objects.select_for_update().filter(pk=incidencia_id).first()

    @staticmethod
    def crear(**campos) -> Incidencia:
        return Incidencia.objects.create(**campos)

    @staticmethod
    def guardar(incidencia: Incidencia, campos) -> Incidencia:
        for nombre, valor in campos.items():
            setattr(incidencia, nombre, valor)
        incidencia.save(update_fields=list(campos))
        return incidencia

    # ---- relaciones usadas por las reglas de negocio ----

    @staticmethod
    def obtener_evento(evento_id: int) -> Optional[Evento]:
        return Evento.objects.select_related('deporte').filter(pk=evento_id).first()

    @staticmethod
    def obtener_participante(participante_id: int) -> Optional[Participante]:
        return Participante.objects.filter(pk=participante_id).first()

    @staticmethod
    def obtener_equipo(equipo_id: int) -> Optional[Equipo]:
        return Equipo.objects.select_related('deporte').filter(pk=equipo_id).first()

    @staticmethod
    def participante_inscrito(evento_id: int, participante_id: int) -> bool:
        return EventoParticipante.objects.filter(evento_id=evento_id, participante_id=participante_id).exists()

    @staticmethod
    def participantes_inscritos(evento_id: int) -> QuerySet:
        return Participante.objects.filter(eventoparticipante__evento_id=evento_id).order_by('apellido', 'nombre')

    @staticmethod
    def equipos_del_deporte(deporte_id: int) -> QuerySet:
        return Equipo.objects.select_related('deporte').filter(deporte_id=deporte_id).order_by('nombre')

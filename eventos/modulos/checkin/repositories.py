"""Acceso a datos del módulo Check-in (único lugar con ORM de acreditaciones)."""
from typing import Optional

from django.db.models import Q
from django.utils import timezone

from eventos.models import Acreditacion, EventoParticipante


class AcreditacionRepository:
    @staticmethod
    def _base():
        return Acreditacion.objects.select_related(
            'inscripcion', 'inscripcion__evento', 'inscripcion__participante')

    @staticmethod
    def listar(evento_id=None, estado=None, q=None):
        qs = AcreditacionRepository._base()
        if evento_id:
            qs = qs.filter(inscripcion__evento_id=evento_id)
        if estado == 'pendiente':
            qs = qs.filter(fecha_checkin__isnull=True)
        elif estado == 'registrado':
            qs = qs.filter(fecha_checkin__isnull=False)
        if q:
            qs = qs.filter(
                Q(codigo__icontains=q) | Q(inscripcion__participante__nombre__icontains=q)
                | Q(inscripcion__participante__apellido__icontains=q)
                | Q(inscripcion__numero_inscripcion__icontains=q))
        return qs.order_by('-fecha_creacion', '-id')

    @staticmethod
    def get_by_id(pk: int) -> Optional[Acreditacion]:
        return AcreditacionRepository._base().filter(pk=pk).first()

    @staticmethod
    def get_inscripcion(inscripcion_id: int) -> Optional[EventoParticipante]:
        return EventoParticipante.objects.select_related('evento', 'participante') \
            .filter(pk=inscripcion_id).first()

    @staticmethod
    def existe_para_inscripcion(inscripcion_id: int) -> bool:
        return Acreditacion.objects.filter(inscripcion_id=inscripcion_id).exists()

    @staticmethod
    def codigo_existe(codigo: str) -> bool:
        return Acreditacion.objects.filter(codigo=codigo).exists()

    @staticmethod
    def create(inscripcion_id: int, codigo: str) -> Acreditacion:
        return Acreditacion.objects.create(inscripcion_id=inscripcion_id, codigo=codigo)

    @staticmethod
    def marcar_checkin(pk: int) -> bool:
        """UPDATE atómico condicional: solo el primer intento escribe la hora (del servidor)."""
        return Acreditacion.objects.filter(pk=pk, fecha_checkin__isnull=True) \
            .update(fecha_checkin=timezone.now()) == 1

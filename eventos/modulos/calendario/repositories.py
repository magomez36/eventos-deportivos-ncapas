"""Acceso a datos del módulo Calendario (único lugar con ORM de encuentros)."""
from typing import Optional

from django.db.models import Q

from eventos.models import Encuentro, Equipo, Evento, Sede


class EncuentroRepository:
    @staticmethod
    def _base():
        return Encuentro.objects.select_related(
            'evento', 'evento__deporte', 'sede', 'equipo_local', 'equipo_visitante')

    @staticmethod
    def listar(evento_id=None, estado=None, desde=None, hasta=None):
        """desde/hasta: datetimes aware; incluye encuentros que inician en [desde, hasta)."""
        qs = EncuentroRepository._base()
        if evento_id:
            qs = qs.filter(evento_id=evento_id)
        if estado:
            qs = qs.filter(estado=estado)
        if desde:
            qs = qs.filter(inicio__gte=desde)
        if hasta:
            qs = qs.filter(inicio__lt=hasta)
        return qs.order_by('inicio', 'id')

    @staticmethod
    def get_by_id(pk: int) -> Optional[Encuentro]:
        return EncuentroRepository._base().filter(pk=pk).first()

    @staticmethod
    def get_for_update(pk: int) -> Optional[Encuentro]:
        # Bloquea solo la fila del encuentro (of=self evita bloquear las tablas unidas).
        return Encuentro.objects.select_for_update().filter(pk=pk).first()

    @staticmethod
    def bloquear_recursos(sede_id: int, equipo_ids):
        """Bloquea sede y equipos (orden por id) para serializar programaciones concurrentes.
        En PostgreSQL toma bloqueos de fila; SQLite lo ignora (la regla queda probada secuencialmente)."""
        list(Sede.objects.select_for_update().filter(pk=sede_id).values_list('pk', flat=True))
        list(Equipo.objects.select_for_update().filter(pk__in=list(equipo_ids))
             .order_by('pk').values_list('pk', flat=True))

    @staticmethod
    def solapados_sede(sede_id, inicio, fin, excluir_id=None):
        qs = Encuentro.objects.filter(sede_id=sede_id, inicio__lt=fin, fin__gt=inicio) \
            .exclude(estado=Encuentro.ESTADO_CANCELADO)
        return qs.exclude(pk=excluir_id) if excluir_id else qs

    @staticmethod
    def solapados_equipo(equipo_id, inicio, fin, excluir_id=None):
        qs = Encuentro.objects.filter(Q(equipo_local_id=equipo_id) | Q(equipo_visitante_id=equipo_id),
                                      inicio__lt=fin, fin__gt=inicio) \
            .exclude(estado=Encuentro.ESTADO_CANCELADO)
        return qs.exclude(pk=excluir_id) if excluir_id else qs

    @staticmethod
    def create(**datos) -> Encuentro:
        return Encuentro.objects.create(**datos)

    @staticmethod
    def update(encuentro: Encuentro, **datos) -> Encuentro:
        for campo, valor in datos.items():
            setattr(encuentro, campo, valor)
        encuentro.save()
        return encuentro

    @staticmethod
    def delete(encuentro: Encuentro):
        encuentro.delete()


class CatalogoRepository:
    @staticmethod
    def evento(pk):
        return Evento.objects.select_related('deporte').filter(pk=pk).first()

    @staticmethod
    def sede(pk):
        return Sede.objects.filter(pk=pk).first()

    @staticmethod
    def equipo(pk):
        return Equipo.objects.select_related('deporte').filter(pk=pk).first()

    @staticmethod
    def eventos():
        return Evento.objects.select_related('deporte').order_by('fecha')

    @staticmethod
    def sedes_activas():
        return Sede.objects.filter(activa=True).order_by('nombre')

    @staticmethod
    def equipos():
        return Equipo.objects.select_related('deporte').order_by('nombre')

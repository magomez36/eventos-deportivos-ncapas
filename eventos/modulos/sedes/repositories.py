"""Repository de Sedes: único punto de acceso ORM del módulo."""
from typing import Optional

from django.db.models import Count, Q, QuerySet

from eventos.models import Encuentro, Sede


class SedeRepository:

    @staticmethod
    def _base() -> QuerySet:
        return Sede.objects.annotate(total_encuentros=Count('encuentros'))

    @staticmethod
    def get_all(q: str = None, activa: Optional[bool] = None, ciudad: str = None) -> QuerySet:
        qs = SedeRepository._base()
        if q:
            qs = qs.filter(Q(nombre__icontains=q) | Q(ciudad__icontains=q))
        if activa is not None:
            qs = qs.filter(activa=activa)
        if ciudad:
            qs = qs.filter(ciudad__iexact=ciudad)
        return qs.order_by('nombre')

    @staticmethod
    def get_by_id(sede_id: int) -> Optional[Sede]:
        return SedeRepository._base().filter(pk=sede_id).first()

    @staticmethod
    def existe_nombre(nombre: str, excluir_id: int = None) -> bool:
        qs = Sede.objects.filter(nombre__iexact=nombre)
        if excluir_id:
            qs = qs.exclude(pk=excluir_id)
        return qs.exists()

    @staticmethod
    def contar_encuentros(sede_id: int) -> int:
        return Encuentro.objects.filter(sede_id=sede_id).count()

    @staticmethod
    def proximos_encuentros(sede_id: int, desde, limite: int = 5):
        return (Encuentro.objects.filter(sede_id=sede_id, inicio__gte=desde)
                .select_related('evento', 'equipo_local', 'equipo_visitante').order_by('inicio')[:limite])

    @staticmethod
    def create(nombre: str, ciudad: str, direccion: str, capacidad: int, activa: bool = True) -> Sede:
        return Sede.objects.create(nombre=nombre, ciudad=ciudad, direccion=direccion,
                                   capacidad=capacidad, activa=activa)

    @staticmethod
    def update(sede: Sede, **campos) -> Sede:
        for k, v in campos.items():
            setattr(sede, k, v)
        sede.save(update_fields=list(campos) or None)
        return sede

    @staticmethod
    def delete(sede_id: int) -> bool:
        borrados, _ = Sede.objects.filter(pk=sede_id).delete()
        return borrados > 0

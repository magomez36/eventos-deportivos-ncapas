"""Repository de Equipos (según GuiaEstudiante.md): único punto ORM del módulo."""
from typing import Optional

from django.db.models import Count, Q, QuerySet

from eventos.models import Deporte, Encuentro, Equipo, Incidencia


class EquipoRepository:
    """Repositorio para operaciones de acceso a datos de Equipo"""

    @staticmethod
    def _base() -> QuerySet:
        return Equipo.objects.select_related('deporte').annotate(
            total_local=Count('encuentros_local', distinct=True),
            total_visitante=Count('encuentros_visitante', distinct=True),
            total_incidencias=Count('incidencias', distinct=True),
        )

    @staticmethod
    def get_all(q: str = None, deporte_id: int = None, ciudad: str = None) -> QuerySet:
        """Obtener todos los equipos, con búsqueda y filtros opcionales"""
        qs = EquipoRepository._base()
        if q:
            qs = qs.filter(Q(nombre__icontains=q) | Q(ciudad__icontains=q))
        if deporte_id:
            qs = qs.filter(deporte_id=deporte_id)
        if ciudad:
            qs = qs.filter(ciudad__iexact=ciudad)
        return qs.order_by('nombre')

    @staticmethod
    def get_by_id(equipo_id: int) -> Optional[Equipo]:
        """Obtener un equipo por su ID"""
        return EquipoRepository._base().filter(pk=equipo_id).first()

    @staticmethod
    def get_by_deporte(deporte_id: int) -> QuerySet:
        """Obtener equipos filtrados por deporte"""
        return EquipoRepository.get_all(deporte_id=deporte_id)

    @staticmethod
    def existe_nombre(nombre: str, excluir_id: int = None) -> bool:
        qs = Equipo.objects.filter(nombre__iexact=nombre)
        if excluir_id:
            qs = qs.exclude(pk=excluir_id)
        return qs.exists()

    @staticmethod
    def deporte_existe(deporte_id: int) -> bool:
        return Deporte.objects.filter(pk=deporte_id).exists()

    @staticmethod
    def contar_historial(equipo_id: int) -> dict:
        return {
            'encuentros': Encuentro.objects.filter(Q(equipo_local_id=equipo_id) | Q(equipo_visitante_id=equipo_id)).count(),
            'incidencias': Incidencia.objects.filter(equipo_id=equipo_id).count(),
        }

    @staticmethod
    def ultimos_encuentros(equipo_id: int, limite: int = 5):
        return (Encuentro.objects.filter(Q(equipo_local_id=equipo_id) | Q(equipo_visitante_id=equipo_id))
                .select_related('evento', 'sede', 'equipo_local', 'equipo_visitante').order_by('-inicio')[:limite])

    @staticmethod
    def create(nombre: str, deporte_id: int, ciudad: str, fecha_fundacion=None) -> Equipo:
        """Crear un nuevo equipo"""
        return Equipo.objects.create(nombre=nombre, deporte_id=deporte_id, ciudad=ciudad,
                                     fecha_fundacion=fecha_fundacion)

    @staticmethod
    def update(equipo: Equipo, **campos) -> Equipo:
        """Actualizar un equipo existente (solo los campos indicados; fecha_fundacion admite None)"""
        for k, v in campos.items():
            setattr(equipo, k, v)
        equipo.save(update_fields=list(campos) or None)
        return equipo

    @staticmethod
    def delete(equipo_id: int) -> bool:
        """Eliminar un equipo por su ID"""
        borrados, _ = Equipo.objects.filter(pk=equipo_id).delete()
        return borrados > 0

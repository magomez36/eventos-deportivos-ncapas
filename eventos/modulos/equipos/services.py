"""Servicio con lógica de negocio para Equipo (GuiaEstudiante.md)."""
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .repositories import EquipoRepository


def _texto(valor, etiqueta, max_len=100):
    limpio = str(valor).strip() if valor is not None else ''
    if not limpio:
        raise ValidationError(f"{etiqueta} es obligatorio(a)")
    if len(limpio) > max_len:
        raise ValidationError(f"{etiqueta} no puede superar {max_len} caracteres")
    return limpio


def _deporte(deporte_id):
    try:
        deporte_id = int(deporte_id)
    except (TypeError, ValueError):
        raise ValidationError("Debe seleccionar un deporte válido")
    if not EquipoRepository.deporte_existe(deporte_id):
        raise ValidationError(f"El deporte con ID {deporte_id} no existe")
    return deporte_id


def _fecha(fecha):
    if fecha is None:
        return None
    if not isinstance(fecha, date):
        raise ValidationError("La fecha de fundación no es válida")
    if fecha > timezone.localdate():
        raise ValidationError("La fecha de fundación no puede ser futura")
    return fecha


class EquipoService:
    """Servicio con lógica de negocio para Equipo"""

    @staticmethod
    def obtener_todos(q: str = None, deporte_id: int = None, ciudad: str = None):
        """Obtener todos los equipos"""
        return EquipoRepository.get_all((q or '').strip() or None, deporte_id, (ciudad or '').strip() or None)

    @staticmethod
    def obtener_por_id(equipo_id: int):
        """Obtener un equipo por su ID"""
        return EquipoRepository.get_by_id(equipo_id)

    @staticmethod
    def obtener_por_deporte(deporte_id: int):
        """Obtener equipos filtrados por deporte"""
        return EquipoRepository.get_by_deporte(deporte_id)

    @staticmethod
    def ultimos_encuentros(equipo_id: int):
        return EquipoRepository.ultimos_encuentros(equipo_id)

    @staticmethod
    @transaction.atomic
    def crear(nombre, deporte_id, ciudad, fecha_fundacion=None):
        """Crear un nuevo equipo con validaciones de negocio"""
        nombre = _texto(nombre, 'El nombre del equipo')
        ciudad = _texto(ciudad, 'La ciudad del equipo')
        deporte_id = _deporte(deporte_id)
        fecha_fundacion = _fecha(fecha_fundacion)
        if EquipoRepository.existe_nombre(nombre):
            raise ValidationError(f"Ya existe un equipo con el nombre '{nombre}'")
        equipo = EquipoRepository.create(nombre, deporte_id, ciudad, fecha_fundacion)
        return EquipoRepository.get_by_id(equipo.id)

    @staticmethod
    @transaction.atomic
    def actualizar(equipo_id: int, **datos):
        """Actualizar un equipo existente con validaciones"""
        equipo = EquipoRepository.get_by_id(equipo_id)
        if not equipo:
            raise ValidationError(f"No se encontró el equipo con ID {equipo_id}")
        campos = {}
        if 'nombre' in datos:
            campos['nombre'] = _texto(datos['nombre'], 'El nombre del equipo')
            if EquipoRepository.existe_nombre(campos['nombre'], excluir_id=equipo_id):
                raise ValidationError(f"Ya existe otro equipo con el nombre '{campos['nombre']}'")
        if 'ciudad' in datos:
            campos['ciudad'] = _texto(datos['ciudad'], 'La ciudad del equipo')
        if 'deporte_id' in datos:
            nuevo = _deporte(datos['deporte_id'])
            hist = EquipoRepository.contar_historial(equipo_id)
            if nuevo != equipo.deporte_id and hist['encuentros']:
                raise ValidationError("No se puede cambiar el deporte de un equipo con encuentros registrados")
            campos['deporte_id'] = nuevo
        if 'fecha_fundacion' in datos:
            campos['fecha_fundacion'] = _fecha(datos['fecha_fundacion'])
        if campos:
            EquipoRepository.update(equipo, **campos)
        return EquipoRepository.get_by_id(equipo_id)

    @staticmethod
    @transaction.atomic
    def eliminar(equipo_id: int) -> bool:
        """Eliminar un equipo solo si no tiene historial (encuentros o sanciones)"""
        equipo = EquipoRepository.get_by_id(equipo_id)
        if not equipo:
            raise ValidationError(f"No se encontró el equipo con ID {equipo_id}")
        hist = EquipoRepository.contar_historial(equipo_id)
        if hist['encuentros'] or hist['incidencias']:
            raise ValidationError(
                f"No se puede eliminar el equipo '{equipo.nombre}' porque tiene historial: "
                f"{hist['encuentros']} encuentro(s) y {hist['incidencias']} incidencia(s)/sanción(es)")
        return EquipoRepository.delete(equipo_id)

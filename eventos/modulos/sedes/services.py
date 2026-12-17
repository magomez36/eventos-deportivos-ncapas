"""Reglas de negocio de Sedes."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .repositories import SedeRepository



def _texto(valor, etiqueta, max_len):
    limpio = (valor or '').strip() if isinstance(valor, str) or valor is None else str(valor).strip()
    if not limpio:
        raise ValidationError(f"{etiqueta} es obligatorio(a)")
    if len(limpio) > max_len:
        raise ValidationError(f"{etiqueta} no puede superar {max_len} caracteres")
    return limpio


def _capacidad(valor):
    try:
        cap = int(valor)
    except (TypeError, ValueError):
        raise ValidationError("La capacidad debe ser un número entero positivo")
    if isinstance(valor, float) and not float(valor).is_integer():
        raise ValidationError("La capacidad debe ser un número entero positivo")
    if cap <= 0:
        raise ValidationError("La capacidad debe ser un número entero positivo")
    return cap


def _bool(valor):
    if isinstance(valor, bool):
        return valor
    if str(valor).strip().lower() in ('1', 'true', 'si', 'sí', 'on'):
        return True
    if str(valor).strip().lower() in ('0', 'false', 'no', 'off', ''):
        return False
    raise ValidationError("El campo activa debe ser verdadero o falso")


class SedeService:

    @staticmethod
    def obtener_todas(q: str = None, activa=None, ciudad: str = None):
        activa = None if activa in (None, '') else _bool(activa)
        return SedeRepository.get_all((q or '').strip() or None, activa, (ciudad or '').strip() or None)

    @staticmethod
    def obtener_por_id(sede_id: int):
        return SedeRepository.get_by_id(sede_id)

    @staticmethod
    def proximos_encuentros(sede_id: int):
        return SedeRepository.proximos_encuentros(sede_id, timezone.now())

    @staticmethod
    @transaction.atomic
    def crear(nombre, ciudad, direccion, capacidad, activa=True):
        nombre = _texto(nombre, 'El nombre de la sede', 150)
        ciudad = _texto(ciudad, 'La ciudad', 100)
        direccion = _texto(direccion, 'La dirección', 255)
        capacidad = _capacidad(capacidad)
        if SedeRepository.existe_nombre(nombre):
            raise ValidationError(f"Ya existe una sede con el nombre '{nombre}'")
        sede = SedeRepository.create(nombre, ciudad, direccion, capacidad, _bool(activa))
        return SedeRepository.get_by_id(sede.id)

    @staticmethod
    @transaction.atomic
    def actualizar(sede_id: int, **datos):
        sede = SedeRepository.get_by_id(sede_id)
        if not sede:
            raise ValidationError(f"No se encontró la sede con ID {sede_id}")
        campos = {}
        if 'nombre' in datos:
            campos['nombre'] = _texto(datos['nombre'], 'El nombre de la sede', 150)
            if SedeRepository.existe_nombre(campos['nombre'], excluir_id=sede_id):
                raise ValidationError(f"Ya existe otra sede con el nombre '{campos['nombre']}'")
        if 'ciudad' in datos:
            campos['ciudad'] = _texto(datos['ciudad'], 'La ciudad', 100)
        if 'direccion' in datos:
            campos['direccion'] = _texto(datos['direccion'], 'La dirección', 255)
        if 'capacidad' in datos:
            campos['capacidad'] = _capacidad(datos['capacidad'])
        if 'activa' in datos:
            campos['activa'] = _bool(datos['activa'])
        if campos:
            SedeRepository.update(sede, **campos)
        return SedeRepository.get_by_id(sede_id)

    @staticmethod
    def cambiar_estado(sede_id: int, activa) -> object:
        return SedeService.actualizar(sede_id, activa=activa)

    @staticmethod
    @transaction.atomic
    def eliminar(sede_id: int) -> bool:
        sede = SedeRepository.get_by_id(sede_id)
        if not sede:
            raise ValidationError(f"No se encontró la sede con ID {sede_id}")
        n = SedeRepository.contar_encuentros(sede_id)
        if n:
            raise ValidationError(
                f"No se puede eliminar la sede '{sede.nombre}' porque tiene {n} encuentro(s) asociado(s); "
                "desactívela en su lugar")
        return SedeRepository.delete(sede_id)

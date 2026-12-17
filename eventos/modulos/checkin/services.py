"""Reglas de negocio de acreditación y check-in."""
import secrets

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from .repositories import AcreditacionRepository

_ALFABETO = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'  # sin caracteres ambiguos


class AcreditacionService:
    @staticmethod
    def listar(evento_id=None, estado=None, q=None):
        if estado and estado not in ('pendiente', 'registrado'):
            raise ValidationError('Estado de filtro inválido')
        return AcreditacionRepository.listar(evento_id, estado, (q or '').strip() or None)

    @staticmethod
    def obtener(pk: int):
        a = AcreditacionRepository.get_by_id(pk)
        if not a:
            raise ValidationError(f'No se encontró la acreditación con ID {pk}')
        return a

    @staticmethod
    def _generar_codigo(evento_id: int) -> str:
        for _ in range(10):
            codigo = f"ACR-{evento_id}-{''.join(secrets.choice(_ALFABETO) for _ in range(8))}"
            if not AcreditacionRepository.codigo_existe(codigo):
                return codigo
        raise ValidationError('No se pudo generar un código único; intente de nuevo')

    @staticmethod
    def acreditar(inscripcion_id: int):
        insc = AcreditacionRepository.get_inscripcion(inscripcion_id)
        if not insc:
            raise ValidationError(f'No se encontró la inscripción con ID {inscripcion_id}')
        if AcreditacionRepository.existe_para_inscripcion(inscripcion_id):
            raise ValidationError('Ya existe una acreditación para esta inscripción')
        try:
            with transaction.atomic():
                acred = AcreditacionRepository.create(
                    inscripcion_id, AcreditacionService._generar_codigo(insc.evento_id))
        except IntegrityError:
            # Carrera: otra petición acreditó primero (OneToOne único) → 409 sin duplicar.
            raise ValidationError('Ya existe una acreditación para esta inscripción')
        return AcreditacionRepository.get_by_id(acred.pk)

    @staticmethod
    def registrar(pk: int):
        """Registra la asistencia una sola vez. Un segundo intento → 409 sin tocar el timestamp."""
        with transaction.atomic():
            if not AcreditacionRepository.get_by_id(pk):
                raise ValidationError(f'No se encontró la acreditación con ID {pk}')
            if not AcreditacionRepository.marcar_checkin(pk):
                raise ValidationError('Ya existe un check-in registrado para esta acreditación')
        return AcreditacionRepository.get_by_id(pk)

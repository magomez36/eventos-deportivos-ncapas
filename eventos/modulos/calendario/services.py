"""Reglas de negocio del Calendario de encuentros."""
from django.core.exceptions import ValidationError
from django.db import transaction

from eventos.models import Encuentro

from .repositories import CatalogoRepository, EncuentroRepository

E = Encuentro
# Transición de estados: un finalizado es terminal y nunca vuelve a programado.
TRANSICIONES = {
    E.ESTADO_PROGRAMADO: {E.ESTADO_EN_CURSO, E.ESTADO_CANCELADO},
    E.ESTADO_EN_CURSO: {E.ESTADO_FINALIZADO, E.ESTADO_CANCELADO},
    E.ESTADO_FINALIZADO: set(),
    E.ESTADO_CANCELADO: {E.ESTADO_PROGRAMADO},  # reprogramar (se revalidan los solapes)
}
ESTADOS_VALIDOS = {e for e, _ in E.ESTADOS}
CAMPOS = ('evento_id', 'sede_id', 'equipo_local_id', 'equipo_visitante_id', 'inicio', 'fin',
          'estado', 'marcador_local', 'marcador_visitante')


class EncuentroService:
    @staticmethod
    def listar(evento_id=None, estado=None, desde=None, hasta=None):
        if estado and estado not in ESTADOS_VALIDOS:
            raise ValidationError('Estado de filtro inválido')
        return EncuentroRepository.listar(evento_id, estado, desde, hasta)

    @staticmethod
    def obtener(pk: int):
        enc = EncuentroRepository.get_by_id(pk)
        if not enc:
            raise ValidationError(f'No se encontró el encuentro con ID {pk}')
        return enc

    @staticmethod
    def catalogos():
        return {'eventos': CatalogoRepository.eventos(), 'sedes': CatalogoRepository.sedes_activas(),
                'equipos': CatalogoRepository.equipos()}

    # ------------------------------ escritura -------------------------------
    @staticmethod
    def crear(**d) -> Encuentro:
        d.setdefault('estado', E.ESTADO_PROGRAMADO)
        d.setdefault('marcador_local', None)
        d.setdefault('marcador_visitante', None)
        if d['estado'] != E.ESTADO_PROGRAMADO:
            raise ValidationError('Un encuentro nuevo debe crearse en estado programado')
        with transaction.atomic():
            EncuentroService._bloquear(d)
            EncuentroService._validar(d, actual=None)
            return EncuentroRepository.create(**{k: d[k] for k in CAMPOS})

    @staticmethod
    def actualizar(pk: int, **cambios) -> Encuentro:
        with transaction.atomic():
            actual = EncuentroRepository.get_for_update(pk)
            if not actual:
                raise ValidationError(f'No se encontró el encuentro con ID {pk}')
            d = {c: getattr(actual, c) for c in CAMPOS}
            d.update({k: v for k, v in cambios.items() if k in CAMPOS})
            if actual.estado == E.ESTADO_FINALIZADO:
                # Finalizado: solo se corrige el marcador; no se reprograma ni cambia de estado.
                if any(d[c] != getattr(actual, c) for c in CAMPOS
                       if c not in ('marcador_local', 'marcador_visitante')):
                    raise ValidationError('Un encuentro finalizado solo permite corregir el marcador')
            elif d['estado'] != actual.estado and d['estado'] not in TRANSICIONES.get(actual.estado, set()):
                raise ValidationError(
                    f"Transición de estado no permitida: {actual.estado} → {d['estado']}")
            EncuentroService._bloquear(d)
            EncuentroService._validar(d, actual=actual)
            return EncuentroRepository.update(actual, **{k: d[k] for k in CAMPOS})

    @staticmethod
    def eliminar(pk: int):
        with transaction.atomic():
            enc = EncuentroRepository.get_for_update(pk)
            if not enc:
                raise ValidationError(f'No se encontró el encuentro con ID {pk}')
            if enc.estado in (E.ESTADO_FINALIZADO, E.ESTADO_EN_CURSO):
                raise ValidationError('No se puede eliminar un encuentro en curso o finalizado; cancélelo')
            EncuentroRepository.delete(enc)

    # ------------------------------ validación ------------------------------
    @staticmethod
    def _bloquear(d):
        if d.get('sede_id') and d.get('equipo_local_id') and d.get('equipo_visitante_id'):
            EncuentroRepository.bloquear_recursos(
                d['sede_id'], {d['equipo_local_id'], d['equipo_visitante_id']})

    @staticmethod
    def _validar(d, actual):
        if d['estado'] not in ESTADOS_VALIDOS:
            raise ValidationError('Estado inválido')
        if d['equipo_local_id'] == d['equipo_visitante_id']:
            raise ValidationError('El equipo local y el visitante deben ser distintos')
        if d['fin'] <= d['inicio']:
            raise ValidationError('La fecha de fin debe ser posterior al inicio')

        evento = CatalogoRepository.evento(d['evento_id'])
        if not evento:
            raise ValidationError('No se encontró el evento indicado')
        sede = CatalogoRepository.sede(d['sede_id'])
        if not sede:
            raise ValidationError('No se encontró la sede indicada')
        local = CatalogoRepository.equipo(d['equipo_local_id'])
        visita = CatalogoRepository.equipo(d['equipo_visitante_id'])
        if not local or not visita:
            raise ValidationError('No se encontró el equipo indicado')
        if local.deporte_id != evento.deporte_id or visita.deporte_id != evento.deporte_id:
            raise ValidationError(f'Los equipos deben practicar {evento.deporte.nombre}, el deporte del evento')

        # Marcador: ambos o ninguno, nunca negativo, y solo con el partido iniciado.
        ml, mv = d['marcador_local'], d['marcador_visitante']
        if (ml is None) != (mv is None):
            raise ValidationError('Debe indicar el marcador de ambos equipos')
        if ml is not None:
            if ml < 0 or mv < 0:
                raise ValidationError('El marcador no puede ser negativo')
            if d['estado'] in (E.ESTADO_PROGRAMADO, E.ESTADO_CANCELADO):
                raise ValidationError('Un encuentro programado o cancelado no puede tener marcador')

        # Recursos libres solo si el encuentro seguirá activo (no cancelado).
        if d['estado'] != E.ESTADO_CANCELADO:
            reprograma = (actual is None or actual.estado == E.ESTADO_CANCELADO or any(
                d[c] != getattr(actual, c) for c in ('sede_id', 'equipo_local_id', 'equipo_visitante_id',
                                                      'inicio', 'fin')))
            if reprograma and not sede.activa:
                raise ValidationError(f'La sede {sede.nombre} está inactiva')
            excluir = actual.pk if actual else None
            if EncuentroRepository.solapados_sede(d['sede_id'], d['inicio'], d['fin'], excluir).exists():
                raise ValidationError(f'Ya existe un encuentro en la sede {sede.nombre} en ese horario')
            for eq in (local, visita):
                if EncuentroRepository.solapados_equipo(eq.pk, d['inicio'], d['fin'], excluir).exists():
                    raise ValidationError(f'Ya existe un encuentro del equipo {eq.nombre} en ese horario')

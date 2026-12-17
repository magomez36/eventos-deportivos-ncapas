"""Reglas de negocio de incidencias y sanciones.

- Una incidencia puede ser general (sin destinatario) o dirigida a UN participante o UN equipo.
- Una sanción exige exactamente un destinatario, nunca ambos.
- El participante destinatario debe estar inscrito en el evento.
- El equipo destinatario debe ser del mismo deporte que el evento.
- Se conserva el historial: no se borra, se resuelve (y se puede reabrir).
"""
from django.core.exceptions import ValidationError
from django.db import transaction

from eventos.models import Incidencia

from .repositories import IncidenciaRepository

TIPOS = dict(Incidencia.TIPOS)
GRAVEDADES = dict(Incidencia.GRAVEDADES)
ESTADOS = dict(Incidencia.ESTADOS)
DESCRIPCION_MIN = 5
DESCRIPCION_MAX = 2000


class ConflictoEstado(ValidationError):
    """La operación no tiene sentido en el estado actual (la API la traduce a 409)."""


def _validar_enum(valor, opciones, campo, nombre):
    if valor not in opciones:
        validos = ', '.join(opciones)
        raise ValidationError({campo: f'{nombre} inválido: «{valor}». Valores permitidos: {validos}'})


class SancionService:

    @staticmethod
    def listar(evento_id=None, tipo=None, gravedad=None, estado=None):
        if tipo:
            _validar_enum(tipo, TIPOS, 'tipo', 'Tipo')
        if gravedad:
            _validar_enum(gravedad, GRAVEDADES, 'gravedad', 'Gravedad')
        if estado:
            _validar_enum(estado, ESTADOS, 'estado', 'Estado')
        return IncidenciaRepository.listar(evento_id, tipo, gravedad, estado)

    @staticmethod
    def obtener(incidencia_id: int):
        incidencia = IncidenciaRepository.obtener(incidencia_id)
        if not incidencia:
            raise ValidationError(f'No se encontró la incidencia con ID {incidencia_id}')
        return incidencia

    @staticmethod
    def opciones(evento_id=None):
        """Catálogos del formulario: enums y destinatarios válidos para el evento."""
        datos = {'tipos': TIPOS, 'gravedades': GRAVEDADES, 'estados': ESTADOS,
                 'evento': None, 'participantes': [], 'equipos': []}
        if evento_id is not None:
            evento = SancionService._evento(evento_id)
            datos['evento'] = evento
            datos['participantes'] = list(IncidenciaRepository.participantes_inscritos(evento.id))
            datos['equipos'] = list(IncidenciaRepository.equipos_del_deporte(evento.deporte_id))
        return datos

    @staticmethod
    @transaction.atomic
    def registrar(evento_id, tipo, gravedad, descripcion, participante_id=None, equipo_id=None):
        campos = SancionService._validar(evento_id, tipo, gravedad, descripcion, participante_id, equipo_id)
        incidencia = IncidenciaRepository.crear(estado='abierta', **campos)
        return IncidenciaRepository.obtener(incidencia.id)

    @staticmethod
    @transaction.atomic
    def actualizar(incidencia_id: int, cambios: dict):
        """Edita una incidencia abierta. `cambios` solo trae las claves enviadas."""
        incidencia = SancionService._bloquear(incidencia_id)
        if incidencia.estado == 'resuelta':
            raise ConflictoEstado('No se puede editar una incidencia resuelta; reábrala primero')
        final = {
            'evento_id': cambios.get('evento_id', incidencia.evento_id),
            'tipo': cambios.get('tipo', incidencia.tipo),
            'gravedad': cambios.get('gravedad', incidencia.gravedad),
            'descripcion': cambios.get('descripcion', incidencia.descripcion),
            'participante_id': cambios.get('participante_id', incidencia.participante_id),
            'equipo_id': cambios.get('equipo_id', incidencia.equipo_id),
        }
        campos = SancionService._validar(**final)
        IncidenciaRepository.guardar(incidencia, campos)
        return IncidenciaRepository.obtener(incidencia.id)

    @staticmethod
    @transaction.atomic
    def resolver(incidencia_id: int):
        incidencia = SancionService._bloquear(incidencia_id)
        if incidencia.estado == 'resuelta':
            raise ConflictoEstado('La incidencia ya está resuelta')
        IncidenciaRepository.guardar(incidencia, {'estado': 'resuelta'})
        return IncidenciaRepository.obtener(incidencia.id)

    @staticmethod
    @transaction.atomic
    def reabrir(incidencia_id: int):
        incidencia = SancionService._bloquear(incidencia_id)
        if incidencia.estado == 'abierta':
            raise ConflictoEstado('La incidencia ya está abierta')
        IncidenciaRepository.guardar(incidencia, {'estado': 'abierta'})
        return IncidenciaRepository.obtener(incidencia.id)

    # ------------------------------ internos -------------------------------

    @staticmethod
    def _bloquear(incidencia_id):
        incidencia = IncidenciaRepository.obtener_para_actualizar(incidencia_id)
        if not incidencia:
            raise ValidationError(f'No se encontró la incidencia con ID {incidencia_id}')
        return incidencia

    @staticmethod
    def _evento(evento_id):
        evento = IncidenciaRepository.obtener_evento(evento_id)
        if not evento:
            raise ValidationError(f'No se encontró el evento con ID {evento_id}')
        return evento

    @staticmethod
    def _validar(evento_id, tipo, gravedad, descripcion, participante_id=None, equipo_id=None):
        _validar_enum(tipo, TIPOS, 'tipo', 'Tipo')
        _validar_enum(gravedad, GRAVEDADES, 'gravedad', 'Gravedad')
        texto = (descripcion or '').strip()
        if len(texto) < DESCRIPCION_MIN:
            raise ValidationError({'descripcion': f'La descripción debe tener al menos {DESCRIPCION_MIN} caracteres'})
        if len(texto) > DESCRIPCION_MAX:
            raise ValidationError({'descripcion': f'La descripción admite como máximo {DESCRIPCION_MAX} caracteres'})

        evento = SancionService._evento(evento_id)
        participante, equipo = SancionService._destinatario(evento, tipo, participante_id, equipo_id)
        return {'evento': evento, 'tipo': tipo, 'gravedad': gravedad, 'descripcion': texto,
                'participante': participante, 'equipo': equipo}

    @staticmethod
    def _destinatario(evento, tipo, participante_id, equipo_id):
        """Exactamente un destinatario en sanciones; como máximo uno en incidencias."""
        if participante_id and equipo_id:
            raise ValidationError({'destinatario': 'Indique un participante o un equipo, no ambos'})
        if tipo == Incidencia.TIPO_SANCION and not (participante_id or equipo_id):
            raise ValidationError({'destinatario': 'Una sanción requiere un destinatario: participante o equipo'})

        participante = equipo = None
        if participante_id:
            participante = IncidenciaRepository.obtener_participante(participante_id)
            if not participante:
                raise ValidationError({'destinatario': f'No existe el participante con ID {participante_id}'})
            if not IncidenciaRepository.participante_inscrito(evento.id, participante.id):
                raise ValidationError(
                    {'destinatario': f'{participante.nombre_completo} no está inscrito en «{evento.nombre}»'})
        if equipo_id:
            equipo = IncidenciaRepository.obtener_equipo(equipo_id)
            if not equipo:
                raise ValidationError({'destinatario': f'No existe el equipo con ID {equipo_id}'})
            if equipo.deporte_id != evento.deporte_id:
                raise ValidationError({'destinatario': (
                    f'El equipo «{equipo.nombre}» es de {equipo.deporte.nombre} y el evento '
                    f'«{evento.nombre}» es de {evento.deporte.nombre}')})
        return participante, equipo

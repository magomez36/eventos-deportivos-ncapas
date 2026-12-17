from django.db import models
from django.core.validators import EmailValidator
from django.utils import timezone


class Deporte(models.Model):
    """Modelo para representar un deporte"""
    nombre = models.CharField(max_length=100, unique=True, verbose_name="Nombre")
    descripcion = models.TextField(blank=True, null=True, verbose_name="Descripción")
    fecha_creacion = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de Creación")

    class Meta:
        verbose_name = "Deporte"
        verbose_name_plural = "Deportes"
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Participante(models.Model):
    """Modelo para representar un participante"""
    nombre = models.CharField(max_length=100, verbose_name="Nombre")
    apellido = models.CharField(max_length=100, verbose_name="Apellido")
    email = models.EmailField(unique=True, validators=[EmailValidator()], verbose_name="Email")
    telefono = models.CharField(max_length=20, blank=True, null=True, verbose_name="Teléfono")
    fecha_creacion = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de Creación")

    class Meta:
        verbose_name = "Participante"
        verbose_name_plural = "Participantes"
        ordering = ['apellido', 'nombre']

    def __str__(self):
        return f"{self.nombre} {self.apellido}"

    @property
    def nombre_completo(self):
        return f"{self.nombre} {self.apellido}"


class Evento(models.Model):
    """Modelo para representar un evento deportivo"""
    nombre = models.CharField(max_length=200, verbose_name="Nombre")
    deporte = models.ForeignKey(
        Deporte,
        on_delete=models.CASCADE,
        related_name='eventos',
        verbose_name="Deporte"
    )
    fecha = models.DateTimeField(verbose_name="Fecha del Evento")
    lugar = models.CharField(max_length=200, verbose_name="Lugar")
    descripcion = models.TextField(blank=True, null=True, verbose_name="Descripción")
    participantes = models.ManyToManyField(
        Participante,
        through='EventoParticipante',
        related_name='eventos',
        verbose_name="Participantes"
    )
    fecha_creacion = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de Creación")

    class Meta:
        verbose_name = "Evento"
        verbose_name_plural = "Eventos"
        ordering = ['-fecha']

    def __str__(self):
        return f"{self.nombre} - {self.deporte.nombre}"


class EventoParticipante(models.Model):
    """Modelo intermedio para la relación Many-to-Many entre Evento y Participante"""
    evento = models.ForeignKey(Evento, on_delete=models.CASCADE, verbose_name="Evento")
    participante = models.ForeignKey(Participante, on_delete=models.CASCADE, verbose_name="Participante")
    fecha_inscripcion = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de Inscripción")
    numero_inscripcion = models.CharField(max_length=50, blank=True, null=True, verbose_name="Número de Inscripción")

    class Meta:
        verbose_name = "Inscripción"
        verbose_name_plural = "Inscripciones"
        unique_together = ['evento', 'participante']
        ordering = ['-fecha_inscripcion']

    def __str__(self):
        return f"{self.participante.nombre_completo} - {self.evento.nombre}"


# ---------------------------------------------------------------------------
# Contrato común ARENA (ver docs/CONTRATO_EQUIPO.md). No modificar sin el líder.
# ---------------------------------------------------------------------------

class Sede(models.Model):
    """Recinto donde se disputan encuentros."""
    nombre = models.CharField(max_length=150, unique=True, verbose_name="Nombre")
    ciudad = models.CharField(max_length=100, verbose_name="Ciudad")
    direccion = models.CharField(max_length=255, verbose_name="Dirección")
    capacidad = models.PositiveIntegerField(verbose_name="Capacidad")
    activa = models.BooleanField(default=True, verbose_name="Activa")

    class Meta:
        verbose_name = "Sede"
        verbose_name_plural = "Sedes"
        ordering = ['nombre']
        constraints = [
            models.CheckConstraint(check=models.Q(capacidad__gt=0), name='sede_capacidad_positiva'),
        ]

    def __str__(self):
        return self.nombre


class Equipo(models.Model):
    """Equipo deportivo (ejemplo de la GuiaEstudiante)."""
    nombre = models.CharField(max_length=100, unique=True, verbose_name="Nombre")
    deporte = models.ForeignKey(
        Deporte, on_delete=models.PROTECT, related_name='equipos', verbose_name="Deporte"
    )
    ciudad = models.CharField(max_length=100, verbose_name="Ciudad")
    fecha_fundacion = models.DateField(blank=True, null=True, verbose_name="Fecha de Fundación")
    fecha_creacion = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de Creación")

    class Meta:
        verbose_name = "Equipo"
        verbose_name_plural = "Equipos"
        ordering = ['nombre']

    def __str__(self):
        return f"{self.nombre} ({self.deporte.nombre})"


class Encuentro(models.Model):
    """Partido programado dentro de un evento."""
    ESTADO_PROGRAMADO = 'programado'
    ESTADO_EN_CURSO = 'en_curso'
    ESTADO_FINALIZADO = 'finalizado'
    ESTADO_CANCELADO = 'cancelado'
    ESTADOS = [
        (ESTADO_PROGRAMADO, 'Programado'),
        (ESTADO_EN_CURSO, 'En curso'),
        (ESTADO_FINALIZADO, 'Finalizado'),
        (ESTADO_CANCELADO, 'Cancelado'),
    ]

    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name='encuentros', verbose_name="Evento")
    sede = models.ForeignKey(Sede, on_delete=models.PROTECT, related_name='encuentros', verbose_name="Sede")
    equipo_local = models.ForeignKey(
        Equipo, on_delete=models.PROTECT, related_name='encuentros_local', verbose_name="Equipo local"
    )
    equipo_visitante = models.ForeignKey(
        Equipo, on_delete=models.PROTECT, related_name='encuentros_visitante', verbose_name="Equipo visitante"
    )
    inicio = models.DateTimeField(verbose_name="Inicio")
    fin = models.DateTimeField(verbose_name="Fin")
    estado = models.CharField(max_length=20, choices=ESTADOS, default=ESTADO_PROGRAMADO, verbose_name="Estado")
    marcador_local = models.PositiveIntegerField(blank=True, null=True, verbose_name="Marcador local")
    marcador_visitante = models.PositiveIntegerField(blank=True, null=True, verbose_name="Marcador visitante")

    class Meta:
        verbose_name = "Encuentro"
        verbose_name_plural = "Encuentros"
        ordering = ['inicio']
        constraints = [
            models.CheckConstraint(check=models.Q(fin__gt=models.F('inicio')), name='encuentro_fin_posterior_inicio'),
            models.CheckConstraint(
                check=~models.Q(equipo_local=models.F('equipo_visitante')), name='encuentro_equipos_distintos'
            ),
            models.CheckConstraint(
                check=models.Q(estado__in=['programado', 'en_curso', 'finalizado', 'cancelado']),
                name='encuentro_estado_valido',
            ),
        ]

    def __str__(self):
        return f"{self.equipo_local.nombre} vs {self.equipo_visitante.nombre}"


class Acreditacion(models.Model):
    """Credencial de una inscripción; el estado se deriva de fecha_checkin."""
    inscripcion = models.OneToOneField(
        EventoParticipante, on_delete=models.PROTECT, related_name='acreditacion', verbose_name="Inscripción"
    )
    codigo = models.CharField(max_length=40, unique=True, verbose_name="Código")
    fecha_checkin = models.DateTimeField(blank=True, null=True, verbose_name="Fecha de check-in")
    fecha_creacion = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de Creación")

    class Meta:
        verbose_name = "Acreditación"
        verbose_name_plural = "Acreditaciones"
        ordering = ['-fecha_creacion']

    @property
    def estado(self):
        return 'registrado' if self.fecha_checkin else 'pendiente'

    def __str__(self):
        return self.codigo


class Incidencia(models.Model):
    """Incidencia o sanción dentro de un evento."""
    TIPO_INCIDENCIA = 'incidencia'
    TIPO_SANCION = 'sancion'
    TIPOS = [(TIPO_INCIDENCIA, 'Incidencia'), (TIPO_SANCION, 'Sanción')]
    GRAVEDADES = [('leve', 'Leve'), ('media', 'Media'), ('grave', 'Grave')]
    ESTADOS = [('abierta', 'Abierta'), ('resuelta', 'Resuelta')]

    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name='incidencias', verbose_name="Evento")
    participante = models.ForeignKey(
        Participante, on_delete=models.PROTECT, related_name='incidencias', blank=True, null=True,
        verbose_name="Participante"
    )
    equipo = models.ForeignKey(
        Equipo, on_delete=models.PROTECT, related_name='incidencias', blank=True, null=True, verbose_name="Equipo"
    )
    tipo = models.CharField(max_length=20, choices=TIPOS, default=TIPO_INCIDENCIA, verbose_name="Tipo")
    gravedad = models.CharField(max_length=10, choices=GRAVEDADES, default='leve', verbose_name="Gravedad")
    descripcion = models.TextField(verbose_name="Descripción")
    estado = models.CharField(max_length=10, choices=ESTADOS, default='abierta', verbose_name="Estado")
    fecha_creacion = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de Creación")

    class Meta:
        verbose_name = "Incidencia"
        verbose_name_plural = "Incidencias"
        ordering = ['-fecha_creacion']
        constraints = [
            models.CheckConstraint(
                check=~models.Q(participante__isnull=False, equipo__isnull=False),
                name='incidencia_un_solo_destinatario',
            ),
            models.CheckConstraint(
                check=~models.Q(tipo='sancion', participante__isnull=True, equipo__isnull=True),
                name='sancion_requiere_destinatario',
            ),
            models.CheckConstraint(check=models.Q(tipo__in=['incidencia', 'sancion']), name='incidencia_tipo_valido'),
            models.CheckConstraint(
                check=models.Q(gravedad__in=['leve', 'media', 'grave']), name='incidencia_gravedad_valida'
            ),
            models.CheckConstraint(check=models.Q(estado__in=['abierta', 'resuelta']), name='incidencia_estado_valido'),
        ]

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.evento.nombre}"

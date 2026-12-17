"""Carga idempotente de datos sintéticos de catálogos para la demo ARENA.

Uso: python manage.py seed_demo
Crea (si no existen) deportes, participantes, un evento futuro e inscripciones.
No borra ni modifica datos existentes.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from eventos.models import Deporte, Evento, EventoParticipante, Participante

DEPORTES = [
    ('Fútbol', 'Fútbol 11 reglamentario'),
    ('Baloncesto', 'Baloncesto FIBA'),
    ('Voleibol', 'Voleibol de sala'),
]
PARTICIPANTES = [
    ('Ana', 'Torres', 'ana.torres@demo.arena.local', '0990000001'),
    ('Luis', 'Mora', 'luis.mora@demo.arena.local', '0990000002'),
    ('Carla', 'Vega', 'carla.vega@demo.arena.local', '0990000003'),
    ('Diego', 'Paz', 'diego.paz@demo.arena.local', ''),
]
EVENTOS = [
    ('Copa ARENA Demo', 'Fútbol', 30, 'Estadio Demo Norte'),
    ('Liga Interbarrial Demo', 'Baloncesto', 45, 'Coliseo Demo Sur'),
]


class Command(BaseCommand):
    help = 'Carga datos sintéticos de demo de forma idempotente'

    @transaction.atomic
    def handle(self, *args, **options):
        creados = 0
        deportes = {}
        for nombre, desc in DEPORTES:
            d, c = Deporte.objects.get_or_create(nombre=nombre, defaults={'descripcion': desc})
            deportes[nombre] = d
            creados += c
        parts = []
        for nombre, apellido, email, tel in PARTICIPANTES:
            p, c = Participante.objects.get_or_create(
                email=email, defaults={'nombre': nombre, 'apellido': apellido, 'telefono': tel or None})
            parts.append(p)
            creados += c
        for nombre, deporte, dias, lugar in EVENTOS:
            e, c = Evento.objects.get_or_create(
                nombre=nombre,
                defaults={'deporte': deportes[deporte], 'lugar': lugar,
                          'fecha': (timezone.now() + timedelta(days=dias)).replace(minute=0, second=0, microsecond=0),
                          'descripcion': 'Evento sintético para pruebas del equipo'})
            creados += c
            for idx, p in enumerate(parts[:3]):
                _, c = EventoParticipante.objects.get_or_create(
                    evento=e, participante=p, defaults={'numero_inscripcion': f'DEMO-{e.id}-{idx + 1:03d}'})
                creados += c
        self.stdout.write(self.style.SUCCESS(f'seed_demo: {creados} registros nuevos (idempotente)'))

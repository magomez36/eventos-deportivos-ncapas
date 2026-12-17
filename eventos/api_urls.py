"""Rutas centrales de la API. Solo el líder (base) edita este archivo."""
from django.urls import include, path

from . import api

urlpatterns = [
    path('health/', api.health, name='api_health'),
    path('health/db/', api.health_db, name='api_health_db'),
    path('csrf/', api.csrf, name='api_csrf'),

    path('deportes/', api.deportes, name='api_deportes'),
    path('deportes/<int:pk>/', api.deporte_detalle, name='api_deporte'),
    path('participantes/', api.participantes, name='api_participantes'),
    path('participantes/<int:pk>/', api.participante_detalle, name='api_participante'),
    path('eventos/', api.eventos, name='api_eventos'),
    path('eventos/<int:pk>/', api.evento_detalle, name='api_evento'),
    path('inscripciones/', api.inscripciones, name='api_inscripciones'),
    path('inscripciones/<int:pk>/', api.inscripcion_detalle, name='api_inscripcion'),

    # Módulos ARENA: cada agente completa su eventos/modulos/<modulo>/urls.py
    path('sedes/', include('eventos.modulos.sedes.urls')),
    path('equipos/', include('eventos.modulos.equipos.urls')),
    path('calendario/', include('eventos.modulos.calendario.urls')),
    path('checkin/', include('eventos.modulos.checkin.urls')),
    path('sanciones/', include('eventos.modulos.sanciones.urls')),
    path('reportes/', include('eventos.modulos.reportes.urls')),

    path('<path:resto>', api.api_not_found),
]

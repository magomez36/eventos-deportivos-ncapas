from django.urls import path

from . import api

# Montado en /api/equipos/ por eventos/api_urls.py
urlpatterns = [
    path('', api.equipos, name='api_equipos'),
    path('<int:pk>/', api.equipo_detalle, name='api_equipo'),
]

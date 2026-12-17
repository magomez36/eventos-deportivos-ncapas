from django.urls import path

from . import api

# Montado en /api/sanciones/ (eventos/api_urls.py).
urlpatterns = [
    path('', api.incidencias, name='api_sanciones'),
    path('opciones/', api.opciones, name='api_sanciones_opciones'),
    path('<int:pk>/', api.incidencia_detalle, name='api_sancion'),
    path('<int:pk>/resolver/', api.resolver, name='api_sancion_resolver'),
    path('<int:pk>/reabrir/', api.reabrir, name='api_sancion_reabrir'),
]

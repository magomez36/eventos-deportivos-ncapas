from django.urls import path

from . import api

# Montado en /api/reportes/ (eventos/api_urls.py).
urlpatterns = [
    path('', api.resumen, name='api_reportes'),
    path('csv/', api.exportar_csv, name='api_reportes_csv'),
]

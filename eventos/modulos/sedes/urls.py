from django.urls import path

from . import api

# Montado en /api/sedes/ por eventos/api_urls.py
urlpatterns = [
    path('', api.sedes, name='api_sedes'),
    path('<int:pk>/', api.sede_detalle, name='api_sede'),
    path('<int:pk>/estado/', api.sede_estado, name='api_sede_estado'),
]

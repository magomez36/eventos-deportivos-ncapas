from django.urls import path

from . import api

# Montado en /api/checkin/.
urlpatterns = [
    path('', api.lista, name='checkin_lista'),
    path('<int:pk>/', api.detalle, name='checkin_detalle'),
    path('<int:pk>/registrar/', api.registrar, name='checkin_registrar'),
]

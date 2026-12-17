from django.urls import path

from . import api

# Montado en /api/calendario/.
urlpatterns = [
    path('', api.lista, name='calendario_lista'),
    path('catalogos/', api.catalogos, name='calendario_catalogos'),
    path('<int:pk>/', api.detalle, name='calendario_detalle'),
]

import json
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.utils import timezone

from eventos.models import Deporte, Encuentro, Equipo, Evento, Sede
from eventos.modulos.sedes.services import SedeService


class SedesApiTests(TestCase):
    def setUp(self):
        self.c = Client(enforce_csrf_checks=True)
        self.h = {'HTTP_X_CSRFTOKEN': self.c.get('/api/csrf/').json()['csrfToken']}

    def send(self, method, url, data=None):
        return getattr(self.c, method)(url, json.dumps(data) if data is not None else '',
                                       content_type='application/json', **self.h)

    def test_alta_y_listado_con_filtros(self):
        r = self.send('post', '/api/sedes/', {'nombre': '  Coliseo Norte ', 'ciudad': 'Quito',
                                              'direccion': 'Av. 1', 'capacidad': 5000})
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()['item']['nombre'], 'Coliseo Norte')
        self.send('post', '/api/sedes/', {'nombre': 'Estadio Sur', 'ciudad': 'Guayaquil', 'direccion': 'X',
                                          'capacidad': 100, 'activa': False})
        self.assertEqual(len(self.c.get('/api/sedes/').json()['items']), 2)
        self.assertEqual([s['nombre'] for s in self.c.get('/api/sedes/?q=guayaq').json()['items']], ['Estadio Sur'])
        self.assertEqual([s['nombre'] for s in self.c.get('/api/sedes/?activa=true').json()['items']], ['Coliseo Norte'])

    def test_duplicado_y_capacidad_invalida(self):
        base = {'nombre': 'Arena', 'ciudad': 'Quito', 'direccion': 'D', 'capacidad': 10}
        self.assertEqual(self.send('post', '/api/sedes/', base).status_code, 201)
        r = self.send('post', '/api/sedes/', {**base, 'nombre': 'arena '})
        self.assertEqual(r.status_code, 409)
        for cap in (-5, 0, 'abc', 2.5):
            r = self.send('post', '/api/sedes/', {**base, 'nombre': f'Otra {cap}', 'capacidad': cap})
            self.assertEqual(r.status_code, 400, cap)
            self.assertIn('capacidad', r.json()['error'])
        self.assertEqual(self.send('post', '/api/sedes/', {'nombre': 'X'}).status_code, 400)

    def test_edicion_y_estado(self):
        sid = self.send('post', '/api/sedes/', {'nombre': 'A', 'ciudad': 'Q', 'direccion': 'D',
                                                'capacidad': 10}).json()['item']['id']
        r = self.send('patch', f'/api/sedes/{sid}/', {'capacidad': 20, 'ciudad': ' Cuenca '})
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()['item']['capacidad'], r.json()['item']['ciudad']), (20, 'Cuenca'))
        r = self.send('post', f'/api/sedes/{sid}/estado/', {'activa': False})
        self.assertFalse(r.json()['item']['activa'])
        self.assertEqual(self.send('patch', '/api/sedes/9999/', {'capacidad': 1}).status_code, 404)

    def test_no_borra_sede_referenciada(self):
        dep = Deporte.objects.create(nombre='Fútbol')
        ev = Evento.objects.create(nombre='Copa', deporte=dep, fecha=timezone.now() + timedelta(days=2), lugar='L')
        sede = Sede.objects.create(nombre='S1', ciudad='Q', direccion='D', capacidad=10)
        a = Equipo.objects.create(nombre='A', deporte=dep, ciudad='Q')
        b = Equipo.objects.create(nombre='B', deporte=dep, ciudad='Q')
        ini = timezone.now() + timedelta(days=2)
        Encuentro.objects.create(evento=ev, sede=sede, equipo_local=a, equipo_visitante=b, inicio=ini,
                                 fin=ini + timedelta(hours=2))
        r = self.send('delete', f'/api/sedes/{sede.id}/')
        self.assertEqual(r.status_code, 409)
        self.assertTrue(Sede.objects.filter(pk=sede.id).exists())
        detalle = self.c.get(f'/api/sedes/{sede.id}/').json()['item']
        self.assertEqual(detalle['total_encuentros'], 1)
        self.assertEqual(len(detalle['proximos_encuentros']), 1)
        libre = Sede.objects.create(nombre='S2', ciudad='Q', direccion='D', capacidad=10)
        self.assertEqual(self.send('delete', f'/api/sedes/{libre.id}/').status_code, 204)

    def test_integridad_db_y_service(self):
        with self.assertRaises(ValidationError):
            SedeService.crear('  ', 'Q', 'D', 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Sede.objects.create(nombre='Cero', ciudad='Q', direccion='D', capacidad=0)

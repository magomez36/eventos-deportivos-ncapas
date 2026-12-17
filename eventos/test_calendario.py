import json
from datetime import timedelta

from django.test import Client, TestCase
from django.utils import timezone

from .models import Deporte, Encuentro, Equipo, Evento, Sede
from .modulos.calendario.services import EncuentroService
from django.core.exceptions import ValidationError


class CalendarioBase(TestCase):
    def setUp(self):
        self.fut = Deporte.objects.create(nombre='Fútbol')
        self.bas = Deporte.objects.create(nombre='Básquet')
        self.ev = Evento.objects.create(nombre='Copa', deporte=self.fut, fecha=timezone.now(), lugar='X')
        self.sede = Sede.objects.create(nombre='Estadio', ciudad='Quito', direccion='d', capacidad=100)
        self.sede2 = Sede.objects.create(nombre='Cancha 2', ciudad='Quito', direccion='d', capacidad=50)
        self.a, self.b, self.c = [Equipo.objects.create(nombre=n, deporte=self.fut, ciudad='Quito')
                                  for n in 'ABC']
        self.ini = timezone.now().replace(microsecond=0) + timedelta(days=1)
        self.fin = self.ini + timedelta(hours=2)
        self.cli = Client(enforce_csrf_checks=True)
        self.h = {'HTTP_X_CSRFTOKEN': self.cli.get('/api/csrf/').json()['csrfToken']}

    def datos(self, **o):
        d = dict(evento_id=self.ev.id, sede_id=self.sede.id, equipo_local_id=self.a.id,
                 equipo_visitante_id=self.b.id, inicio=self.ini, fin=self.fin)
        d.update(o)
        return d

    def post(self, url, data, method='post'):
        return getattr(self.cli, method)(url, json.dumps(data), content_type='application/json', **self.h)


class EncuentroServiceTests(CalendarioBase):
    def test_creacion_valida(self):
        e = EncuentroService.crear(**self.datos())
        self.assertEqual(e.estado, 'programado')

    def test_local_igual_visitante(self):
        with self.assertRaisesMessage(ValidationError, 'distintos'):
            EncuentroService.crear(**self.datos(equipo_visitante_id=self.a.id))

    def test_fechas_invalidas(self):
        with self.assertRaisesMessage(ValidationError, 'posterior'):
            EncuentroService.crear(**self.datos(fin=self.ini))

    def test_sede_ocupada_y_cancelado_libera(self):
        e = EncuentroService.crear(**self.datos())
        otros = self.datos(equipo_local_id=self.c.id, equipo_visitante_id=Equipo.objects.create(
            nombre='D', deporte=self.fut, ciudad='Q').id)
        with self.assertRaisesMessage(ValidationError, 'Ya existe un encuentro en la sede'):
            EncuentroService.crear(**otros)
        EncuentroService.actualizar(e.id, estado='cancelado')
        EncuentroService.crear(**otros)  # el cancelado ya no bloquea

    def test_equipo_ocupado_en_otra_sede(self):
        EncuentroService.crear(**self.datos())
        with self.assertRaisesMessage(ValidationError, 'del equipo A'):
            EncuentroService.crear(**self.datos(sede_id=self.sede2.id, equipo_visitante_id=self.c.id,
                                                inicio=self.ini + timedelta(hours=1),
                                                fin=self.fin + timedelta(hours=1)))

    def test_horarios_contiguos_no_solapan(self):
        EncuentroService.crear(**self.datos())
        EncuentroService.crear(**self.datos(inicio=self.fin, fin=self.fin + timedelta(hours=1)))

    def test_deporte_incompatible(self):
        bq = Equipo.objects.create(nombre='Bq', deporte=self.bas, ciudad='Q')
        with self.assertRaisesMessage(ValidationError, 'deporte del evento'):
            EncuentroService.crear(**self.datos(equipo_visitante_id=bq.id))

    def test_sede_inactiva(self):
        self.sede.activa = False
        self.sede.save()
        with self.assertRaisesMessage(ValidationError, 'inactiva'):
            EncuentroService.crear(**self.datos())

    def test_marcador_y_transiciones(self):
        e = EncuentroService.crear(**self.datos())
        with self.assertRaises(ValidationError):  # marcador en programado
            EncuentroService.actualizar(e.id, marcador_local=1, marcador_visitante=0)
        with self.assertRaises(ValidationError):  # salto programado -> finalizado
            EncuentroService.actualizar(e.id, estado='finalizado')
        EncuentroService.actualizar(e.id, estado='en_curso')
        with self.assertRaisesMessage(ValidationError, 'negativo'):
            EncuentroService.actualizar(e.id, marcador_local=-1, marcador_visitante=0)
        e = EncuentroService.actualizar(e.id, estado='finalizado', marcador_local=2, marcador_visitante=1)
        self.assertEqual((e.marcador_local, e.marcador_visitante), (2, 1))
        with self.assertRaises(ValidationError):  # finalizado no vuelve a programado
            EncuentroService.actualizar(e.id, estado='programado')
        with self.assertRaises(ValidationError):  # ni se reprograma
            EncuentroService.actualizar(e.id, inicio=self.ini + timedelta(days=3), fin=self.fin + timedelta(days=3))
        with self.assertRaises(ValidationError):
            EncuentroService.eliminar(e.id)
        EncuentroService.actualizar(e.id, marcador_local=3, marcador_visitante=1)  # corregir marcador

    def test_reprogramar_cancelado_revalida_solape(self):
        e = EncuentroService.crear(**self.datos())
        EncuentroService.actualizar(e.id, estado='cancelado')
        EncuentroService.crear(**self.datos(equipo_local_id=self.c.id, equipo_visitante_id=Equipo.objects.create(
            nombre='D', deporte=self.fut, ciudad='Q').id))
        with self.assertRaisesMessage(ValidationError, 'Ya existe'):
            EncuentroService.actualizar(e.id, estado='programado')


class CalendarioApiTests(CalendarioBase):
    def body(self, **o):
        d = {'evento_id': self.ev.id, 'sede_id': self.sede.id, 'equipo_local_id': self.a.id,
             'equipo_visitante_id': self.b.id, 'inicio': self.ini.isoformat(), 'fin': self.fin.isoformat()}
        d.update(o)
        return d

    def test_crud_y_filtros(self):
        r = self.post('/api/calendario/', self.body())
        self.assertEqual(r.status_code, 201)
        it = r.json()['item']
        self.assertEqual((it['equipo_local'], it['sede']), ('A', 'Estadio'))
        self.assertEqual(self.cli.get('/api/calendario/?estado=programado').json()['items'][0]['id'], it['id'])
        self.assertEqual(self.cli.get(f'/api/calendario/?evento_id={self.ev.id}').json()['items'][0]['id'], it['id'])
        dia = timezone.localtime(self.ini, __import__('zoneinfo').ZoneInfo('America/Guayaquil')).date().isoformat()
        self.assertEqual(len(self.cli.get(f'/api/calendario/?fecha={dia}').json()['items']), 1)
        self.assertEqual(self.cli.get('/api/calendario/?fecha=2001-01-01').json()['items'], [])
        r = self.post(f"/api/calendario/{it['id']}/", {'estado': 'en_curso'}, 'patch')
        self.assertEqual(r.json()['item']['estado'], 'en_curso')
        self.assertEqual(self.cli.delete(f"/api/calendario/{it['id']}/", **self.h).status_code, 409)

    def test_errores_http(self):
        self.assertEqual(self.post('/api/calendario/', self.body(equipo_visitante_id=self.a.id)).status_code, 400)
        self.assertEqual(self.post('/api/calendario/', {'evento_id': 1}).status_code, 400)
        self.post('/api/calendario/', self.body())
        self.assertEqual(self.post('/api/calendario/', self.body()).status_code, 409)  # solape
        self.assertEqual(self.cli.get('/api/calendario/999/').status_code, 404)
        self.assertEqual(self.cli.post('/api/calendario/', '{}', content_type='application/json').status_code, 403)

    def test_catalogos(self):
        r = self.cli.get('/api/calendario/catalogos/').json()
        self.assertEqual(len(r['equipos']), 3)
        self.assertEqual(len(r['sedes']), 2)

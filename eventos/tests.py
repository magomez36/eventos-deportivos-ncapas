import json
from datetime import timedelta

from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.utils import timezone

from .models import Deporte, Encuentro, Equipo, Evento, Incidencia, Participante, Sede


class ApiBaseTests(TestCase):
    def setUp(self):
        self.c = Client(enforce_csrf_checks=True)
        token = self.c.get('/api/csrf/').json()['csrfToken']
        self.h = {'HTTP_X_CSRFTOKEN': token}

    def post(self, url, data):
        return self.c.post(url, json.dumps(data), content_type='application/json', **self.h)

    def test_health(self):
        self.assertEqual(self.c.get('/api/health/').json()['status'], 'ok')
        self.assertEqual(self.c.get('/api/health/db/').status_code, 200)

    def test_post_sin_csrf_rechazado(self):
        r = Client(enforce_csrf_checks=True).post('/api/deportes/', '{"nombre":"X"}', content_type='application/json')
        self.assertEqual(r.status_code, 403)

    def test_flujo_catalogos(self):
        r = self.post('/api/deportes/', {'nombre': 'Tenis'})
        self.assertEqual(r.status_code, 201)
        dep = r.json()['item']
        self.assertEqual(self.post('/api/deportes/', {'nombre': 'Tenis'}).status_code, 409)
        self.assertEqual(self.post('/api/deportes/', {}).status_code, 400)
        p = self.post('/api/participantes/', {'nombre': 'A', 'apellido': 'B', 'email': 'a@b.com'}).json()['item']
        fecha = (timezone.now() + timedelta(days=3)).isoformat()
        r = self.post('/api/eventos/', {'nombre': 'Open', 'deporte_id': dep['id'], 'fecha': fecha, 'lugar': 'Quito'})
        self.assertEqual(r.status_code, 201, r.content)
        ev = r.json()['item']
        r = self.post('/api/inscripciones/', {'evento_id': ev['id'], 'participante_id': p['id']})
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(self.post('/api/inscripciones/', {'evento_id': ev['id'], 'participante_id': p['id']}).status_code, 409)
        lista = self.c.get(f'/api/inscripciones/?evento_id={ev["id"]}').json()['items']
        self.assertEqual(len(lista), 1)
        self.assertEqual(self.c.get('/api/deportes/999/').status_code, 404)

    def test_evento_pasado_rechazado(self):
        d = Deporte.objects.create(nombre='Golf')
        r = self.post('/api/eventos/', {'nombre': 'X', 'deporte_id': d.id, 'fecha': '2000-01-01T10:00', 'lugar': 'Y'})
        self.assertEqual(r.status_code, 400)

    def test_modulo_no_implementado_404_json(self):
        r = self.c.get('/api/ruta-inexistente/')
        self.assertEqual(r.status_code, 404)
        self.assertIn('error', r.json())

    def test_seed_idempotente(self):
        call_command('seed_demo')
        n = (Deporte.objects.count(), Participante.objects.count(), Evento.objects.count())
        call_command('seed_demo')
        self.assertEqual(n, (Deporte.objects.count(), Participante.objects.count(), Evento.objects.count()))


class ContratoModelosTests(TestCase):
    def setUp(self):
        self.dep = Deporte.objects.create(nombre='Fútbol')
        self.ev = Evento.objects.create(nombre='Copa', deporte=self.dep, fecha=timezone.now() + timedelta(days=1), lugar='X')

    def test_sede_capacidad_positiva(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Sede.objects.create(nombre='S', ciudad='Q', direccion='D', capacidad=0)

    def test_encuentro_equipos_distintos(self):
        sede = Sede.objects.create(nombre='S', ciudad='Q', direccion='D', capacidad=10)
        eq = Equipo.objects.create(nombre='E1', deporte=self.dep, ciudad='Q')
        ini = timezone.now() + timedelta(days=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Encuentro.objects.create(evento=self.ev, sede=sede, equipo_local=eq, equipo_visitante=eq,
                                     inicio=ini, fin=ini + timedelta(hours=2))

    def test_sancion_requiere_destinatario(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Incidencia.objects.create(evento=self.ev, tipo='sancion', descripcion='x')

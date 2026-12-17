import json

from django.test import Client, TestCase

from .models import Acreditacion, Deporte, Evento, EventoParticipante, Participante
from django.utils import timezone


class CheckinTests(TestCase):
    def setUp(self):
        dep = Deporte.objects.create(nombre='Tenis')
        self.ev = Evento.objects.create(nombre='Abierto', deporte=dep, fecha=timezone.now(), lugar='X')
        self.p = Participante.objects.create(nombre='Ana', apellido='Paz', email='ana@x.test', telefono='099')
        self.insc = EventoParticipante.objects.create(evento=self.ev, participante=self.p)
        self.cli = Client(enforce_csrf_checks=True)
        self.h = {'HTTP_X_CSRFTOKEN': self.cli.get('/api/csrf/').json()['csrfToken']}

    def post(self, url, data=None):
        return self.cli.post(url, json.dumps(data or {}), content_type='application/json', **self.h)

    def test_acreditar_y_registrar(self):
        r = self.post('/api/checkin/', {'inscripcion_id': self.insc.id})
        self.assertEqual(r.status_code, 201)
        a = r.json()['item']
        self.assertEqual((a['estado'], a['participante'], a['evento']), ('pendiente', 'Ana Paz', 'Abierto'))
        self.assertTrue(a['codigo'].startswith('ACR-'))
        self.assertNotIn('email', a)
        self.assertNotIn('telefono', a)
        r = self.post(f"/api/checkin/{a['id']}/registrar/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['item']['estado'], 'registrado')
        self.assertIsNotNone(Acreditacion.objects.get(pk=a['id']).fecha_checkin)

    def test_registrar_inexistente(self):
        self.assertEqual(self.post('/api/checkin/9999/registrar/').status_code, 404)
        self.assertEqual(self.post('/api/checkin/', {'inscripcion_id': 9999}).status_code, 404)

    def test_acreditacion_duplicada(self):
        self.post('/api/checkin/', {'inscripcion_id': self.insc.id})
        self.assertEqual(self.post('/api/checkin/', {'inscripcion_id': self.insc.id}).status_code, 409)
        self.assertEqual(Acreditacion.objects.filter(inscripcion=self.insc).count(), 1)

    def test_segundo_checkin_no_altera_timestamp(self):
        a = self.post('/api/checkin/', {'inscripcion_id': self.insc.id}).json()['item']
        self.post(f"/api/checkin/{a['id']}/registrar/")
        primero = Acreditacion.objects.get(pk=a['id']).fecha_checkin
        r = self.post(f"/api/checkin/{a['id']}/registrar/")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(Acreditacion.objects.get(pk=a['id']).fecha_checkin, primero)

    def test_filtros_y_busqueda(self):
        a = self.post('/api/checkin/', {'inscripcion_id': self.insc.id}).json()['item']
        g = lambda q: self.cli.get('/api/checkin/' + q).json()['items']
        self.assertEqual(len(g(f'?evento_id={self.ev.id}&estado=pendiente')), 1)
        self.assertEqual(g('?estado=registrado'), [])
        self.assertEqual(len(g(f"?q={a['codigo'][:8]}")), 1)
        self.assertEqual(len(g('?q=paz')), 1)
        self.assertEqual(g('?q=zzz'), [])
        self.assertEqual(self.cli.get('/api/checkin/?estado=otro').status_code, 400)
        self.assertEqual(self.cli.get(f"/api/checkin/{a['id']}/").json()['item']['codigo'], a['codigo'])

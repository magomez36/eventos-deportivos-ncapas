"""Pruebas del módulo Sanciones (datos sintéticos creados con el ORM)."""
import json
from datetime import timedelta

from django.test import Client, TestCase
from django.utils import timezone

from .models import Deporte, Equipo, Evento, EventoParticipante, Incidencia, Participante
from .modulos.sanciones.services import SancionService

URL = '/api/sanciones/'


class SancionesBase(TestCase):
    def setUp(self):
        self.c = Client(enforce_csrf_checks=True)
        token = self.c.get('/api/csrf/').json()['csrfToken']
        self.h = {'HTTP_X_CSRFTOKEN': token}
        self.futbol = Deporte.objects.create(nombre='Fútbol T')
        self.basket = Deporte.objects.create(nombre='Baloncesto T')
        self.evento = Evento.objects.create(nombre='Copa Test', deporte=self.futbol, lugar='Estadio T',
                                            fecha=timezone.now() + timedelta(days=5))
        self.otro_evento = Evento.objects.create(nombre='Liga Test', deporte=self.basket, lugar='Coliseo T',
                                                 fecha=timezone.now() + timedelta(days=9))
        self.inscrito = Participante.objects.create(nombre='Ana', apellido='Prueba', email='ana@test.arena.local')
        self.no_inscrito = Participante.objects.create(nombre='Leo', apellido='Prueba', email='leo@test.arena.local')
        EventoParticipante.objects.create(evento=self.evento, participante=self.inscrito)
        self.eq_futbol = Equipo.objects.create(nombre='Leones T', deporte=self.futbol, ciudad='Quito')
        self.eq_basket = Equipo.objects.create(nombre='Halcones T', deporte=self.basket, ciudad='Quito')

    def send(self, method, url, data=None):
        body = json.dumps(data or {})
        return getattr(self.c, method)(url, body, content_type='application/json', **self.h)

    def post(self, url, data=None):
        return self.send('post', url, data)

    def alta(self, **extra):
        data = {'evento_id': self.evento.id, 'tipo': 'incidencia', 'gravedad': 'leve',
                'descripcion': 'Retraso en el inicio del encuentro'}
        data.update(extra)
        return self.post(URL, data)


class AltaSancionesTests(SancionesBase):
    def test_alta_incidencia_general_valida(self):
        r = self.alta()
        self.assertEqual(r.status_code, 201, r.content)
        it = r.json()['item']
        self.assertEqual(it['estado'], 'abierta')
        self.assertIsNone(it['destinatario'])
        self.assertEqual(it['evento'], 'Copa Test')

    def test_alta_sancion_a_participante_inscrito(self):
        r = self.alta(tipo='sancion', gravedad='grave', participante_id=self.inscrito.id)
        self.assertEqual(r.status_code, 201, r.content)
        it = r.json()['item']
        self.assertEqual((it['tipo'], it['destinatario_tipo'], it['destinatario']),
                         ('sancion', 'participante', 'Ana Prueba'))

    def test_alta_sancion_a_equipo_del_mismo_deporte(self):
        r = self.alta(tipo='sancion', gravedad='media', equipo_id=self.eq_futbol.id)
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()['item']['destinatario'], 'Leones T')

    def test_sancion_sin_destinatario_rechazada(self):
        r = self.alta(tipo='sancion')
        self.assertEqual(r.status_code, 400)
        self.assertIn('destinatario', r.json()['fields'])
        self.assertEqual(Incidencia.objects.count(), 0)

    def test_dos_destinatarios_rechazados(self):
        r = self.alta(tipo='sancion', participante_id=self.inscrito.id, equipo_id=self.eq_futbol.id)
        self.assertEqual(r.status_code, 400)
        self.assertIn('destinatario', r.json()['fields'])
        self.assertEqual(Incidencia.objects.count(), 0)

    def test_participante_no_inscrito_rechazado(self):
        r = self.alta(tipo='sancion', participante_id=self.no_inscrito.id)
        self.assertEqual(r.status_code, 400)
        self.assertIn('no está inscrito', r.json()['error'])

    def test_equipo_de_otro_deporte_rechazado(self):
        r = self.alta(tipo='sancion', equipo_id=self.eq_basket.id)
        self.assertEqual(r.status_code, 400)
        self.assertIn('Baloncesto T', r.json()['error'])
        self.assertEqual(Incidencia.objects.count(), 0)

    def test_enum_y_descripcion_invalidos(self):
        r = self.alta(gravedad='extrema')
        self.assertEqual(r.status_code, 400)
        self.assertIn('gravedad', r.json()['fields'])
        r = self.alta(tipo='multa')
        self.assertIn('tipo', r.json()['fields'])
        r = self.alta(descripcion='   ok ')
        self.assertEqual(r.status_code, 400)
        self.assertIn('descripcion', r.json()['fields'])
        self.assertEqual(self.post(URL, {'evento_id': self.evento.id}).status_code, 400)

    def test_evento_inexistente_404(self):
        self.assertEqual(self.alta(evento_id=99999).status_code, 404)

    def test_post_sin_csrf_403(self):
        r = Client(enforce_csrf_checks=True).post(URL, '{}', content_type='application/json')
        self.assertEqual(r.status_code, 403)


class FlujoSancionesTests(SancionesBase):
    def test_lista_filtrable_y_detalle(self):
        self.alta(gravedad='leve')
        s = self.alta(tipo='sancion', gravedad='grave', participante_id=self.inscrito.id).json()['item']
        Incidencia.objects.create(evento=self.otro_evento, tipo='incidencia', gravedad='media', descripcion='Otra')
        self.assertEqual(len(self.c.get(URL).json()['items']), 3)
        self.assertEqual(len(self.c.get(f'{URL}?evento_id={self.evento.id}').json()['items']), 2)
        grave = self.c.get(f'{URL}?evento_id={self.evento.id}&tipo=sancion&gravedad=grave&estado=abierta').json()
        self.assertEqual([i['id'] for i in grave['items']], [s['id']])
        self.assertEqual(self.c.get(f'{URL}?gravedad=extrema').status_code, 400)
        self.assertEqual(self.c.get(f'{URL}?evento_id=abc').status_code, 400)
        self.assertEqual(self.c.get(f'{URL}{s["id"]}/').json()['item']['participante_id'], self.inscrito.id)
        self.assertEqual(self.c.get(f'{URL}99999/').status_code, 404)

    def test_resolver_reabrir_y_edicion_bloqueada(self):
        it = self.alta(tipo='sancion', participante_id=self.inscrito.id).json()['item']
        r = self.post(f'{URL}{it["id"]}/resolver/')
        self.assertEqual((r.status_code, r.json()['item']['estado']), (200, 'resuelta'))
        self.assertEqual(self.post(f'{URL}{it["id"]}/resolver/').status_code, 409)
        self.assertEqual(self.send('patch', f'{URL}{it["id"]}/', {'gravedad': 'grave'}).status_code, 409)
        r = self.post(f'{URL}{it["id"]}/reabrir/')
        self.assertEqual((r.status_code, r.json()['item']['estado']), (200, 'abierta'))
        self.assertEqual(self.post(f'{URL}{it["id"]}/reabrir/').status_code, 409)
        self.assertEqual(self.post(f'{URL}99999/resolver/').status_code, 404)

    def test_edicion_revalida_reglas(self):
        it = self.alta().json()['item']
        r = self.send('patch', f'{URL}{it["id"]}/', {'tipo': 'sancion'})
        self.assertEqual(r.status_code, 400)
        cambios = {'tipo': 'sancion', 'equipo_id': self.eq_futbol.id, 'gravedad': 'media',
                   'descripcion': 'Conducta antideportiva'}
        r = self.send('patch', f'{URL}{it["id"]}/', cambios)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['item']['destinatario'], 'Leones T')
        r = self.send('patch', f'{URL}{it["id"]}/', {'participante_id': self.inscrito.id})
        self.assertEqual(r.status_code, 400)  # ambos destinatarios
        r = self.send('patch', f'{URL}{it["id"]}/', {'estado': 'resuelta'})
        self.assertEqual(r.status_code, 400)

    def test_sin_delete_conserva_historial(self):
        it = self.alta().json()['item']
        r = self.c.delete(f'{URL}{it["id"]}/', **self.h)
        self.assertEqual(r.status_code, 405)
        self.assertTrue(Incidencia.objects.filter(pk=it['id']).exists())

    def test_opciones_destinatarios_compatibles(self):
        r = self.c.get(f'{URL}opciones/?evento_id={self.evento.id}').json()['item']
        self.assertEqual([p['id'] for p in r['participantes']], [self.inscrito.id])
        self.assertEqual([e['id'] for e in r['equipos']], [self.eq_futbol.id])
        self.assertEqual({t['value'] for t in r['gravedades']}, {'leve', 'media', 'grave'})
        self.assertEqual(self.c.get(f'{URL}opciones/?evento_id=99999').status_code, 404)


class SancionServiceTests(SancionesBase):
    def test_service_integridad_sin_api(self):
        i = SancionService.registrar(self.evento.id, 'sancion', 'grave', 'Agresión a un rival',
                                     participante_id=self.inscrito.id)
        self.assertEqual(i.participante, self.inscrito)
        self.assertEqual(SancionService.resolver(i.id).estado, 'resuelta')
        self.assertEqual(Incidencia.objects.get(pk=i.id).estado, 'resuelta')

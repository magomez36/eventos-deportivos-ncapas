"""Pruebas del módulo Reportes con fixtures ORM de todos los modelos (datos sintéticos)."""
import csv
import io
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from .models import (
    Acreditacion, Deporte, Encuentro, Equipo, Evento, EventoParticipante, Incidencia, Participante, Sede,
)
from .modulos.reportes.services import tasa

URL = '/api/reportes/'


def por_clave(lista, clave):
    return {x[clave]: x['total'] for x in lista}


class ReportesConDatosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ahora = timezone.now()
        futbol = Deporte.objects.create(nombre='Fútbol R')
        basket = Deporte.objects.create(nombre='Baloncesto R')
        cls.ev1 = Evento.objects.create(nombre='Copa R', deporte=futbol, lugar='X', fecha=ahora + timedelta(days=1))
        cls.ev2 = Evento.objects.create(nombre='Liga R', deporte=basket, lugar='Y', fecha=ahora + timedelta(days=2))
        cls.ev3 = Evento.objects.create(nombre='Vacío R', deporte=futbol, lugar='Z', fecha=ahora + timedelta(days=3))
        p = [Participante.objects.create(nombre=f'P{i}', apellido='R', email=f'p{i}@test.arena.local') for i in range(4)]
        i1 = [EventoParticipante.objects.create(evento=cls.ev1, participante=x) for x in p[:3]]
        i2 = [EventoParticipante.objects.create(evento=cls.ev2, participante=x) for x in (p[0], p[3])]
        Acreditacion.objects.create(inscripcion=i1[0], codigo='R-1', fecha_checkin=ahora)
        Acreditacion.objects.create(inscripcion=i1[1], codigo='R-2')
        Acreditacion.objects.create(inscripcion=i2[0], codigo='R-3', fecha_checkin=ahora)
        sede = Sede.objects.create(nombre='Sede R', ciudad='Quito', direccion='D', capacidad=100)
        fa, fb = (Equipo.objects.create(nombre=n, deporte=futbol, ciudad='Q') for n in ('FA', 'FB'))
        bc, bd = (Equipo.objects.create(nombre=n, deporte=basket, ciudad='Q') for n in ('BC', 'BD'))

        def enc(ev, loc, vis, estado, h):
            ini = ahora + timedelta(hours=h)
            Encuentro.objects.create(evento=ev, sede=sede, equipo_local=loc, equipo_visitante=vis,
                                     inicio=ini, fin=ini + timedelta(hours=1), estado=estado)
        enc(cls.ev1, fa, fb, 'programado', 1)
        enc(cls.ev1, fb, fa, 'finalizado', 3)
        enc(cls.ev1, fa, fb, 'finalizado', 5)
        enc(cls.ev2, bc, bd, 'en_curso', 1)
        Incidencia.objects.create(evento=cls.ev1, tipo='incidencia', gravedad='leve', descripcion='a')
        Incidencia.objects.create(evento=cls.ev1, tipo='sancion', gravedad='grave', descripcion='b', participante=p[0])
        Incidencia.objects.create(evento=cls.ev1, tipo='incidencia', gravedad='media', descripcion='c', estado='resuelta')
        Incidencia.objects.create(evento=cls.ev2, tipo='sancion', gravedad='media', descripcion='d', equipo=bc)

    def test_totales_globales(self):
        r = self.client.get(URL)
        self.assertEqual(r.status_code, 200)
        d = r.json()['item']
        self.assertIsNone(d['filtro']['evento_id'])
        self.assertEqual(d['totales'], {
            'eventos': 3, 'inscripciones': 5, 'participantes': 4, 'acreditaciones': 3, 'checkins': 2,
            'tasa_checkin': 40.0, 'encuentros': 4, 'incidencias_abiertas': 3, 'incidencias_resueltas': 1,
            'sanciones_abiertas': 2})
        self.assertEqual(por_clave(d['encuentros_por_estado'], 'estado'),
                         {'programado': 1, 'en_curso': 1, 'finalizado': 2, 'cancelado': 0})
        self.assertEqual(por_clave(d['incidencias_abiertas_por_gravedad'], 'gravedad'),
                         {'leve': 1, 'media': 1, 'grave': 1})

    def test_tabla_por_evento_sin_doble_conteo(self):
        filas = {f['evento']: f for f in self.client.get(URL).json()['item']['por_evento']}
        self.assertEqual(len(filas), 3)
        c = filas['Copa R']  # 3 inscritos × 3 encuentros × 3 incidencias: un JOIN ingenuo daría 27
        self.assertEqual((c['inscritos'], c['acreditaciones'], c['checkins'], c['tasa_checkin']), (3, 2, 1, 33.3))
        self.assertEqual((c['encuentros'], c['encuentros_finalizados']), (3, 2))
        self.assertEqual((c['incidencias_abiertas'], c['sanciones']), (2, 1))
        self.assertEqual(filas['Liga R']['tasa_checkin'], 50.0)

    def test_filtro_por_evento(self):
        d = self.client.get(f'{URL}?evento_id={self.ev1.id}').json()['item']
        self.assertEqual(d['filtro'], {'evento_id': self.ev1.id, 'evento': 'Copa R'})
        t = d['totales']
        self.assertEqual((t['eventos'], t['inscripciones'], t['participantes'], t['checkins'], t['tasa_checkin']),
                         (1, 3, 3, 1, 33.3))
        self.assertEqual(por_clave(d['incidencias_abiertas_por_gravedad'], 'gravedad'),
                         {'leve': 1, 'media': 0, 'grave': 1})
        self.assertEqual([f['evento_id'] for f in d['por_evento']], [self.ev1.id])

    def test_evento_sin_inscritos_tasa_cero(self):
        d = self.client.get(f'{URL}?evento_id={self.ev3.id}').json()['item']
        self.assertEqual((d['totales']['inscripciones'], d['totales']['tasa_checkin']), (0, 0.0))
        self.assertEqual(d['por_evento'][0]['tasa_checkin'], 0.0)

    def test_filtro_invalido_y_metodo(self):
        self.assertEqual(self.client.get(f'{URL}?evento_id=99999').status_code, 404)
        self.assertEqual(self.client.get(f'{URL}?evento_id=abc').status_code, 400)
        self.assertEqual(self.client.post(URL).status_code, 405)

    def test_csv(self):
        r = self.client.get(f'{URL}csv/')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r['Content-Type'].startswith('text/csv'))
        self.assertIn('attachment', r['Content-Disposition'])
        filas = list(csv.reader(io.StringIO(r.content.decode('utf-8-sig'))))
        self.assertEqual(filas[0][0], 'Evento')
        self.assertEqual(len(filas), 4)
        copa = next(f for f in filas if f[0] == 'Copa R')
        self.assertEqual(copa[3], '3')


class ReportesSinDatosTests(TestCase):
    def test_sin_registros_devuelve_ceros(self):
        d = self.client.get(URL).json()['item']
        self.assertTrue(all(v == 0 for v in d['totales'].values()), d['totales'])
        self.assertEqual(d['por_evento'], [])
        self.assertEqual(len(d['encuentros_por_estado']), 4)
        self.assertTrue(all(x['total'] == 0 for x in d['encuentros_por_estado']))
        self.assertEqual(len(self.client.get(f'{URL}csv/').content.decode('utf-8-sig').strip().splitlines()), 1)

    def test_tasa_maneja_cero(self):
        self.assertEqual(tasa(0, 0), 0.0)
        self.assertEqual(tasa(1, 3), 33.3)

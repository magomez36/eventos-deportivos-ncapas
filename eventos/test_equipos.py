import json
from datetime import timedelta

from django.test import Client, TestCase
from django.utils import timezone

from eventos.models import Deporte, Encuentro, Equipo, Evento, Incidencia, Sede


class EquiposApiTests(TestCase):
    def setUp(self):
        self.c = Client(enforce_csrf_checks=True)
        self.h = {'HTTP_X_CSRFTOKEN': self.c.get('/api/csrf/').json()['csrfToken']}
        self.futbol = Deporte.objects.create(nombre='Fútbol')
        self.basquet = Deporte.objects.create(nombre='Baloncesto')

    def send(self, method, url, data=None):
        return getattr(self.c, method)(url, json.dumps(data) if data is not None else '',
                                       content_type='application/json', **self.h)

    def crear(self, **kw):
        data = {'nombre': 'Club Uno', 'deporte_id': self.futbol.id, 'ciudad': 'Quito', **kw}
        return self.send('post', '/api/equipos/', data)

    def test_creacion_valida_y_catalogo_para_calendario(self):
        r = self.crear(nombre=' Club Uno ', fecha_fundacion='1990-05-01')
        self.assertEqual(r.status_code, 201, r.content)
        it = r.json()['item']
        self.assertEqual((it['nombre'], it['deporte'], it['fecha_fundacion']), ('Club Uno', 'Fútbol', '1990-05-01'))
        self.crear(nombre='Tigres', deporte_id=self.basquet.id, ciudad='Guayaquil')
        # Selección desde catálogo filtrando por deporte (uso de calendario)
        lista = self.c.get(f'/api/equipos/?deporte_id={self.futbol.id}').json()['items']
        self.assertEqual([(e['id'], e['etiqueta']) for e in lista], [(it['id'], 'Club Uno (Fútbol)')])
        self.assertEqual(len(self.c.get('/api/equipos/?q=guaya').json()['items']), 1)

    def test_nombre_repetido_deporte_invalido_y_fecha_futura(self):
        self.crear()
        self.assertEqual(self.crear(nombre='club uno').status_code, 409)
        r = self.crear(nombre='Otro', deporte_id=9999)
        self.assertEqual(r.status_code, 400)
        self.assertIn('deporte', r.json()['error'])
        futura = (timezone.localdate() + timedelta(days=3)).isoformat()
        self.assertEqual(self.crear(nombre='Futuro', fecha_fundacion=futura).status_code, 400)
        self.assertEqual(self.crear(nombre='Sin ciudad', ciudad='  ').status_code, 400)
        self.assertEqual(self.crear(nombre='Mala fecha', fecha_fundacion='01/01/2000').status_code, 400)

    def test_actualizacion(self):
        eid = self.crear(fecha_fundacion='2000-01-01').json()['item']['id']
        r = self.send('patch', f'/api/equipos/{eid}/', {'ciudad': 'Cuenca', 'fecha_fundacion': None,
                                                        'deporte_id': self.basquet.id})
        self.assertEqual(r.status_code, 200, r.content)
        it = r.json()['item']
        self.assertEqual((it['ciudad'], it['fecha_fundacion'], it['deporte']), ('Cuenca', None, 'Baloncesto'))
        self.crear(nombre='Rival')
        self.assertEqual(self.send('patch', f'/api/equipos/{eid}/', {'nombre': 'Rival'}).status_code, 409)
        self.assertEqual(self.send('get', '/api/equipos/9999/').status_code, 404)

    def test_borrado_protegido_con_historial(self):
        ev = Evento.objects.create(nombre='Copa', deporte=self.futbol, fecha=timezone.now() + timedelta(days=1), lugar='L')
        sede = Sede.objects.create(nombre='S', ciudad='Q', direccion='D', capacidad=10)
        a = Equipo.objects.create(nombre='A', deporte=self.futbol, ciudad='Q')
        b = Equipo.objects.create(nombre='B', deporte=self.futbol, ciudad='Q')
        c = Equipo.objects.create(nombre='C', deporte=self.futbol, ciudad='Q')
        libre = Equipo.objects.create(nombre='Libre', deporte=self.futbol, ciudad='Q')
        ini = timezone.now() + timedelta(days=1)
        Encuentro.objects.create(evento=ev, sede=sede, equipo_local=a, equipo_visitante=b, inicio=ini,
                                 fin=ini + timedelta(hours=2))
        Incidencia.objects.create(evento=ev, equipo=c, tipo='sancion', gravedad='media', descripcion='x')
        for eq in (a, b, c):
            r = self.send('delete', f'/api/equipos/{eq.id}/')
            self.assertEqual(r.status_code, 409, eq.nombre)
            self.assertIn('historial', r.json()['error'])
        self.assertEqual(Equipo.objects.filter(pk__in=[a.id, b.id, c.id]).count(), 3)
        # No se permite cambiar de deporte a un equipo con encuentros
        self.assertEqual(self.send('patch', f'/api/equipos/{a.id}/', {'deporte_id': self.basquet.id}).status_code, 400)
        self.assertEqual(self.send('delete', f'/api/equipos/{libre.id}/').status_code, 204)
        self.assertEqual(self.c.get(f'/api/equipos/{a.id}/').json()['item']['ultimos_encuentros'][0]['rival'], 'B')

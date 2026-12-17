# ARENA: contrato del equipo (fuente de verdad)

Versión del contrato: **v1 (base/contratos-docker)**. Las firmas, el esquema y las rutas de este documento están **congeladas**.
Si un módulo necesita un cambio de esquema, avisa al líder (Manuel / magomez36), que lo centraliza en una nueva migración base.
Mientras tanto, sigue avanzando sin bloquearte.

Proyecto derivado de *NCapas* (ArquitecturaSoftwareXavicrip). Se conserva la atribución al profesor y el historial original.

## 1. Arquitectura física (tres niveles, un contenedor por máquina)

| Nivel | Responsable | Contenedor | Puerto host | Acepta tráfico de |
|---|---|---|---|---|
| PRESENTACIÓN | Manuel / magomez36 | Nginx 1.27: sirve `frontend/` y hace proxy de `/api/` | `PRESENTACION_PORT` (8080) | navegadores de la LAN |
| NEGOCIO | Valentina / valsam2023 | Django 4.2 + **Gunicorn** (WSGI), API JSON | `NEGOCIO_PORT` (8000) | solo la IP de presentación |
| DATOS | Davide / davidethc | PostgreSQL 16 con volumen `arena_pgdata` | `DB_PORT` (5432) | solo la IP de negocio |

El flujo real es: navegador → Nginx (`/api/...`) → vista JSON (`eventos/api.py`, `eventos/modulos/*/api.py`) → Service → Repository (ORM de Django) → PostgreSQL remoto.

- Los Repositories y Models son adaptadores lógicos de acceso a datos. Se ejecutan dentro del proceso Django (nodo NEGOCIO); la persistencia física ocurre en el nodo DATOS.
- El navegador nunca habla con Django ni con PostgreSQL directamente: siempre pasa por rutas relativas `/api/` en el host de presentación.
- **Modo legado:** las vistas HTML originales (`/`, `/deportes/`, `/eventos/`, `/participantes/` renderizadas por Django) siguen funcionando en el puerto de negocio, pero no forman parte de la separación de niveles. La interfaz ARENA es `frontend/`.
- Sin TLS en el laboratorio LAN aislado (decisión por tiempo). `DEBUG` siempre está desactivado en los contenedores.

## 2. Arranque

### Demo local (las tres capas en una máquina)
```powershell
copy .env.example .env          # opcional; sin .env se usan valores de desarrollo
docker compose up -d --build    # datos -> migraciones (one-shot + seed) -> negocio -> presentacion
# http://localhost:8080   (si 8080 está ocupado: $env:PRESENTACION_PORT=8090; docker compose up -d)
docker compose ps
docker compose down             # NO usar -v salvo que se quiera borrar la BD local
```
La base de datos **no** se publica al host. Las redes son `front` (presentación–negocio) y `back` (negocio–datos).

### Despliegue LAN (cada uno en su máquina, desde la raíz del repo)
```powershell
# DATOS (Davide)
copy nodos\datos\.env.example nodos\datos\.env        # definir clave
docker compose -f nodos/datos/compose.yml up -d
# NEGOCIO (Valentina): DB_HOST = IP real del nodo datos
copy nodos\negocio\.env.example nodos\negocio\.env
docker compose -f nodos/negocio/compose.yml --profile migrar run --rm migraciones   # migrate + seed_demo, controlado
docker compose -f nodos/negocio/compose.yml up -d --build negocio
# PRESENTACIÓN (Manuel): BUSINESS_URL = http://IP_NEGOCIO:8000
copy nodos\presentacion\.env.example nodos\presentacion\.env
docker compose -f nodos/presentacion/compose.yml up -d --build
```
Firewall (solo en la fase LAN): en DATOS se permite 5432 únicamente desde la IP de NEGOCIO; en NEGOCIO se permite 8000 únicamente desde la IP de PRESENTACIÓN. No se abre a toda la Wi-Fi ni se desactiva el firewall. Ninguna IP ni credencial real va en Git.

### Variables definitivas
| Variable | Nodo | Uso |
|---|---|---|
| `PRESENTACION_PORT` | presentación / local | puerto host de Nginx (8080) |
| `BUSINESS_URL` | presentación | `http://negocio:8000` local; `http://<IP_NEGOCIO>:8000` en LAN |
| `NEGOCIO_PORT`, `NEGOCIO_BIND_IP` | negocio | puerto e interfaz publicados |
| `DB_ENGINE` | negocio | `postgres` en Docker (fijado por la imagen); `sqlite` solo para desarrollo sin Docker |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | negocio / datos | conexión PostgreSQL (`datos` local; IP en LAN) |
| `DB_BIND_IP` | datos | interfaz donde se publica 5432 |
| `DJANGO_SECRET_KEY` | negocio | obligatoria en los nodos |
| `DJANGO_DEBUG` | negocio | `0` siempre en Docker |
| `ALLOWED_HOSTS` | negocio | incluye el **host:IP de presentación** (Nginx reenvía ese Host) |
| `CSRF_TRUSTED_ORIGINS` | negocio | `http://<IP_PRESENTACION>:<PRESENTACION_PORT>` |
| `GUNICORN_WORKERS` | negocio | por defecto 3 |

### Desarrollo sin Docker (cada desarrollador con su propia BD; no se comparten archivos SQLite)
```powershell
py -3.12 -m venv .venv; .venv\Scripts\pip install -r requirements.txt
$env:DJANGO_DEBUG="1"; .venv\Scripts\python manage.py migrate; .venv\Scripts\python manage.py seed_demo
.venv\Scripts\python manage.py test
```

## 3. Esquema compartido (`eventos/models.py`, migración `0002_contrato_arena`)
Los modelos originales **Deporte, Participante, Evento y EventoParticipante** (inscripción) no cambian.

- **Sede**: `nombre` (único), `ciudad`, `direccion`, `capacidad` (PositiveInteger, CHECK > 0), `activa` (bool, default True).
- **Equipo**: `nombre` (único), `deporte` → Deporte (PROTECT, `related_name='equipos'`), `ciudad`, `fecha_fundacion` (Date, null), `fecha_creacion` (auto).
- **Encuentro**: `evento` → Evento (PROTECT, `encuentros`), `sede` → Sede (PROTECT, `encuentros`), `equipo_local` → Equipo (PROTECT, `encuentros_local`), `equipo_visitante` → Equipo (PROTECT, `encuentros_visitante`), `inicio`, `fin` (DateTime), `estado` ∈ `programado|en_curso|finalizado|cancelado` (default `programado`), `marcador_local` y `marcador_visitante` (PositiveInteger, null). CHECKs: `fin > inicio`, local ≠ visitante, estado válido.
- **Acreditacion**: `inscripcion` → EventoParticipante (OneToOne, PROTECT, `related_name='acreditacion'`), `codigo` (único, máx. 40), `fecha_checkin` (DateTime, null), `fecha_creacion`. La propiedad `estado` vale `pendiente` o `registrado` y se deriva de `fecha_checkin`.
- **Incidencia**: `evento` → Evento (PROTECT, `incidencias`), `participante` → Participante (PROTECT, null), `equipo` → Equipo (PROTECT, null), `tipo` ∈ `incidencia|sancion`, `gravedad` ∈ `leve|media|grave`, `descripcion`, `estado` ∈ `abierta|resuelta`, `fecha_creacion`. CHECKs: como máximo un destinatario, y una sanción exige destinatario.
- **Reportes**: no tienen modelo; se calculan con agregaciones de los modelos existentes.
- Las reglas complejas (solapes de sede o equipo, aforo, check-in de evento pasado, etc.) van en el **Service** del módulo.

## 4. API (servida en `/api/`, rutas centrales en `eventos/api_urls.py`)
Convención: `GET` de lista → 200 `{"items":[...]}`; `POST` → 201 `{"item":{...}}`; `GET <id>/` → `{"item":{...}}`; `PUT`/`PATCH` → 200 `{"item":...}`; `DELETE` → 204.
Los errores devuelven `{"error":"mensaje","fields":{campo: msg}}` con 400 (validación), 403 (CSRF), 404 (no encontrado), 405, 409 (duplicado, en uso o datos dependientes) y 503 (BD caída).
Las fechas se envían en ISO 8601 con zona; si llegan sin zona se interpretan como `America/Guayaquil` (`api_utils.parse_datetime_iso`).

| Ruta | Métodos | Notas |
|---|---|---|
| `/api/health/` | GET | proceso de negocio vivo |
| `/api/health/db/` | GET | ejecuta `SELECT 1` en la BD real; 503 si falla (sin credenciales) |
| `/api/csrf/` | GET | fija la cookie `csrftoken` y devuelve `{"csrfToken"}` |
| `/api/deportes/`, `/api/deportes/<id>/` | GET POST / GET PUT PATCH DELETE | `{id,nombre,descripcion,fecha_creacion}` |
| `/api/participantes/`, `/<id>/` | ídem | `{id,nombre,apellido,nombre_completo,email,telefono,fecha_creacion}` |
| `/api/eventos/`, `/<id>/` | ídem | filtros `?deporte_id=` y `?cuando=futuros|pasados`; `{id,nombre,deporte_id,deporte,fecha,lugar,descripcion,total_participantes}` |
| `/api/inscripciones/`, `/<id>/` | GET POST / GET DELETE | filtro `?evento_id=`; POST `{evento_id,participante_id,numero_inscripcion?}`; `{id,evento_id,evento,participante_id,participante,numero_inscripcion,fecha_inscripcion,etiqueta}` |
| `/api/sedes/` `/api/equipos/` `/api/calendario/` `/api/checkin/` `/api/sanciones/` `/api/reportes/` | (módulo) | montadas como `include('eventos.modulos.<m>.urls')`. Mientras estén vacías responden **404 JSON**, nunca datos falsos |

**CSRF:** no se usa `csrf_exempt`. El frontend obtiene el token con `/api/csrf/` (o desde la cookie) y lo envía en `X-CSRFToken`; `Arena.api()` ya lo hace.
Helpers del backend: `from eventos.api_utils import api_view, json_body, require_fields, as_int, items, item, created, no_content, not_found, error, parse_datetime_iso, parse_date_iso, iso, ApiError, method_not_allowed`. Un Service lanza `django.core.exceptions.ValidationError`, y `api_view` la traduce: un mensaje que empieza por «No se encontró» da 404; «Ya existe…» o «No se puede eliminar…» dan 409; el resto da 400. `ProtectedError` e `IntegrityError` dan 409.

## 5. Dónde trabaja cada agente de módulo
Archivos que crea o edita **solo** el agente dueño del módulo `<m>` ∈ {sedes, equipos, calendario, checkin, sanciones, reportes}:
```
eventos/modulos/<m>/repositories.py   # ORM
eventos/modulos/<m>/services.py       # reglas de negocio
eventos/modulos/<m>/api.py            # vistas JSON con @api_view, sin ORM directo
eventos/modulos/<m>/urls.py           # urlpatterns del módulo (ya montado en /api/<m>/)
eventos/test_<m>.py                   # tests propios; crean sus datos con el ORM
frontend/modules/<m>/index.html       # ya existe (carga arena.css, arena.js y module.js)
frontend/modules/<m>/module.js        # reemplaza la plantilla pendiente
```
Archivos que **no se tocan** en ramas de módulo: `eventos_deportivos/settings.py`, `eventos_deportivos/urls.py`, `eventos/api_urls.py`, `eventos/models.py`, `eventos/migrations/`, `requirements.txt`, Dockerfiles, compose, `nodos/`, `frontend/assets/` (CSS, nav y helpers compartidos), `.github/` y los módulos de otros.

Frontend de un módulo: `Arena.shell({active:'<m>', title, crumb:'Módulos'})`, `Arena.api(path,{method,body})`, `Arena.formModal({title,fields,onSubmit,initial})`, `Arena.toast(msg,'err'?)`, `Arena.estado.{cargando,vacio,error}`, `Arena.fmt.{fecha,dia,num}`, `Arena.esc`. Usa los componentes CSS existentes (`card`, `table`, `badge-ok|warn|err|info|neutral`, `btn-primary|ghost|danger`, `toolbar`, `alert-*`). Los badges solo muestran estados reales.

## 6. Datos de demo
`python manage.py seed_demo` es idempotente: crea 3 deportes, 4 participantes (`*@demo.arena.local`), 2 eventos futuros y 6 inscripciones (`DEMO-<evento>-NNN`), y no borra nada. Se ejecuta en el servicio `migraciones`.
Para probar un módulo sin depender de otro PR, crea Sede, Equipo, Encuentro, etc. con el ORM dentro de tu propio test o fixture.

## 7. Git
- Ramas de módulo desde **`main`** una vez fusionada la base (o desde el SHA publicado de `base/contratos-docker` si aún no lo está). La rama base no se reescribe.
- PR hacia `main`; CI bloqueante: `manage.py check`, `makemigrations --check`, `migrate` y `test` sobre PostgreSQL, flake8 (errores), docker build. `pip-audit` es informativo.

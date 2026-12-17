# Nodo NEGOCIO: Django + Gunicorn (API JSON, Services, Repositories/ORM).
# La persistencia física ocurre en el nodo DATOS (PostgreSQL remoto).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DB_ENGINE=postgres

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY manage.py ./
COPY eventos_deportivos ./eventos_deportivos
COPY eventos ./eventos
COPY static ./static

RUN useradd --create-home arena && chown -R arena /app
USER arena

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --retries=6 --start-period=15s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health/db/', timeout=4).status==200 else 1)"

# Servidor de aplicación: Gunicorn (WSGI). No se usa runserver en los contenedores.
CMD ["sh", "-c", "gunicorn eventos_deportivos.wsgi:application --bind 0.0.0.0:8000 --workers ${GUNICORN_WORKERS:-3} --access-logfile - --forwarded-allow-ips='*'"]

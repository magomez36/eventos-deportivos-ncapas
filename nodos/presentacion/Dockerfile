# Nodo PRESENTACIÓN: Nginx sirve la interfaz ARENA (frontend/) y hace proxy de /api/.
FROM nginx:1.27-alpine
COPY nodos/presentacion/default.conf.template /etc/nginx/templates/default.conf.template
COPY frontend /usr/share/nginx/html
ENV BUSINESS_URL=http://negocio:8000
HEALTHCHECK --interval=10s --timeout=3s --retries=5 CMD wget -qO- http://127.0.0.1/healthz >/dev/null || exit 1

# ---------------------------------------------------------------------------
#  Dockerfile — Sistema de gestión de alquiler de vehículos (Equipo 07)
#
#  Una sola imagen sirve para todos los microservicios. Cuál se ejecuta lo
#  decide la variable SERVICIO:
#
#   * Modo todo-en-uno (por defecto):
#       docker build -t alquiler-vehiculos .
#       docker run -p 8000:8000 -p 8080:8080 alquiler-vehiculos
#
#   * Modo microservicios (un contenedor por servicio):
#       docker compose up --build
# ---------------------------------------------------------------------------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app/src

WORKDIR /app

# 1) Dependencias primero: Docker cachea esta capa mientras requirements.txt no cambie
COPY requirements.txt .
RUN pip install -r requirements.txt

# 2) Seguridad: usuario sin privilegios para no ejecutar la app como root
RUN useradd --create-home --uid 1000 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /data

# 3) Código de la aplicación, con permisos para appuser
COPY --chown=appuser:appuser src ./src
COPY --chown=appuser:appuser frontend ./frontend
COPY entrypoint.sh .
# (quita posibles finales de línea de Windows \r para que el script funcione)
RUN sed -i 's/\r$//' entrypoint.sh && chmod 755 entrypoint.sh
USER appuser

# Servicio a ejecutar: todos | gateway | web | auth | clientes | flota | alquileres | pasarela_pago
ARG SERVICIO=todos
ENV SERVICIO=${SERVICIO} \
    PORT=8000 \
    DATA_DIR=/data

WORKDIR /app/src
# 8000 = API (gateway) · 8080 = página web (en modo «todos»)
EXPOSE 8000 8080
VOLUME ["/data"]

HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','8000'), timeout=2)"

ENTRYPOINT ["/app/entrypoint.sh"]

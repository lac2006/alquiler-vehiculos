#!/bin/sh
# Punto de entrada del contenedor.
#   SERVICIO=todos     -> arranca los 6 microservicios en un solo contenedor
#   SERVICIO=<nombre>  -> arranca solo ese microservicio con uvicorn
set -e

if [ "$SERVICIO" = "todos" ]; then
    export GATEWAY_HOST=0.0.0.0
    exec python lanzador.py
fi

# 0.0.0.0 para aceptar conexiones desde fuera del contenedor (como en la práctica 3)
exec uvicorn "servicios.${SERVICIO}.main:crear_app" --factory --host 0.0.0.0 --port "${PORT}"

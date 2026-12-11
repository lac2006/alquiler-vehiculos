"""
MICROSERVICIOS. Cada subpaquete es un servicio independiente con su
propia API REST con FastAPI (main.py), sus esquemas Pydantic (schemas.py),
su lógica de negocio (service.py) y sus propios datos:

    auth          -> autenticación y empleados        (8001)
    clientes      -> clientes                         (8002)
    flota         -> vehículos y sucursales           (8003)
    alquileres    -> alquileres y pagos               (8004)
    pasarela_pago -> simulación de la pasarela externa (8005)
    gateway       -> punto de entrada único a la API  (8000)
    web           -> página web (frontend/)           (8080)
"""

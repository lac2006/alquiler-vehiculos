# Sistema de gestión de alquiler de vehículos de empresa

**Arquitectura del Software · Proyecto final · Equipo 07**
Laura Alonso · Jacobo Durán · Hugo Hernández · Teo Losada · Gabriel Gascón

Aplicación en **Python (POO)** con una **página web** y una **API REST con FastAPI**, **arquitectura de microservicios**, autenticación **JWT** y empaquetado con **Docker**. Permite registrar clientes, gestionar la flota y sus sucursales, alquilar y devolver vehículos y registrar los pagos, impidiendo que un vehículo se alquile dos veces a la vez.

---

## Índice

1. [Cómo cumple el enunciado](#1-cómo-cumple-el-enunciado)
2. [Relación con las prácticas](#2-relación-con-las-prácticas)
3. [Puesta en marcha](#3-puesta-en-marcha)
4. [Arquitectura](#4-arquitectura)
5. [Estructura del proyecto](#5-estructura-del-proyecto)
6. [Del diagrama de clases al código](#6-del-diagrama-de-clases-al-código)
7. [Seguridad](#7-seguridad)
8. [Referencia de la API](#8-referencia-de-la-api)
9. [Tests](#9-tests)
10. [Decisiones de diseño](#10-decisiones-de-diseño)

---

## 1. Cómo cumple el enunciado

| Punto del enunciado | Dónde está |
|---|---|
| **1. Implementación básica de las clases (práctica 1)** | `src/models/`: las 9 clases y las 3 enumeraciones del diagrama de clases. Demo por consola: `python main.py` |
| **2. API REST con microservicios (práctica 2)** | `src/servicios/`: 5 microservicios + API Gateway con FastAPI, cada uno con `main.py`, `schemas.py` y `service.py` |
| **3. Ciberseguridad con JWT (práctica 4)** | `src/comun/seguridad.py` + control de roles en cada endpoint. Ver [Seguridad](#7-seguridad) |
| **4. Contenerización con Docker (práctica 3)** | `Dockerfile` + `docker-compose.yml` (obligatorio, confirmado por el profesor) |
| **Página web aparte de la API** (pedida por el profesor) | `frontend/` (HTML + CSS + JavaScript) servida por el microservicio `web` en el puerto 8080 |
| Entregable: `requirements.txt` | `requirements.txt` (versiones fijadas) |
| Entregable: `Dockerfile` | `Dockerfile` |

Requisitos de la Entrega 1 y dónde se cumplen:

| Id | Requisito | Implementación |
|---|---|---|
| RF01 | Login con email y contraseña → token JWT | `POST /auth/login` |
| RF02 | Restricción por rol | dependencias `SoloAdmin`, `SoloPersonal`, `Autenticado` en cada endpoint |
| RF03 | Registrar cliente, DNI único | `POST /clientes` → 409 si el DNI existe |
| RF04 | Consultar y modificar cliente | `GET` / `PUT /clientes/{id}` |
| RF05 | Alta, modificación y baja de vehículos | `POST` / `PUT` / `DELETE /vehiculos` (solo admin) |
| RF06 | Vehículos por sucursal y sus disponibles | `/sucursales`, `GET /sucursales/{id}/disponibles` |
| RF07 | Consultar vehículos disponibles | `GET /vehiculos?disponibles=true` |
| RF08 | Alquilar solo si está disponible + coste | `POST /alquileres` → 409 si no está disponible |
| RF09 | Cada alquiler tiene al menos un pago | `Alquiler.anadir_pago()` vía pasarela; si se rechaza → 402 |
| RF10 | Devolución: cierra alquiler y libera vehículo | `PUT /alquileres/{id}/devolver` |
| RF11 | Recargo por retraso | `Alquiler.calcular_recargo()` = días de retraso × precio/día × 1,5 (más combustible y daños, si los hay) |
| RF12 | Historial (el cliente solo ve el suyo) | `GET /alquileres?clienteId=` → 403 si un cliente pide otro |
| RNF01 | JWT con caducidad, contraseñas con hash | `exp` en el token; hash *scrypt* con sal (`models/contrasena.py`) |
| RNF02 | Microservicios + REST + JSON | 6 servicios FastAPI que se comunican por HTTP/JSON |
| RNF03 | Docker | `Dockerfile`, `docker-compose.yml` |
| RNF04 | POO y capas (modelos, servicio, API) | `models/` → `service.py` → `main.py` |
| RNF05 | Un vehículo nunca en dos alquileres activos | máquina de estados + reserva atómica + test de concurrencia |
| RNF06 | Códigos HTTP estándar y mensajes claros | `comun/errores.py`: `{"detail": "...", "codigo": "..."}` |
| RNF07 | Respuesta < 1 s | operaciones en memoria; la suite completa de tests tarda unos segundos |

---

## 2. Relación con las prácticas

El proyecto reutiliza la tecnología y la organización de las prácticas de la asignatura:

| Práctica | Qué se hizo allí | Cómo se aplica aquí |
|---|---|---|
| **1 · POO** | Clases con herencia (`Usuario` → `Cliente`, `Administrador`), `models/` + `services/` + `main.py` de consola | `src/models/` con la jerarquía `Usuario` → `Cliente`, `Empleado` → `Administrador`; `main.py` de consola en la raíz. Además, clase abstracta, encapsulación y composición, como pide el diagrama |
| **2 · API REST** | FastAPI + uvicorn, `schemas.py` con Pydantic, `TiendaService`, `@app.exception_handler` (400/404/409), 422 en validación, `/docs`, CORS, cliente con `requests` y **frontend web con `fetch()`** | Mismo patrón **en cada microservicio**: `main.py` (endpoints), `schemas.py` (Pydantic), `service.py` (lógica). Mismos códigos de error, CORS en el gateway, `cliente_python/cliente.py` y una **página web** (`frontend/`) que usa la misma estructura `apiFetch` + objeto `api` |
| **3 · Docker** | `python:3.12-slim`, usuario `appuser` sin privilegios, `requirements.txt` con versiones fijadas, `uvicorn --host 0.0.0.0`, `.dockerignore`, variables de entorno | El `Dockerfile` sigue la misma estructura. Se añade `docker-compose.yml` para levantar un contenedor por microservicio |
| **4 · Seguridad** | Autenticación con JWT | Login → token JWT con rol y caducidad; cada servicio lo verifica y aplica permisos por rol |

---

## 3. Puesta en marcha

| Qué | Dirección |
|---|---|
| **Página web** | **http://localhost:8080** |
| API (gateway) | http://localhost:8000 |
| Documentación de la API (Swagger) | http://localhost:8000/docs |

### Opción A: Docker, un contenedor por microservicio (recomendada)
Requisito: Docker Desktop instalado **y abierto**.
```bash
docker compose up --build
```
Para pararlo: `Ctrl + C` y después `docker compose down` (con `-v` se borran también los datos).

### Opción B: Docker, todo en un contenedor
```bash
docker build -t alquiler-vehiculos:1.0.0 .
docker run --rm -p 8000:8000 -p 8080:8080 alquiler-vehiculos:1.0.0
```

### Opción C: Sin Docker (desarrollo)
Requisito: Python 3.10 o superior.
```bash
python -m venv .venv
.venv\Scripts\activate            # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements-dev.txt
python src/lanzador.py
```

### Probarlo

**Con la página web**: abre **http://localhost:8080**. Primero aparece la **pantalla de inicio** (el logo de RODA, la frase «Cada kilómetro, bajo control.» y el botón **Empezar**); al pulsarlo se pasa al inicio de sesión. Entra con una de las cuentas de prueba (los botones «Administrador» y «Empleado» rellenan el formulario). Lo que ves depende del rol:

| Rol | Pestañas |
|---|---|
| Empleado | Vehículos (con botón «Alquilar»), Alquileres (nuevo alquiler con el importe calculado al momento, devoluciones con aviso de recargo, cancelaciones y pagos), Clientes, Sucursales, Estado del sistema |
| Administrador | Lo mismo + gestionar cada vehículo (taller, baja, precio), añadir vehículos y sucursales, y Empleados |
| Cliente | Vehículos, Mis alquileres, Sucursales, Estado del sistema |

Todos los roles tienen además la pestaña **Ayuda**: quién puede hacer qué, qué significa cada estado de un vehículo, cómo se calcula el precio y el recargo, y preguntas frecuentes. Cada pantalla empieza con una explicación corta de para qué sirve.

**Lo típico de una empresa de alquiler** (lo calcula y lo cobra el servidor, en la clase `Alquiler`):
- **Extras y seguros** al alquilar, que se cobran por día: seguro a todo riesgo (12 €), conductor adicional (6 €), GPS (5 €) y silla infantil (4 €).
- **Descuento por alquiler largo**: 10 % a partir de 7 días.
- **Devolver en otra sucursal**: el coche se queda en la sucursal donde se devuelve.
- **Combustible y daños** al devolver: 40 € si el depósito no vuelve lleno, y el importe de los daños (con su descripción). Se cobran junto con el recargo por retraso, en un solo pago.
- Todo aparece desglosado en el **resguardo**. Los alquileres guardados con versiones anteriores se siguen leyendo (sin extras ni cargos).

**Extras de la web**:
- **Buscador de coches**: en la pestaña Vehículos se busca por matrícula, marca o modelo (sin importar mayúsculas ni tildes) y se combina con los filtros de estado y sucursal.
- **Resguardo (ticket)**: al crear un alquiler o registrar una devolución aparece un resguardo con el cliente, el coche, las fechas, el importe y la referencia del pago. Se puede imprimir.
- **Avisos de retraso**: los alquileres que ya debían haberse devuelto salen en rojo y los primeros de la tabla, con los días de retraso y el recargo que se cobraría si se devolvieran hoy; arriba aparece un aviso con el total y el filtro «Con retraso». La tarjeta del coche también lo indica.
- **Animaciones de confirmación**: los avisos entran deslizándose con un icono que se dibuja solo, la fila del alquiler recién creado o devuelto se ilumina y el resguardo aparece con una marca ✓ animada.

**Diseño de la web**: la empresa se llama **RODA** (el nombre aparece en una matrícula española que hace de logo; se cambia en una sola línea, `EMPRESA` al principio de `frontend/js/app.js`). Cada pantalla ocupa toda la ventana. De fondo hay una foto de una carretera de montaña en otoño, con un muro de piedra y un coche con los faros encendidos (la misma en la pantalla de inicio y en toda la web). Encima van paneles de cristal translúcido, colores de otoño sacados de la foto (arena, ámbar, naranja tostado, piedra y salvia) y titulares en serif. Los avisos flotan arriba de la pantalla, así se ven aunque estés al final de la página. En la pantalla de acceso, los botones «Probar como empleado / administrador» están debajo del formulario. Los coches se ven en un **carrusel 3D**: la tarjeta del centro de frente y las demás giradas; se pasa con las flechas, el teclado, arrastrando con el ratón o deslizando con el dedo, o pulsando una tarjeta lateral. Cada coche sale con **su foto** (`frontend/img/coches`; se elige por matrícula o por marca y modelo, así que un coche nuevo de un modelo conocido también tiene foto). Si un coche no tiene foto, se dibuja de perfil con su color. Si está alquilado solo se ve su «fantasma» y la fecha en que vuelve, y si está en el taller aparece apagado. Cada tarjeta tiene un fondo «de estudio» con el nombre RODA, como en un concesionario. Al añadir un vehículo, la matrícula se comprueba antes de enviarla y, si hay un error, se explica justo debajo del formulario. La foto de fondo y las de los coches (`frontend/img`) solo se usan como ejemplo en este proyecto académico; las tipografías (DM Sans y Lora) son libres (licencia OFL) y van incluidas en `frontend/fuentes`, así que la web funciona sin internet.

**Desde Swagger** (la API directamente): abre http://localhost:8000/docs.
1. Despliega **1. Autenticación → POST /auth/login**, pulsa **Try it out** y luego **Execute**. Viene rellenado con el usuario empleado.
2. Copia el `accessToken` de la respuesta.
3. Pulsa **Authorize** 🔒 (arriba a la derecha), pega el token y acepta.
4. Ya puedes probar cualquier operación con **Try it out**.

**Desde la terminal**, con el sistema en marcha:
```bash
python cliente_python/cliente.py   # demo guiada de los 3 casos de uso (ideal para la presentación)
python main.py                     # demo de las clases por consola (no necesita el servidor)
pytest                             # tests unitarios + integración (no necesita el servidor)
```

### Usuarios de prueba (se crean al arrancar)

| Rol | Email | Contraseña |
|---|---|---|
| Administrador | `admin@empresa.com` | `Admin1234` |
| Empleado | `empleado@empresa.com` | `Empleado123` |
| Cliente | se crea con `POST /clientes` | la que se indique |

También se crean 5 sucursales (Madrid, Barcelona, Valencia, Sevilla y Bilbao) y 14 vehículos, entre turismos y furgonetas, cada uno con su foto. Solo se crean si no hay datos guardados: para volver a tenerlos desde cero, `docker compose down -v`. Todo se configura con variables de entorno (ver `.env.example`).

### Problemas típicos

| Problema | Solución |
|---|---|
| `Cannot connect to the Docker daemon` | Docker Desktop no está abierto. |
| `port is already allocated` / `Address already in use` | El puerto 8000 está ocupado (¿lo tienes arrancado en otra terminal?). |
| La web dice «No se puede conectar con la API» | La API no está arrancada, o está en otra dirección: cámbiala en «Conexión con la API» en la pantalla de acceso. |
| 401 en Swagger | No has pulsado **Authorize** o el token ha caducado (60 min). |
| 403 | Tu rol no puede hacer esa operación (p. ej. dar de alta vehículos es solo de admin). |
| 429 al hacer login | 5 intentos fallidos: espera 60 s. |
| 400 «fecha de inicio anterior a hoy» | `fechaInicio` debe ser hoy o una fecha futura. |

---

## 4. Arquitectura

```mermaid
flowchart LR
    N[Navegador] -->|:8080| WEB[web<br/>página HTML/JS]
    N -->|fetch :8000| GW[API Gateway]
    U[Swagger /docs · Postman<br/>cliente_python] -->|:8000| GW
    subgraph Red interna Docker
        GW --> AUTH[auth<br/>login + empleados]
        GW --> CLI[clientes]
        GW --> FLO[flota<br/>vehículos + sucursales]
        GW --> ALQ[alquileres<br/>alquileres + pagos]
        AUTH -. X-Internal-Key .-> CLI
        ALQ -->|JWT del empleado| CLI
        ALQ -->|JWT del empleado| FLO
        ALQ -->|X-Api-Key| PAS[pasarela_pago<br/>sistema externo simulado]
        AUTH --- D1[(datos auth)]
        CLI --- D2[(datos clientes)]
        FLO --- D3[(datos flota)]
        ALQ --- D4[(datos alquileres)]
    end
```

| Microservicio | Responsabilidad | Recursos | Datos propios |
|---|---|---|---|
| **web** | Sirve la página web (HTML, CSS y JavaScript) en el puerto 8080 | `/` | — |
| **gateway** | Punto de entrada único a la API; enruta por prefijo; CORS; Swagger de toda la API | todas | — |
| **auth** | Login y emisión de JWT; alta de empleados | `/auth` | empleados |
| **clientes** | Registro y consulta de clientes | `/clientes` | clientes |
| **flota** | Vehículos, sucursales y estado de cada vehículo | `/vehiculos`, `/sucursales` | vehículos, sucursales |
| **alquileres** | Alquileres, devoluciones, recargos y pagos | `/alquileres` | alquileres (+ pagos) |
| **pasarela_pago** | Simula la pasarela externa (actor secundario) | `/cobros` (interno) | — |

**Principios de microservicios aplicados**

- **Responsabilidad única**: cada servicio gestiona un conjunto de recursos (la propuesta de la Entrega 1, apartado 4).
- **Base de datos por servicio**: cada uno guarda sus propios datos (en Docker, un volumen propio) y solo accede a los de otro a través de su API.
- **Comunicación REST/JSON** con *timeout*: si un servicio cae, el resto responde `503` en lugar de bloquearse.
- **Web separada de la API**: la página es un servicio más (8080). El navegador descarga la web y luego llama a la API (8000) con `fetch()`, como en la práctica 2.
- **API Gateway**: solo la web (8080) y el gateway (8000) publican puertos; el resto no. El gateway junta la documentación OpenAPI de todos los servicios en un único `/docs`.
- **Sin estado (stateless)**: el JWT lleva el rol, así que cada servicio valida el token sin preguntar a `auth`.
- **Despliegue independiente**: la misma imagen ejecuta cualquier servicio según la variable `SERVICIO`.

**Capas dentro de cada microservicio** (RNF04), igual que en la práctica 2:
```
main.py     → endpoints FastAPI: rutas, roles, códigos HTTP
schemas.py  → esquemas Pydantic de entrada y salida
service.py  → lógica del caso de uso (los diagramas de secuencia)
models/     → clases del diagrama de clases con sus reglas de negocio
```

---

## 5. Estructura del proyecto

```
alquiler-vehiculos/
├── Dockerfile               ← imagen única para todos los servicios
├── docker-compose.yml       ← un contenedor por microservicio
├── entrypoint.sh            ← arranca "todos" o un servicio concreto con uvicorn
├── requirements.txt         ← dependencias (versiones fijadas)
├── requirements-dev.txt     ← + pytest
├── .env.example             ← configuración y secretos (copiar a .env)
├── main.py                  ← demo de las clases por consola (práctica 1)
├── frontend/                ← PÁGINA WEB
│   ├── index.html           ← estructura: pantalla de inicio, acceso y pestañas por rol
│   ├── css/estilos.css      ← diseño (paneles de cristal, carrusel 3D de coches)
│   ├── js/api.js            ← apiFetch + objeto api (una función por endpoint)
│   ├── js/app.js            ← lógica de cada pestaña y del carrusel (nombre de la empresa: EMPRESA)
│   ├── img/                 ← fondo-roda.jpg (foto de fondo) y coches/ (una foto por modelo)
│   ├── fuentes/             ← tipografías DM Sans y Lora (licencia OFL)
│   └── favicon.svg          ← icono de la pestaña del navegador
├── cliente_python/
│   └── cliente.py           ← cliente con requests + demo para la presentación
├── src/
│   ├── models/              ← CLASES DEL DIAGRAMA (no dependen de FastAPI)
│   │   ├── usuario.py       ← Usuario (abstracta), Cliente, Empleado, Administrador
│   │   ├── vehiculo.py      ← Vehiculo, Sucursal
│   │   ├── alquiler.py      ← Alquiler, Pago
│   │   ├── enums.py         ← EstadoVehiculo, EstadoAlquiler, MetodoPago, Rol
│   │   ├── pasarela.py      ← interfaz PasarelaPago + PasarelaSimulada
│   │   ├── contrasena.py    ← hash de contraseñas (scrypt)
│   │   ├── excepciones.py   ← errores de negocio
│   │   └── validaciones.py  ← DNI/NIE, email, matrícula, contraseña...
│   ├── comun/               ← infraestructura compartida
│   │   ├── seguridad.py     ← GestorJWT y dependencias de roles
│   │   ├── errores.py       ← excepción → código HTTP
│   │   ├── repositorio.py   ← Repositorio genérico (memoria + JSON, thread-safe)
│   │   ├── cliente_http.py  ← llamadas entre servicios con timeout
│   │   ├── app_base.py      ← fábrica FastAPI común + bases de esquemas
│   │   └── config.py        ← configuración por variables de entorno
│   ├── servicios/           ← MICROSERVICIOS
│   │   ├── auth/            ← main.py + schemas.py + service.py
│   │   ├── clientes/        ← main.py + schemas.py + service.py
│   │   ├── flota/           ← main.py + schemas.py + service.py
│   │   ├── alquileres/      ← main.py + schemas.py + service.py + pasarela_http.py
│   │   ├── pasarela_pago/   ← main.py
│   │   ├── gateway/         ← main.py (proxy + Swagger combinado + CORS)
│   │   └── web/             ← main.py (sirve frontend/ + config.js + CSP)
│   └── lanzador.py          ← arranca los 7 servicios en un proceso
└── tests/
    ├── test_dominio.py      ← tests unitarios de las clases
    └── test_api.py          ← tests de integración (sistema completo)
```

---

## 6. Del diagrama de clases al código

### Clases

| Clase (UML) | Fichero | Métodos del diagrama → Python |
|---|---|---|
| `Usuario` *(abstracta)* | `models/usuario.py` | `autenticar(password)` → `autenticar()` |
| `Cliente` | `models/usuario.py` | `consultarHistorial()` → `consultar_historial()` |
| `Empleado` | `models/usuario.py` | `registrarAlquiler()` → `registrar_alquiler()`, `registrarDevolucion()` → `registrar_devolucion()` |
| `Administrador` | `models/usuario.py` | `gestionarFlota()` → `gestionar_flota()` |
| `Vehiculo` | `models/vehiculo.py` | `estaDisponible()` → `esta_disponible()`, `cambiarEstado()` → `cambiar_estado()` |
| `Sucursal` | `models/vehiculo.py` | `añadirVehiculo()` → `anadir_vehiculo()`, `listarDisponibles()` → `listar_disponibles()` |
| `Alquiler` | `models/alquiler.py` | `calcularCoste()`, `calcularRecargo()`, `añadirPago()`, `finalizar()` → `calcular_coste()`, `calcular_recargo()`, `anadir_pago()`, `finalizar()` |
| `Pago` | `models/alquiler.py` | `procesar()` → `procesar()` |
| enumeraciones | `models/enums.py` | `EstadoVehiculo`, `EstadoAlquiler`, `MetodoPago` (+ `Rol`) |

Los nombres pasan de *camelCase* (UML) a *snake_case* (estilo Python, como en las prácticas). En el JSON de la API se mantiene camelCase (`carnetConducir`, `precioDia`...), igual que en la Entrega 1.

### Conceptos UML → Python

| Concepto | Cómo se implementa |
|---|---|
| **Clase abstracta** | `Usuario(ABC)` con la propiedad abstracta `rol`: no se puede instanciar |
| **Generalización** | `Cliente(Usuario)`, `Empleado(Usuario)`, `Administrador(Empleado)` |
| **Polimorfismo** | cada subclase devuelve su `rol`; `Empleado.from_dict` crea Empleado o Administrador |
| **Visibilidad `#` protegida** | un guion bajo: `self._nombre` |
| **Visibilidad `-` privada** | dos guiones bajos: `self.__dni` (*name mangling*) |
| **Visibilidad `+` pública** | métodos y `@property` de solo lectura |
| **Composición** Alquiler ◆ Pago | el `Pago` solo lo crea `Alquiler.anadir_pago()` y vive dentro del alquiler |
| **Agregación** Sucursal ◇ Vehiculo | la sucursal agrupa vehículos, que existen aunque cambien de sucursal |
| **Asociación** Cliente/Empleado — Alquiler | el alquiler guarda `cliente_id` y `empleado_id` |
| **Interfaz** (extra) | `PasarelaPago(ABC)` con dos implementaciones: `PasarelaSimulada` y `PasarelaHTTP` |

### Diagramas de secuencia → código

| Diagrama | Método que lo implementa |
|---|---|
| 5.3 Registrar cliente | `ServicioClientes.registrar_cliente()` → `validar_datos()` → `existe_dni()` → crear `Cliente` |
| 5.4 Alquilar vehículo | `ServicioAlquileres.crear_alquiler()` |
| 5.5 Devolver vehículo | `ServicioAlquileres.finalizar_alquiler()` → `Alquiler.finalizar()` |

---

## 7. Seguridad

| Medida | Detalle |
|---|---|
| **JWT firmado (HS256)** | Incluye `sub` (id), `rol`, `iat`, `exp` (60 min) e `iss`. Se rechazan tokens caducados, manipulados o de otro emisor (401). |
| **Control de acceso por roles** | Dependencias de FastAPI `SoloAdmin` / `SoloPersonal` / `Autenticado`. Rol sin permiso → 403. |
| **Autorización por objeto** | Un cliente solo puede ver *sus* datos y *su* historial, aunque cambie el id en la URL. |
| **Contraseñas con hash** | *scrypt* con sal aleatoria (librería estándar `hashlib`). Nunca se guardan ni se devuelven en claro: los esquemas de salida filtran la respuesta. |
| **Política de contraseñas** | Mínimo 8 caracteres, con letras y números. |
| **Protección frente a fuerza bruta** | 5 intentos fallidos → bloqueo de 60 s (429). Mismo tiempo de respuesta exista o no el email (evita enumerar usuarios). |
| **Validación estricta de entrada** | Pydantic con `extra="forbid"`: se rechazan campos no previstos, como colar `"rol":"ADMINISTRADOR"` (422). DNI con letra de control, email, matrícula... |
| **Rutas internas protegidas** | `/internal/...` exige `X-Internal-Key`, no sale en `/docs` y el gateway nunca la expone. |
| **Secretos fuera del código** | Por variables de entorno (`.env`); el servicio no arranca si `JWT_SECRET` tiene menos de 32 caracteres. |
| **Superficie mínima** | Solo el gateway publica puerto; el resto vive en una red interna de Docker. |
| **Contenedor sin root** | Usuario `appuser`, como en la práctica 3. |
| **Errores sin filtrar información** | Nunca se devuelve la traza de Python; solo un mensaje claro. |
| **Cabeceras de seguridad** | `X-Content-Type-Options`, `X-Frame-Options`, `Cache-Control: no-store`, `Referrer-Policy`. La web añade una **Content-Security-Policy** estricta (solo ejecuta su propio código). |
| **Web sin XSS** | La página inserta los datos con `textContent`, nunca con `innerHTML`. El token se guarda en `sessionStorage` (se borra al cerrar la pestaña) y la web oculta lo que tu rol no puede hacer, aunque quien decide de verdad es la API. |
| **Defensa en profundidad** | El gateway no valida el JWT: lo valida cada servicio, así que saltarse el gateway no sirve de nada. |

---

## 8. Referencia de la API

La forma más cómoda de verla es **http://localhost:8000/docs**. Todas las rutas, salvo el login, requieren `Authorization: Bearer <token>`.

| Método y ruta | Qué hace | Quién |
|---|---|---|
| `POST /auth/login` | Inicia sesión y devuelve el JWT | Público |
| `GET /auth/me` | Datos del usuario del token | Autenticado |
| `POST /auth/empleados` | Alta de empleado o administrador | Admin |
| `GET /auth/empleados[/{id}]` | Listar / consultar empleados | Admin |
| `POST /clientes` | Registrar cliente | Empleado, Admin |
| `GET /clientes[?dni=]` | Listar / buscar por DNI | Empleado, Admin |
| `GET /clientes/{id}` | Consultar cliente | Empleado, Admin, el propio cliente |
| `PUT /clientes/{id}` | Modificar cliente | Empleado, Admin |
| `GET /vehiculos[?disponibles=true&sucursalId=&estado=]` | Listar vehículos | Autenticado |
| `GET /vehiculos/{id}` | Consultar vehículo | Autenticado |
| `POST /vehiculos` | Alta de vehículo | Admin |
| `PUT /vehiculos/{id}` | Modificar (marca, modelo, precio, sucursal, mantenimiento) | Admin |
| `DELETE /vehiculos/{id}` | Baja (no si está alquilado) | Admin |
| `PUT /vehiculos/{id}/estado` | Cambio de estado (lo usa el servicio de alquileres) | Empleado, Admin |
| `GET /sucursales[/{id}]` | Listar / consultar sucursales | Autenticado |
| `GET /sucursales/{id}/disponibles` | Vehículos disponibles de la sucursal | Autenticado |
| `POST` / `PUT` / `DELETE /sucursales[/{id}]` | Gestionar sucursales | Admin |
| `POST /alquileres` | Crear alquiler y cobrarlo | Empleado, Admin |
| `PUT /alquileres/{id}/devolver` | Devolución (+ recargo si hay retraso, combustible, daños y sucursal de devolución) | Empleado, Admin |
| `PUT /alquileres/{id}/cancelar` | Cancelar alquiler activo | Empleado, Admin |
| `GET /alquileres[?clienteId=&estado=]` | Historial | Cliente (solo el suyo), Empleado, Admin |
| `GET /alquileres/{id}` | Consultar alquiler | Cliente (solo el suyo), Empleado, Admin |
| `GET /alquileres/{id}/pagos` | Pagos del alquiler | Empleado, Admin |
| `GET /health/servicios` | Estado de todos los microservicios | Público |

**Códigos de respuesta**

| Código | Cuándo |
|---|---|
| 200 / 201 / 204 | Consulta correcta / recurso creado / recurso eliminado |
| 400 | Regla de negocio incumplida (DNI con letra incorrecta, fecha pasada...) |
| 401 | Sin token, token inválido o caducado, credenciales incorrectas |
| 402 | La pasarela ha rechazado el pago |
| 403 | Tu rol no tiene permiso |
| 404 | El recurso no existe |
| 409 | Conflicto: DNI repetido, vehículo no disponible, alquiler ya finalizado... |
| 422 | Datos con formato inválido (validación de Pydantic) |
| 429 | Demasiados intentos de login |
| 503 | Un microservicio no responde |

Formato de error (como en la práctica 2, con un campo `codigo` adicional):
```json
{"detail": "El vehículo 1234BCD no está disponible (estado: ALQUILADO).", "codigo": "VehiculoNoDisponible"}
```

---

## 9. Tests

```bash
pip install -r requirements-dev.txt
pytest -v
```

- **`test_dominio.py`**: clases sin servidor. Clase abstracta, herencia, hash de contraseñas, DNI/NIE, matrícula, transiciones de estado, coste, extras y descuento, recargo, combustible y daños, pago rechazado y serialización (también de datos guardados por versiones anteriores).
- **`test_api.py`**: arranca los 7 servicios con uvicorn y prueba a través del gateway y la web. Cubre login, token caducado o manipulado, fuerza bruta, roles, DNI duplicado, doble reserva, extras, recargo, devolución en otra sucursal con combustible y daños, pago rechazado con compensación, historial privado, Swagger, CORS, **5 alquileres simultáneos del mismo coche (solo uno gana)** y persistencia en disco.

---

## 10. Decisiones de diseño

1. **Asociaciones entre servicios por id.** En el diagrama, `Alquiler` se asocia a `Cliente` y `Empleado`. Como cada uno vive en un microservicio distinto, el alquiler guarda su `cliente_id` y `empleado_id`, no el objeto: así ningún servicio comparte datos con otro. Del vehículo guarda una "foto" (matrícula, modelo, precio) para que un cambio de precio posterior no altere alquileres ya cobrados.

2. **Orden del alquiler (patrón SAGA).** El diagrama 5.4 cobra y después marca el vehículo como ALQUILADO. Con peticiones simultáneas, dos empleados podrían cobrar el mismo coche. Por eso el vehículo se **reserva primero de forma atómica** en el servicio de flota y luego se cobra. Si el pago se rechaza, se **compensa** volviendo a dejarlo DISPONIBLE (402). Hay un test que lanza 5 alquileres simultáneos para comprobarlo.

3. **Recargo**: días de retraso × precio por día × **1,5**. La Entrega 1 no fijaba fórmula; el factor está en `Alquiler.FACTOR_RECARGO`. Si el recargo se rechaza, el alquiler sigue ACTIVO para reintentarlo con otro método de pago.

4. **Días facturables**: `fechaFin − fechaInicio`, mínimo 1 (devolver el mismo día se cobra como 1 día).

5. **`Rol` como enumeración extra**: viaja en el JWT y se usa para el control de acceso (RF02).

6. **Pasarela de pago como interfaz** (`PasarelaPago`): el dominio no sabe si cobra en memoria (tests, `main.py`) o por HTTP (microservicio). La pasarela simulada aprueba hasta `PAYMENT_LIMIT` (5000 €) para poder demostrar el caso «pago rechazado».

7. **Persistencia en ficheros JSON** (uno por servicio, en un volumen de Docker) en lugar de una base de datos. Es suficiente para el volumen del proyecto (RNF07) y, a diferencia de las prácticas, los datos no se pierden al reiniciar. Cambiar a PostgreSQL solo afectaría a `comun/repositorio.py`.

8. **Un proceso uvicorn por servicio**: los cerrojos que garantizan RNF05 son de proceso. Para escalar a varias réplicas, la reserva atómica pasaría a la base de datos (p. ej. `UPDATE ... WHERE estado='DISPONIBLE'`).

**Posibles mejoras**: firma RS256 (solo `auth` tendría la clave privada), HTTPS en el gateway y refresh tokens.

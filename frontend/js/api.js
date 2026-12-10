/* =========================================================================
 * CAPA DE ACCESO A LA API  (igual que en la práctica 2: apiFetch + objeto api)
 *
 * Todas las peticiones a la API pasan por apiFetch(), que:
 *   - añade la cabecera Content-Type: application/json,
 *   - añade el token JWT (Authorization: Bearer <token>) si hay sesión,
 *   - comprueba el código de estado y convierte la respuesta con .json(),
 *   - si la API responde con error, lanza un Error con su mensaje ("detail").
 * ========================================================================= */

/* Dirección de la API:
 *   1) la que el usuario haya guardado en "Conexión con la API",
 *   2) la que indique el servicio web en config.js (window.API_URL),
 *   3) por defecto, el mismo ordenador en el puerto 8000.            */
function direccionPorDefecto() {
  if (window.API_URL) return window.API_URL;
  if (location.protocol.startsWith("http")) return `${location.protocol}//${location.hostname}:8000`;
  return "http://localhost:8000";   // index.html abierto con doble clic
}

function leer(clave) {
  try { return sessionStorage.getItem(clave) || localStorage.getItem(clave); } catch (e) { return null; }
}

let BASE_URL = (leer("baseUrl") || direccionPorDefecto()).replace(/\/+$/, "");
let TOKEN = null;
try { TOKEN = sessionStorage.getItem("token"); } catch (e) { /* almacenamiento no disponible */ }

/* Error de la API con su código HTTP (para distinguir 401, 403, 409...) */
class ErrorApi extends Error {
  constructor(mensaje, estado) {
    super(mensaje);
    this.estado = estado;
  }
}

async function apiFetch(ruta, opciones = {}) {
  const cabeceras = { "Content-Type": "application/json" };
  if (TOKEN) cabeceras.Authorization = "Bearer " + TOKEN;

  let respuesta;
  try {
    respuesta = await fetch(BASE_URL + ruta, { ...opciones, headers: cabeceras });
  } catch (e) {
    throw new ErrorApi(`No se puede conectar con la API en ${BASE_URL}. Comprueba que el sistema está arrancado.`, 0);
  }
  if (respuesta.status === 204) return null;              // borrado correcto, sin contenido
  const datos = await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    let detalle = datos && datos.detail;
    if (Array.isArray(detalle)) {                          // 422: errores de validación de Pydantic
      detalle = detalle.map(d => `${(d.loc || []).slice(-1)[0] || "dato"}: ${d.msg}`).join("; ");
    }
    throw new ErrorApi(detalle || `Error ${respuesta.status} en la petición.`, respuesta.status);
  }
  return datos;
}

const enviar = (metodo, datos) => ({ method: metodo, body: datos === undefined ? undefined : JSON.stringify(datos) });
const consulta = filtros => {
  const p = new URLSearchParams();
  Object.entries(filtros || {}).forEach(([k, v]) => { if (v !== "" && v !== null && v !== undefined) p.append(k, v); });
  const texto = p.toString();
  return texto ? "?" + texto : "";
};

/* Una función por endpoint de la API */
const api = {
  // Autenticación
  login:            (email, password) => apiFetch("/auth/login", enviar("POST", { email, password })),   // POST /auth/login
  yo:               ()       => apiFetch("/auth/me"),                                                    // GET  /auth/me
  listarEmpleados:  ()       => apiFetch("/auth/empleados"),                                             // GET  /auth/empleados
  crearEmpleado:    (datos)  => apiFetch("/auth/empleados", enviar("POST", datos)),                      // POST /auth/empleados

  // Clientes
  listarClientes:   (dni)    => apiFetch("/clientes" + consulta({ dni })),                               // GET  /clientes?dni=
  crearCliente:     (datos)  => apiFetch("/clientes", enviar("POST", datos)),                            // POST /clientes
  modificarCliente: (id, d)  => apiFetch("/clientes/" + id, enviar("PUT", d)),                           // PUT  /clientes/{id}

  // Flota
  listarVehiculos:  (filtros) => apiFetch("/vehiculos" + consulta(filtros)),                             // GET  /vehiculos
  crearVehiculo:    (datos)  => apiFetch("/vehiculos", enviar("POST", datos)),                           // POST /vehiculos
  modificarVehiculo:(id, d)  => apiFetch("/vehiculos/" + id, enviar("PUT", d)),                          // PUT  /vehiculos/{id}
  bajaVehiculo:     (id)     => apiFetch("/vehiculos/" + id, { method: "DELETE" }),                      // DELETE /vehiculos/{id}
  listarSucursales: ()       => apiFetch("/sucursales"),                                                 // GET  /sucursales
  crearSucursal:    (datos)  => apiFetch("/sucursales", enviar("POST", datos)),                          // POST /sucursales
  eliminarSucursal: (id)     => apiFetch("/sucursales/" + id, { method: "DELETE" }),                     // DELETE /sucursales/{id}

  // Alquileres
  listarAlquileres: (filtros) => apiFetch("/alquileres" + consulta(filtros)),                            // GET  /alquileres
  crearAlquiler:    (datos)  => apiFetch("/alquileres", enviar("POST", datos)),                          // POST /alquileres
  devolver:         (id, d)  => apiFetch(`/alquileres/${id}/devolver`, enviar("PUT", d)),                // PUT  /alquileres/{id}/devolver
  cancelar:         (id)     => apiFetch(`/alquileres/${id}/cancelar`, { method: "PUT" }),               // PUT  /alquileres/{id}/cancelar

  // Sistema
  estadoServicios:  async () => {                                                                         // GET  /health/servicios
    const r = await fetch(BASE_URL + "/health/servicios");
    return r.json();
  },
};

/* Gestión de la sesión (el token se guarda solo mientras la pestaña esté abierta) */
const sesion = {
  guardar(token) {
    TOKEN = token;
    try { sessionStorage.setItem("token", token); } catch (e) { /* sin almacenamiento */ }
  },
  cerrar() {
    TOKEN = null;
    try { sessionStorage.removeItem("token"); } catch (e) { /* sin almacenamiento */ }
  },
  activa: () => Boolean(TOKEN),
};

function cambiarBaseUrl(url) {
  BASE_URL = url.trim().replace(/\/+$/, "");
  try { localStorage.setItem("baseUrl", BASE_URL); } catch (e) { /* sin almacenamiento */ }
}

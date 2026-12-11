/* =========================================================================
 * INTERFAZ DE LA PÁGINA WEB
 *
 * Organización:
 *   1. Utilidades (crear elementos, formatear euros y fechas, mensajes)
 *   2. Sesión y roles (login, cerrar sesión, mostrar solo lo que cada rol puede usar)
 *   3. Pestañas
 *   4. Una parte por pestaña: vehículos, alquileres, clientes, historial,
 *      sucursales, empleados y estado del sistema
 *
 * Toda la comunicación con el servidor se hace con el objeto `api` (api.js).
 * Los textos que llegan de la API se insertan siempre con textContent
 * (nunca con innerHTML), para evitar inyección de código (XSS).
 * ========================================================================= */

/* Nombre de la empresa: se cambia solo aquí y aparece en la matrícula del logo,
 * en los títulos y en la pestaña del navegador. */
const EMPRESA = { nombre: "RODA", lema: "Alquiler de vehículos" };

const estado = {
  usuario: null,       // {id, nombre, email, rol}
  vehiculos: [],
  sucursales: [],
  clientes: [],
  alquileres: [],
  vehiculoElegido: null,   // al pulsar «Alquilar» desde el parking
  filtroEstado: "",        // estado elegido en la leyenda
  busqueda: "",            // texto del buscador de coches
  resaltarAlquiler: null,  // fila de la tabla que se ilumina tras alquilar, devolver o cancelar
  vehiculoEnfocado: null,  // coche que debe quedar en el centro del carrusel al recargar
  vueltas: {},             // vehiculoId -> fecha de devolución prevista (alquileres activos)
};

/* ----------------------------------------------------------- 1. utilidades */
const $ = id => document.getElementById(id);

/* Crea un elemento HTML: el("p", {clase: "nota"}, "texto", otroElemento) */
function el(etiqueta, atributos = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  for (const [clave, valor] of Object.entries(atributos)) {
    if (valor === null || valor === undefined || valor === false) continue;
    if (clave === "clase") nodo.className = valor;
    else if (clave === "datos") Object.assign(nodo.dataset, valor);
    else nodo.setAttribute(clave, valor === true ? "" : valor);
  }
  for (const hijo of hijos.flat()) {
    if (hijo === null || hijo === undefined || hijo === false) continue;
    nodo.append(hijo instanceof Node ? hijo : document.createTextNode(String(hijo)));
  }
  return nodo;
}

const formatoEuros = new Intl.NumberFormat("es-ES", { style: "currency", currency: "EUR" });
const euros = n => formatoEuros.format(Number(n) || 0);
const fecha = iso => (iso ? iso.split("-").reverse().join("/") : "—");
const dos = n => String(n).padStart(2, "0");
/* minúsculas y sin tildes, para que «citroen» encuentre «Citroën» */
const normalizar = t => String(t).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");

function hoyISO(masDias = 0) {
  const d = new Date();
  d.setDate(d.getDate() + masDias);
  return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`;
}

function diasEntre(desdeISO, hastaISO) {
  const utc = iso => { const [a, m, d] = iso.split("-").map(Number); return Date.UTC(a, m - 1, d); };
  return Math.round((utc(hastaISO) - utc(desdeISO)) / 86400000);
}

const NOMBRE_ESTADO = {
  DISPONIBLE: "Disponible", ALQUILADO: "Alquilado", MANTENIMIENTO: "En mantenimiento",
  ACTIVO: "Activo", FINALIZADO: "Finalizado", CANCELADO: "Cancelado",
};
const NOMBRE_ROL = { CLIENTE: "Cliente", EMPLEADO: "Empleado", ADMINISTRADOR: "Administrador" };
const NOMBRE_PAGO = { TARJETA: "tarjeta", EFECTIVO: "efectivo", TRANSFERENCIA: "transferencia" };
const FACTOR_RECARGO = 1.5;   // el mismo que Alquiler.FACTOR_RECARGO en el servidor
/* Extras, descuento y cargos: los mismos valores que la clase Alquiler del
 * servidor. Aquí solo sirven para enseñar el presupuesto antes de cobrar;
 * el importe que se cobra de verdad lo calcula siempre el servidor. */
const EXTRAS = [
  { codigo: "SEGURO_TODO_RIESGO", nombre: "Seguro a todo riesgo", precioDia: 12 },
  { codigo: "CONDUCTOR_ADICIONAL", nombre: "Conductor adicional", precioDia: 6 },
  { codigo: "GPS", nombre: "GPS", precioDia: 5 },
  { codigo: "SILLA_INFANTIL", nombre: "Silla infantil", precioDia: 4 },
];
const DIAS_DESCUENTO = 7, PORCENTAJE_DESCUENTO = 0.10;
const CARGO_COMBUSTIBLE = 40;

const etiquetaEstado = e => el("span", { clase: `etiqueta est-${e}` }, NOMBRE_ESTADO[e] || e);

/* Elementos SVG (dibujos e iconos) */
const NS = "http://www.w3.org/2000/svg";
function svgEl(etiqueta, atributos = {}, ...hijos) {
  const nodo = document.createElementNS(NS, etiqueta);
  for (const [clave, valor] of Object.entries(atributos)) nodo.setAttribute(clave, valor);
  hijos.forEach(h => nodo.append(h));
  return nodo;
}
const icono = (nombre, clase = "icono") => svgEl("svg", { class: clase, "aria-hidden": "true" },
  svgEl("use", { href: `#i-${nombre}` }));

/* Matrícula española: franja azul con las estrellas de la UE y la E + «1234 BCD» */
function matricula(texto, clase = "") {
  const bonita = /^\d{4}[A-Z]{3}$/.test(texto) ? `${texto.slice(0, 4)} ${texto.slice(4)}` : texto;
  return el("span", { clase: `matricula ${clase}`, "aria-label": `Matrícula ${texto}` },
    el("span", { clase: "ue", "aria-hidden": "true" }, icono("ue", ""), "E"),
    el("span", { clase: "texto" }, bonita));
}

/* Aviso arriba de la pantalla, con un icono que se dibuja solo (animación) */
function mostrar(texto, tipo = "ok") {
  const caja = $("mensaje");
  caja.replaceChildren(icono(tipo === "ok" ? "ok" : "alerta", "icono icono-mensaje"), el("span", {}, texto));
  caja.className = "";
  void caja.offsetWidth;   // reinicia la animación aunque el aviso anterior siga visible
  caja.className = tipo;
  clearTimeout(mostrar.temporizador);
  mostrar.temporizador = setTimeout(() => (caja.className = ""), 7000);
}

/* Ejecuta una acción y muestra el error de la API si falla */
async function intentar(accion) {
  try {
    await accion();
  } catch (e) {
    if (e.estado === 401 && sesion.activa()) {
      cerrarSesion("Tu sesión ha caducado. Vuelve a entrar.");
      return;
    }
    mostrar(e.message, "error");
  }
}

$("mensaje").addEventListener("click", e => (e.currentTarget.className = ""));   // pulsar el aviso lo cierra

const datosDe = formulario => Object.fromEntries(new FormData(formulario));

/* Rellena un <select> conservando la opción elegida si sigue existiendo */
function rellenarSelect(select, opciones, textoVacio) {
  const elegido = select.dataset.deseado || select.value;
  delete select.dataset.deseado;
  select.replaceChildren();
  if (textoVacio !== undefined) select.append(el("option", { value: "" }, textoVacio));
  opciones.forEach(([valor, texto]) => select.append(el("option", { value: valor }, texto)));
  if ([...select.options].some(o => o.value === String(elegido))) select.value = elegido;
}

function vacio(tbody, columnas, texto) {
  tbody.replaceChildren(el("tr", {}, el("td", { colspan: columnas, clase: "vacio" }, texto)));
}

/* ------------------------------------------------------ 2. sesión y roles */
const puede = (...roles) => estado.usuario && roles.includes(estado.usuario.rol);
const esPersonal = () => puede("EMPLEADO", "ADMINISTRADOR");

function aplicarRol() {
  document.querySelectorAll("[data-roles]").forEach(nodo => {
    nodo.hidden = !nodo.dataset.roles.split(" ").includes(estado.usuario.rol);
  });
}

/* Pantalla de inicio: fondo, logo, frase y el botón «Empezar» */
function mostrarInicio() {
  $("vistaApp").hidden = true;
  $("vistaLogin").hidden = true;
  $("vistaInicio").hidden = false;
  $("btnEmpezar").focus();
}

function mostrarLogin(aviso) {
  $("vistaInicio").hidden = true;
  $("vistaApp").hidden = true;
  $("vistaLogin").hidden = false;
  $("baseUrl").value = BASE_URL;
  $("errorLogin").hidden = !aviso;
  $("errorLogin").textContent = aviso || "";
  // En pantallas grandes ponemos el cursor en el email; en el móvil no, para
  // que se lea primero la explicación de la aplicación
  if (window.innerWidth > 980) $("loginEmail").focus();
}

function iniciarApp() {
  $("vistaInicio").hidden = true;
  $("vistaLogin").hidden = true;
  $("vistaApp").hidden = false;
  const nombre = estado.usuario.nombre;
  $("usuarioNombre").textContent = nombre;
  $("usuarioRol").textContent = NOMBRE_ROL[estado.usuario.rol] || estado.usuario.rol;
  $("usuarioIniciales").textContent = nombre.split(/\s+/).slice(0, 2).map(p => p[0]).join("").toUpperCase();
  aplicarRol();
  cambiarPestana(estado.usuario.rol === "CLIENTE" ? "historial" : "vehiculos");
}

function cerrarSesion(aviso) {
  sesion.cerrar();
  estado.usuario = null;
  $("mensaje").className = "";   // que no se quede a la vista el último aviso de la sesión anterior
  $("formLogin").reset();
  mostrarLogin(aviso);
}

async function entrar(email, password) {
  $("errorLogin").hidden = true;
  try {
    const respuesta = await api.login(email, password);
    sesion.guardar(respuesta.accessToken);
    estado.usuario = respuesta.usuario;
    iniciarApp();
  } catch (e) {
    $("errorLogin").textContent = e.message;
    $("errorLogin").hidden = false;
  }
}

$("btnEmpezar").addEventListener("click", () => mostrarLogin());

$("formLogin").addEventListener("submit", e => {
  e.preventDefault();
  entrar($("loginEmail").value.trim(), $("loginPassword").value);
});

/* Botones «Probar como...»: rellenan el formulario y entran directamente */
document.querySelectorAll("[data-cuenta]").forEach(boton => boton.addEventListener("click", () => {
  const [email, password] = boton.dataset.cuenta.split("|");
  $("loginEmail").value = email;
  $("loginPassword").value = password;
  entrar(email, password);
}));

$("formConexion").addEventListener("submit", async e => {
  e.preventDefault();
  cambiarBaseUrl($("baseUrl").value);
  $("estadoConexion").textContent = "Comprobando…";
  try {
    await api.estadoServicios();
    $("estadoConexion").textContent = `Conectado con ${BASE_URL}.`;
  } catch (err) {
    $("estadoConexion").textContent = `No responde ninguna API en ${BASE_URL}.`;
  }
});

$("btnSalir").addEventListener("click", () => cerrarSesion());

/* ------------------------------------------------------------ 3. pestañas */
const cargadores = {
  vehiculos: cargarVehiculos,
  alquileres: cargarAlquileres,
  clientes: () => cargarClientes(),
  historial: cargarHistorial,
  sucursales: cargarSucursales,
  empleados: cargarEmpleados,
  sistema: cargarSistema,
  ayuda: async () => {},   // contenido fijo, no necesita datos
};

function cambiarPestana(nombre) {
  $("mensaje").className = "";   // el aviso de la pestaña anterior ya no aplica
  document.querySelectorAll("#pestanas button, .rail button").forEach(b => {
    const activa = b.dataset.tab === nombre;
    b.classList.toggle("activa", activa);
    b.setAttribute("aria-current", activa ? "page" : "false");
  });
  document.querySelectorAll("main .seccion").forEach(s => s.classList.toggle("activa", s.id === nombre));
  intentar(cargadores[nombre]);
}

document.addEventListener("click", e => {
  const boton = e.target.closest("#pestanas [data-tab], .rail [data-tab], [data-ir]");
  if (boton) cambiarPestana(boton.dataset.tab || boton.dataset.ir);
});

/* ------------------------------------------------------- 4a. VEHÍCULOS */
/* Los coches se ven en un carrusel 3D: la tarjeta del centro de frente y las
 * de los lados giradas. Se pasa con las flechas, el teclado, arrastrando o
 * pulsando una tarjeta lateral. */
const nombreSucursal = id => (estado.sucursales.find(s => s.id === id) || {}).nombre || "Sin sucursal";
const carrusel = { indice: 0, lista: [], inicioX: null, arrastrado: false };

const PINTURAS = ["#eef1f4", "#2f6fd6", "#c8473f", "#e9b949", "#9aa5b1", "#2f8f6a", "#7b5ea7", "#3b4456"];
const ES_FURGONETA = /transit|kangoo|vito|sprinter|berlingo|partner|ducato|master|trafic|caddy|doblo|jumpy|expert|crafter|furgo/i;
/* Fotos de los coches (frontend/img/coches). Se busca primero por matrícula
 * (por si hay dos coches del mismo modelo con fotos distintas) y si no, por
 * marca y modelo: así un coche nuevo de un modelo conocido también sale con
 * su foto. Los coches sin foto se siguen viendo con el dibujo de perfil. */
const FOTOS_MATRICULA = { "5309KRZ": "peugeot-208-verde" };
const FOTOS_MODELO = {
  "seat ibiza": "seat-ibiza", "ford transit": "ford-transit", "toyota corolla": "toyota-corolla",
  "renault kangoo": "renault-kangoo", "volkswagen golf": "volkswagen-golf", "cupra formentor": "cupra-formentor",
  "peugeot 208": "peugeot-208", "citroen berlingo": "citroen-berlingo", "kia sportage": "kia-sportage",
  "mercedes vito": "mercedes-vito", "hyundai tucson": "hyundai-tucson", "fiat ducato": "fiat-ducato",
  "audi a4": "audi-a4",
};
function fotoDe(v) {
  const nombre = FOTOS_MATRICULA[v.matricula]
    || FOTOS_MODELO[normalizar(`${v.marca} ${v.modelo}`).replace(/\s+/g, " ").trim()];
  return nombre ? `img/coches/${nombre}.jpg` : null;
}
/* La foto del coche o, si no tiene, su dibujo de perfil */
function imagenCoche(v) {
  const foto = fotoDe(v);
  return foto
    ? el("div", { clase: "foto-coche" }, el("img", { src: foto, alt: "", draggable: "false" }))
    : el("div", { clase: "dibujo" }, dibujoLateral(v, v.estado === "ALQUILADO"));
}

/* Matrícula española actual: 4 números + 3 consonantes, sin vocales, Ñ ni Q (igual que el servidor) */
const REGEX_MATRICULA = /^\d{4}[BCDFGHJKLMNPRSTVWXYZ]{3}$/;

async function cargarVehiculos() {
  // El personal ve además hasta cuándo está fuera cada coche alquilado
  const activos = esPersonal() ? api.listarAlquileres({ estado: "ACTIVO" }) : Promise.resolve([]);
  let alquileresActivos;
  [estado.vehiculos, estado.sucursales, alquileresActivos] =
    await Promise.all([api.listarVehiculos(), api.listarSucursales(), activos]);
  estado.vueltas = Object.fromEntries(alquileresActivos.map(a => [a.vehiculo.id, a.fechaFin]));
  const opciones = estado.sucursales.map(s => [s.id, s.nombre]);
  rellenarSelect($("fSucursalVehiculo"), opciones, "Todas");
  document.querySelectorAll(".selector-sucursal").forEach(sel => rellenarSelect(sel, opciones));
  pintarFlota();
}

/* Cifra grande con su explicación (panel de cifras) */
const cifra = (nombreIcono, valor, texto) => el("div", {}, icono(nombreIcono), el("strong", {}, valor), el("span", {}, texto));

/* Buscador: ¿coincide el coche con lo escrito? (matrícula, marca o modelo) */
function coincideBusqueda(v) {
  const texto = normalizar(estado.busqueda.trim());
  if (!texto) return true;
  const sinEspacios = t => t.replace(/\s+/g, "");
  return normalizar(`${v.marca} ${v.modelo}`).includes(texto)
      || sinEspacios(normalizar(v.matricula)).includes(sinEspacios(texto));
}

function pintarFlota() {
  const filtroSucursal = $("fSucursalVehiculo").value;
  // sucursal elegida + texto del buscador; sobre eso se cuentan los estados de la leyenda
  const deLaSucursal = estado.vehiculos.filter(v =>
    (!filtroSucursal || String(v.sucursalId) === filtroSucursal) && coincideBusqueda(v));
  const lista = deLaSucursal.filter(v => !estado.filtroEstado || v.estado === estado.filtroEstado);

  // Leyenda: cuántos coches hay de cada estado (y sirve de filtro)
  $("cTodos").textContent = deLaSucursal.length;
  ["DISPONIBLE", "ALQUILADO", "MANTENIMIENTO"].forEach(e => {
    $("c" + e).textContent = deLaSucursal.filter(v => v.estado === e).length;
  });
  document.querySelectorAll("#leyenda .ley").forEach(b =>
    b.classList.toggle("activa", b.dataset.estado === estado.filtroEstado));

  $("cifras").replaceChildren(
    cifra("coche", estado.vehiculos.length, "vehículos en la flota"),
    cifra("llave", estado.vehiculos.filter(v => v.estado === "DISPONIBLE").length, "libres ahora mismo"),
    cifra("edificio", estado.sucursales.length, estado.sucursales.length === 1 ? "sucursal" : "sucursales"));

  // Mantener en el centro el coche que estaba (o el que se acaba de gestionar)
  const anterior = estado.vehiculoEnfocado ?? (carrusel.lista[carrusel.indice] || {}).id;
  estado.vehiculoEnfocado = null;
  carrusel.lista = lista;
  carrusel.indice = Math.max(0, lista.findIndex(v => v.id === anterior));

  if (!lista.length) {
    const texto = estado.filtroEstado || filtroSucursal || estado.busqueda.trim()
      ? "No hay ningún coche con estos filtros o esta búsqueda. Pulsa «Todos» o borra la búsqueda para ver la flota completa."
      : "La flota está vacía. Un administrador puede añadir vehículos con «Añadir un vehículo a la flota».";
    $("pista").replaceChildren(el("div", { clase: "vacio-carrusel" }, el("p", {}, texto)));
    document.querySelector(".mandos").hidden = true;
    return;
  }
  document.querySelector(".mandos").hidden = false;
  $("pista").replaceChildren(...lista.map((v, i) => tarjetaCoche(v, i, lista.length)));
  colocar();
}

/* Dibujo del coche de perfil (turismo o furgoneta), con el color de su carrocería.
 * Si el coche está alquilado se dibuja solo su silueta: «la plaza está vacía». */
function dibujoLateral(v, soloSilueta) {
  const furgoneta = ES_FURGONETA.test(`${v.marca} ${v.modelo}`);
  const cuerpo = furgoneta
    ? "M14 76 L14 36 C14 27 20 22 30 22 L162 22 C172 22 178 27 184 35 L202 52 L222 55 C232 57 236 63 236 72 L236 76 Z"
    : "M14 72 C14 60 20 54 36 52 L70 49 C86 34 102 26 126 25 L152 25 C172 26 188 36 200 49 L222 53 C233 56 236 62 236 72 L236 76 L14 76 Z";
  const lunas = furgoneta
    ? ["M168 30 L180 30 L196 50 L168 50 Z", "M26 30 L150 30 L150 48 L26 48 Z"]
    : ["M84 49 C96 37 108 31 124 30 L124 49 Z", "M130 30 L150 30 C166 31 178 39 188 49 L130 49 Z"];
  const ruedas = furgoneta ? [62, 192] : [64, 190];
  const svg = svgEl("svg", { viewBox: "0 0 250 100", "aria-hidden": "true" },
    svgEl("ellipse", { cx: 125, cy: 91, rx: 112, ry: 6, fill: "rgba(0,0,0,.35)" }));

  if (soloSilueta) {
    // silueta discontinua en color tinta (el fondo de la tarjeta es claro)
    const trazo = { fill: "rgba(77,68,60,.05)", stroke: "rgba(77,68,60,.55)", "stroke-width": 2, "stroke-dasharray": "7 6" };
    svg.append(svgEl("path", { d: cuerpo, ...trazo }));
    ruedas.forEach(x => svg.append(svgEl("circle", { cx: x, cy: 76, r: 15, ...trazo })));
    return svg;
  }
  const color = PINTURAS[v.id % PINTURAS.length];
  svg.append(
    svgEl("path", { d: cuerpo, fill: color, stroke: "rgba(0,0,0,.28)", "stroke-width": 1.5 }),
    svgEl("path", { d: "M30 58 L220 58", stroke: "rgba(255,255,255,.35)", "stroke-width": 2 }),
    ...lunas.map((d, i) => svgEl("path", { d, fill: "#2a3647", opacity: furgoneta && i === 1 ? .75 : .92 })),
    svgEl("path", { d: furgoneta ? "M158 24 L158 74 M100 50 L100 74" : "M127 50 L127 74", stroke: "rgba(0,0,0,.25)", "stroke-width": 1.5, fill: "none" }),
    svgEl("rect", { x: 228, y: 58, width: 8, height: 5, rx: 2, fill: "#fff3c4" }),
    svgEl("rect", { x: 14, y: 57, width: 5, height: 7, rx: 1.5, fill: "#e2574c" }));
  ruedas.forEach(x => svg.append(
    svgEl("circle", { cx: x, cy: 76, r: 15, fill: "#1c1c1f" }),
    svgEl("circle", { cx: x, cy: 76, r: 8, fill: "#c9ccd2" }),
    svgEl("circle", { cx: x, cy: 76, r: 3, fill: "#6b6f77" })));
  return svg;
}

function tarjetaCoche(v, i, total) {
  const vuelta = estado.vueltas[v.id];
  // ¿Debía haber vuelto ya? (alquilado y con la fecha de devolución pasada)
  const retraso = v.estado === "ALQUILADO" && vuelta ? Math.max(0, diasEntre(vuelta, hoyISO())) : 0;
  const chip = {
    DISPONIBLE: "Libre para alquilar",
    ALQUILADO: retraso ? `Con retraso: debía volver el ${fecha(vuelta)}`
             : vuelta ? `Fuera hasta el ${fecha(vuelta)}` : "Alquilado",
    MANTENIMIENTO: "En el taller",
  }[v.estado];

  let pie;
  if (esPersonal() && v.estado === "DISPONIBLE") {
    pie = el("div", { clase: "acciones" },
      el("button", { clase: "oscuro", datos: { accion: "alquilar" } }, "Alquilar este coche"));
  } else {
    pie = el("p", { clase: "aviso-plaza" }, {
      DISPONIBLE: "Pídelo en cualquier oficina: está listo para salir.",
      ALQUILADO: retraso ? `Lleva ${retraso} ${retraso === 1 ? "día" : "días"} de retraso: hay que reclamar la devolución.`
               : vuelta ? `Lo tiene un cliente. Vuelve el ${fecha(vuelta)}.` : "Lo tiene un cliente ahora mismo.",
      MANTENIMIENTO: "Está en revisión: no se puede alquilar hasta que salga del taller.",
    }[v.estado]);
  }

  const tarjeta = el("article", {
      clase: `tarjeta-coche est-${v.estado}${v.estado === "ALQUILADO" ? " sin-coche" : ""}${retraso ? " con-retraso" : ""}`,
      datos: { id: v.id, i }, "aria-label": `${v.marca} ${v.modelo}, ${chip}` },
    el("div", { clase: "escena" }),   // fondo «de estudio»: pared, suelo y el logo RODA
    imagenCoche(v),
    el("span", { clase: "chip-estado" }, chip),
    el("div", { clase: "info-coche" },
      el("div", { clase: "linea-sup" }, matricula(v.matricula, "pequena"),
        el("span", { clase: "contador" }, `${i + 1} / ${total}`)),
      el("h3", {}, `${v.marca} ${v.modelo}`),
      el("div", { clase: "datos" },
        el("span", { clase: "precio" }, `${euros(v.precioDia)} al día`),
        el("span", { clase: "lugar" }, icono("lugar"), nombreSucursal(v.sucursalId))),
      pie));

  if (puede("ADMINISTRADOR")) {
    const menu = el("div", { clase: "menu-gestion", hidden: true },
      v.estado === "DISPONIBLE" ? el("button", { datos: { accion: "mantenimiento" } }, "Enviar al taller") : null,
      v.estado === "MANTENIMIENTO" ? el("button", { datos: { accion: "reactivar" } }, "Ya está reparado") : null,
      v.estado !== "ALQUILADO" ? el("button", { clase: "peligro", datos: { accion: "baja" } }, "Dar de baja") : null,
      el("form", { datos: { accion: "precio" } },
        el("label", {}, "Precio por día (€)",
          el("input", { name: "precioDia", type: "number", min: "1", step: "0.01", value: v.precioDia, required: true })),
        el("button", { type: "submit" }, "Guardar precio")));
    tarjeta.append(
      el("button", { clase: "btn-menu", datos: { accion: "menu" }, "aria-label": "Gestionar este vehículo",
                     title: "Gestionar este vehículo" }, icono("puntos")),
      menu);
  }
  return tarjeta;
}

/* Coloca cada tarjeta según su distancia a la del centro (las variables --d y
 * --abs las usa el CSS para girarlas y alejarlas) */
function colocar() {
  const { lista, indice } = carrusel;
  [...$("pista").children].forEach((t, i) => {
    const d = i - indice, a = Math.abs(d);
    t.style.setProperty("--d", d);
    t.style.setProperty("--abs", Math.min(a, 3));
    t.classList.toggle("actual", d === 0);
    t.classList.toggle("lateral", d !== 0);
    t.classList.toggle("lejos", a > 2);
    t.setAttribute("aria-hidden", d === 0 ? "false" : "true");
    // solo se puede tabular dentro de la tarjeta del centro
    t.querySelectorAll("button, input").forEach(c => (c.tabIndex = d === 0 ? 0 : -1));
    if (d !== 0) t.querySelector(".menu-gestion")?.setAttribute("hidden", "");
  });
  const v = lista[indice];
  $("mandoTitulo").textContent = `${v.marca} ${v.modelo}`;
  $("mandoSub").textContent = `${NOMBRE_ESTADO[v.estado] === "Disponible" ? "Libre" : NOMBRE_ESTADO[v.estado]}, ` +
                              `${euros(v.precioDia)} al día. Desliza para ver más.`;
  const foto = fotoDe(v);   // el coche en pequeño: su foto o su dibujo
  $("miniatura").replaceChildren(foto ? el("img", { src: foto, alt: "" }) : dibujoLateral(v, v.estado === "ALQUILADO"));
  $("puntos").replaceChildren(...lista.map((_, i) => el("i", { clase: i === indice ? "activo" : "" })));
  $("btnAnterior").disabled = indice === 0;
  $("btnSiguiente").disabled = indice === lista.length - 1;
}

function irA(i) {
  carrusel.indice = Math.max(0, Math.min(carrusel.lista.length - 1, i));
  colocar();
}

$("btnAnterior").addEventListener("click", () => irA(carrusel.indice - 1));
$("btnSiguiente").addEventListener("click", () => irA(carrusel.indice + 1));
$("carrusel").addEventListener("keydown", e => {
  if (e.target.closest("input")) return;
  if (e.key === "ArrowLeft") { e.preventDefault(); irA(carrusel.indice - 1); }
  if (e.key === "ArrowRight") { e.preventDefault(); irA(carrusel.indice + 1); }
});
// Arrastrar con el ratón o deslizar con el dedo
$("carrusel").addEventListener("pointerdown", e => {
  if (e.target.closest("input, .menu-gestion")) return;
  carrusel.inicioX = e.clientX;
});
window.addEventListener("pointerup", e => {
  if (carrusel.inicioX === null) return;
  const recorrido = e.clientX - carrusel.inicioX;
  carrusel.inicioX = null;
  if (Math.abs(recorrido) > 45) {
    // el clic que el navegador lanza al soltar no debe contar como pulsar una tarjeta
    carrusel.arrastrado = true;
    setTimeout(() => (carrusel.arrastrado = false), 60);
    irA(carrusel.indice + (recorrido < 0 ? 1 : -1));
  }
});

$("leyenda").addEventListener("click", e => {
  const boton = e.target.closest("button.ley");
  if (!boton) return;
  estado.filtroEstado = boton.dataset.estado;
  pintarFlota();
});
$("fSucursalVehiculo").addEventListener("change", pintarFlota);
// El buscador filtra mientras se escribe
$("buscarVehiculo").addEventListener("input", e => {
  estado.busqueda = e.target.value;
  pintarFlota();
});

/* Acciones dentro de las tarjetas */
async function gestionar(id, accion, texto) {
  await api.modificarVehiculo(id, accion);
  mostrar(texto);
  estado.vehiculoEnfocado = id;
  await cargarVehiculos();
}

$("pista").addEventListener("click", e => {
  if (carrusel.arrastrado) { carrusel.arrastrado = false; return; }
  const tarjeta = e.target.closest(".tarjeta-coche");
  if (!tarjeta) return;
  const i = Number(tarjeta.dataset.i);
  if (i !== carrusel.indice) { irA(i); return; }          // tarjeta lateral: traerla al centro

  const boton = e.target.closest("button[data-accion]");
  if (!boton) return;
  const id = Number(tarjeta.dataset.id);
  const v = estado.vehiculos.find(x => x.id === id);
  const acciones = {
    menu: () => tarjeta.querySelector(".menu-gestion").toggleAttribute("hidden"),
    alquilar: () => { estado.vehiculoElegido = id; cambiarPestana("alquileres"); },
    mantenimiento: () => intentar(() => gestionar(id, { estado: "MANTENIMIENTO" },
      `${v.matricula} enviado al taller: ya no se puede alquilar.`)),
    reactivar: () => intentar(() => gestionar(id, { estado: "DISPONIBLE" },
      `${v.matricula} vuelve a estar disponible.`)),
    baja: () => {
      if (!confirm(`¿Dar de baja el vehículo ${v.matricula} (${v.marca} ${v.modelo})? Se eliminará de la flota.`)) return;
      intentar(async () => {
        await api.bajaVehiculo(id);
        mostrar(`${v.matricula} dado de baja.`);
        await cargarVehiculos();
      });
    },
  };
  acciones[boton.dataset.accion]?.();
});

$("pista").addEventListener("submit", e => {
  const formulario = e.target.closest("form[data-accion='precio']");
  if (!formulario) return;
  e.preventDefault();
  const id = Number(formulario.closest(".tarjeta-coche").dataset.id);
  const precio = Number(datosDe(formulario).precioDia);
  intentar(async () => {
    const v = await api.modificarVehiculo(id, { precioDia: precio });
    mostrar(`Nuevo precio de ${v.matricula}: ${euros(v.precioDia)} al día.`);
    estado.vehiculoEnfocado = id;
    await cargarVehiculos();
  });
});

/* Comprueba la matrícula en el navegador antes de enviarla, para explicar el
 * error al momento (el servidor la vuelve a comprobar igualmente) */
function problemaMatricula(texto) {
  if (!texto) return "Escribe la matrícula.";
  if (!/^\d{4}/.test(texto)) return "La matrícula tiene que empezar por 4 números (ej. 7425KTV).";
  if (texto.length !== 7) return "La matrícula tiene 7 caracteres: 4 números y 3 letras (ej. 7425KTV).";
  if (/[AEIOU]/.test(texto)) return "Las matrículas españolas no llevan vocales: usa solo consonantes (ej. 7425KTV).";
  if (/[QÑ]/.test(texto)) return "Las matrículas españolas no llevan ni Q ni Ñ.";
  if (!REGEX_MATRICULA.test(texto)) return "La matrícula debe tener el formato 1234BCD: 4 números y 3 consonantes.";
  if (estado.vehiculos.some(v => v.matricula === texto)) return `Ya hay un vehículo con la matrícula ${texto} en la flota.`;
  return "";
}

$("formVehiculo").addEventListener("submit", e => {
  e.preventDefault();
  const d = datosDe(e.target);
  // igual que el servidor: en mayúsculas y sin espacios ni guiones
  d.matricula = d.matricula.toUpperCase().replace(/[\s-]/g, "");
  const aviso = $("avisoVehiculo");
  const problema = problemaMatricula(d.matricula);
  if (problema) {
    aviso.textContent = problema;
    aviso.hidden = false;
    e.target.matricula.focus();
    return;
  }
  aviso.hidden = true;
  intentar(async () => {
    try {
      const v = await api.crearVehiculo({ ...d, precioDia: Number(d.precioDia), sucursalId: Number(d.sucursalId) });
      mostrar(`Vehículo ${v.matricula} (${v.marca} ${v.modelo}) añadido a la flota.`);
      e.target.reset();
      // quitamos filtros y búsqueda para que el coche nuevo se vea seguro en el carrusel
      estado.filtroEstado = "";
      estado.busqueda = "";
      $("buscarVehiculo").value = "";
      $("fSucursalVehiculo").value = "";
      estado.vehiculoEnfocado = v.id;
      await cargarVehiculos();
      $("carrusel").scrollIntoView({ behavior: "smooth", block: "center" });
    } catch (error) {
      // el error también se escribe junto al formulario, que es donde está mirando el usuario
      aviso.textContent = error.message;
      aviso.hidden = false;
      throw error;
    }
  });
});

/* ------------------------------------------------------ 4b. ALQUILERES */
const nombreCliente = id => (estado.clientes.find(c => c.id === id) || {}).nombre || `Cliente ${id}`;
let disponibles = [];

/* Días de retraso de un alquiler ACTIVO (0 si aún está a tiempo) y el recargo
 * que se cobraría si se devolviera hoy (mismo cálculo que el servidor: × 1,5) */
const diasRetraso = a => (a.estado === "ACTIVO" ? Math.max(0, diasEntre(a.fechaFin, hoyISO())) : 0);
const recargoHoy = a => diasRetraso(a) * a.vehiculo.precioDia * FACTOR_RECARGO;

async function cargarAlquileres() {
  [estado.alquileres, estado.clientes, disponibles, estado.sucursales] = await Promise.all([
    api.listarAlquileres(), api.listarClientes(), api.listarVehiculos({ disponibles: true }),
    api.listarSucursales(),
  ]);

  rellenarSelect($("selClienteAlquiler"),
    estado.clientes.map(c => [c.id, `${c.nombre} (${c.dni})`]),
    estado.clientes.length ? "Elige un cliente" : "No hay clientes: regístralos en «Clientes»");
  if (estado.vehiculoElegido) $("selVehiculoAlquiler").dataset.deseado = estado.vehiculoElegido;
  estado.vehiculoElegido = null;
  rellenarSelect($("selVehiculoAlquiler"),
    disponibles.map(v => [v.id, `${v.matricula}  ${v.marca} ${v.modelo} (${euros(v.precioDia)}/día)`]),
    disponibles.length ? "Elige un vehículo" : "No hay vehículos disponibles");
  rellenarSelect($("fClienteAlquiler"), estado.clientes.map(c => [c.id, c.nombre]), "Todos");

  if (!$("fechaInicio").value) $("fechaInicio").value = hoyISO();
  if (!$("fechaFin").value) $("fechaFin").value = hoyISO(3);
  $("fechaInicio").min = hoyISO();
  actualizarPresupuesto();
  pintarAlquileres();
}

function actualizarPresupuesto() {
  const v = disponibles.find(x => String(x.id) === $("selVehiculoAlquiler").value);
  const desde = $("fechaInicio").value, hasta = $("fechaFin").value;
  $("fechaFin").min = desde || hoyISO();
  const caja = $("presupuesto");
  if (!v || !desde || !hasta) {
    caja.textContent = "Elige vehículo y fechas para ver el importe.";
    return;
  }
  const dias = diasEntre(desde, hasta);
  if (dias < 0) {
    caja.textContent = "La fecha de fin no puede ser anterior a la de inicio.";
    return;
  }
  const facturables = Math.max(1, dias);
  const elegidos = EXTRAS.filter(x => $("formAlquiler").querySelector(`input[value="${x.codigo}"]`).checked);
  const porDiaExtras = elegidos.reduce((suma, x) => suma + x.precioDia, 0);
  const coche = facturables * v.precioDia, extras = facturables * porDiaExtras;
  const descuento = facturables >= DIAS_DESCUENTO ? Math.round((coche + extras) * PORCENTAJE_DESCUENTO * 100) / 100 : 0;
  const lineas = [`${facturables} ${facturables === 1 ? "día" : "días"} × ${euros(v.precioDia)}`];
  if (extras) lineas.push(`extras ${euros(extras)}`);
  if (descuento) lineas.push(`−10 % por ${DIAS_DESCUENTO} días o más (${euros(descuento)})`);
  caja.replaceChildren(`${lineas.join(" + ").replace("+ −", "−")} = `, el("strong", {}, euros(coche + extras - descuento)));
}

/* Casillas de extras y seguros, a partir del catálogo EXTRAS */
$("extrasAlquiler").replaceChildren(...EXTRAS.map(x =>
  el("label", { clase: "extra" },
    el("input", { type: "checkbox", name: "extras", value: x.codigo }),
    el("span", {}, x.nombre), el("small", {}, `${euros(x.precioDia)}/día`))));

["selVehiculoAlquiler", "fechaInicio", "fechaFin", "extrasAlquiler"].forEach(id =>
  $(id).addEventListener("input", actualizarPresupuesto));

$("formAlquiler").addEventListener("submit", e => {
  e.preventDefault();
  const d = datosDe(e.target);
  const extras = new FormData(e.target).getAll("extras");   // todas las casillas marcadas
  intentar(async () => {
    const a = await api.crearAlquiler({
      clienteId: Number(d.clienteId), vehiculoId: Number(d.vehiculoId),
      fechaInicio: d.fechaInicio, fechaFin: d.fechaFin, metodoPago: d.metodoPago, extras,
    });
    mostrar(`Alquiler nº ${a.id} creado: ${a.vehiculo.matricula} para ${nombreCliente(a.clienteId)}. ` +
            `Cobrados ${euros(a.importePagado)} con ${NOMBRE_PAGO[a.pagos[0].metodo]}.`);
    estado.resaltarAlquiler = a.id;
    e.target.querySelectorAll("input[name='extras']").forEach(c => { c.checked = false; });
    await cargarAlquileres();
    mostrarTicket(a, "alquiler");
  });
});

$("fEstadoAlquiler").addEventListener("change", pintarAlquileres);
$("fClienteAlquiler").addEventListener("change", pintarAlquileres);
// «Ver solo los retrasados» en el aviso de retrasos
$("avisoRetrasos").addEventListener("click", e => {
  if (!e.target.closest("[data-accion='verRetrasos']")) return;
  $("fEstadoAlquiler").value = "RETRASO";
  pintarAlquileres();
});

function pintarAlquileres() {
  const fEstado = $("fEstadoAlquiler").value, fCliente = $("fClienteAlquiler").value;
  const lista = estado.alquileres
    .filter(a => (!fEstado || (fEstado === "RETRASO" ? diasRetraso(a) > 0 : a.estado === fEstado))
                 && (!fCliente || String(a.clienteId) === fCliente))
    .sort((a, b) => diasRetraso(b) - diasRetraso(a) || b.id - a.id);   // primero los retrasados
  const resaltar = estado.resaltarAlquiler;
  estado.resaltarAlquiler = null;

  // Aviso de retrasos: cuántos hay y cuánto recargo sumarían si se devolvieran hoy
  const retrasados = estado.alquileres.filter(a => diasRetraso(a) > 0);
  const aviso = $("avisoRetrasos");
  aviso.hidden = !retrasados.length;
  if (retrasados.length) {
    const total = retrasados.reduce((suma, a) => suma + recargoHoy(a), 0);
    aviso.replaceChildren(icono("alerta"),
      el("p", {}, el("strong", {}, retrasados.length === 1
          ? "Hay 1 alquiler con retraso." : `Hay ${retrasados.length} alquileres con retraso.`),
        ` Si se devolvieran hoy, se cobrarían ${euros(total)} de recargo en total ` +
        "(1,5 × el precio por cada día de retraso)."),
      el("button", { clase: "cristal pequeno", type: "button", datos: { accion: "verRetrasos" } },
        "Ver solo los retrasados"));
  }

  const tbody = $("tablaAlquileres").tBodies[0];
  if (!lista.length) {
    return vacio(tbody, 8, estado.alquileres.length
      ? "No hay alquileres con estos filtros."
      : "Aún no hay alquileres. Crea el primero con el formulario de arriba.");
  }

  tbody.replaceChildren(...lista.map(a => {
    const acciones = el("td", { clase: "acciones-tabla" });
    if (a.estado === "ACTIVO") {
      acciones.append(
        el("button", { clase: "primario", datos: { accion: "devolver", id: a.id } }, "Registrar devolución"),
        el("button", { clase: "peligro", datos: { accion: "cancelar", id: a.id } }, "Cancelar"));
    }
    acciones.append(el("button", { clase: "enlace", datos: { accion: "pagos", id: a.id } },
      `Pagos (${a.pagos.length})`));
    const retraso = diasRetraso(a);
    const clases = [retraso ? "retrasado" : "", a.id === resaltar ? "resaltada" : ""].join(" ").trim();
    return el("tr", { datos: { id: a.id }, clase: clases || null },
      el("td", {}, a.id),
      el("td", {}, nombreCliente(a.clienteId)),
      el("td", {}, matricula(a.vehiculo.matricula, "pequena"), " ", `${a.vehiculo.marca} ${a.vehiculo.modelo}`),
      el("td", {}, fecha(a.fechaInicio)),
      el("td", {}, fecha(a.fechaFin),
        retraso ? el("small", { clase: "retraso" }, `${retraso} ${retraso === 1 ? "día" : "días"} de retraso`) : null),
      el("td", {}, etiquetaEstado(a.estado)),
      el("td", { clase: "num" }, euros(a.costeTotal),
        a.recargo > 0 ? el("small", { clase: "recargo" }, `incluye ${euros(a.recargo)} de recargo`) : null,
        retraso ? el("small", { clase: "retraso" }, `+${euros(recargoHoy(a))} si se devuelve hoy`) : null),
      acciones);
  }));
}

/* Abre o cierra una fila de detalle debajo de la fila del alquiler */
function filaDetalle(fila, tipo, contenido) {
  const siguiente = fila.nextElementSibling;
  const yaAbierta = siguiente && siguiente.classList.contains("detalle");
  if (yaAbierta) siguiente.remove();
  if (yaAbierta && siguiente.dataset.tipo === tipo) return;
  fila.after(el("tr", { clase: "detalle", datos: { tipo } }, el("td", { colspan: 8 }, contenido)));
}

$("tablaAlquileres").addEventListener("click", e => {
  const boton = e.target.closest("button[data-accion]");
  if (!boton) return;
  const id = Number(boton.dataset.id);
  const a = estado.alquileres.find(x => x.id === id);
  const fila = boton.closest("tr");

  if (boton.dataset.accion === "pagos") {
    filaDetalle(fila, "pagos", el("ol", { clase: "pagos" }, a.pagos.map(p =>
      el("li", {}, el("strong", {}, euros(p.importe)),
        ` con ${NOMBRE_PAGO[p.metodo]} el ${fecha(p.fecha)}: ${p.concepto}. `,
        el("span", { clase: "nota" }, `Referencia ${p.referencia || "—"}`)))));
  }

  if (boton.dataset.accion === "devolver") {
    const aviso = el("p", { clase: "presupuesto" });
    const entrada = el("input", { name: "fechaDevolucion", type: "date", value: hoyISO(), min: a.fechaInicio, required: true });
    const lleno = el("input", { name: "depositoLleno", type: "checkbox", checked: true });
    const danos = el("input", { name: "cargoDanos", type: "number", min: 0, max: 5000, step: "0.01", value: 0 });
    const descripcion = el("input", { name: "descripcionDanos", maxlength: 200, placeholder: "Solo si hay daños" });
    const sucursal = el("select", { name: "sucursalDevolucionId" },
      el("option", { value: "" }, "La misma donde se recogió"),
      ...estado.sucursales.map(s => el("option", { value: s.id }, s.nombre)));
    const calcular = () => {
      const retraso = entrada.value ? Math.max(0, diasEntre(a.fechaFin, entrada.value)) : 0;
      const recargo = retraso * a.vehiculo.precioDia * FACTOR_RECARGO;
      const combustible = lleno.checked ? 0 : CARGO_COMBUSTIBLE;
      const importeDanos = Math.max(0, Number(danos.value) || 0);
      descripcion.required = importeDanos > 0;
      const partes = [];
      if (recargo) partes.push(`Llega ${retraso} ${retraso === 1 ? "día" : "días"} tarde: recargo de ${euros(recargo)} ` +
                               `(${retraso} × ${euros(a.vehiculo.precioDia)} × 1,5)`);
      if (combustible) partes.push(`combustible ${euros(combustible)}`);
      if (importeDanos) partes.push(`daños ${euros(importeDanos)}`);
      aviso.textContent = partes.length
        ? `${partes.join(" · ")}. Total a cobrar: ${euros(recargo + combustible + importeDanos)}.`
        : "Devolución a tiempo, con el depósito lleno y sin daños: no hay nada más que cobrar.";
    };
    [entrada, lleno, danos].forEach(c => c.addEventListener("input", calcular));
    calcular();
    filaDetalle(fila, "devolver", el("form", { clase: "fila", datos: { accion: "devolver", id } },
      el("label", {}, "Fecha de devolución", entrada),
      el("label", {}, "Sucursal de devolución", sucursal),
      el("label", { clase: "casilla" }, lleno, `El depósito vuelve lleno (si no, ${euros(CARGO_COMBUSTIBLE)})`),
      el("label", {}, "Daños (€)", danos),
      el("label", {}, "Descripción de los daños", descripcion),
      el("label", {}, "Pago de los cargos",
        el("select", { name: "metodoPagoRecargo" },
          el("option", { value: "TARJETA" }, "Tarjeta"),
          el("option", { value: "EFECTIVO" }, "Efectivo"),
          el("option", { value: "TRANSFERENCIA" }, "Transferencia"))),
      aviso,
      el("button", { clase: "primario", type: "submit" }, "Confirmar devolución")));
  }

  if (boton.dataset.accion === "cancelar") {
    if (!confirm(`¿Cancelar el alquiler nº ${id}? El vehículo ${a.vehiculo.matricula} volverá a estar disponible.`)) return;
    intentar(async () => {
      await api.cancelar(id);
      mostrar(`Alquiler nº ${id} cancelado. ${a.vehiculo.matricula} vuelve a estar disponible.`);
      estado.resaltarAlquiler = id;
      await cargarAlquileres();
    });
  }
});

$("tablaAlquileres").addEventListener("submit", e => {
  const formulario = e.target.closest("form[data-accion='devolver']");
  if (!formulario) return;
  e.preventDefault();
  const id = Number(formulario.dataset.id);
  const d = datosDe(formulario);
  intentar(async () => {
    const a = await api.devolver(id, {
      fechaDevolucion: d.fechaDevolucion, metodoPagoRecargo: d.metodoPagoRecargo,
      depositoLleno: formulario.elements.depositoLleno.checked,
      cargoDanos: Number(d.cargoDanos) || 0, descripcionDanos: d.descripcionDanos || "",
      sucursalDevolucionId: d.sucursalDevolucionId ? Number(d.sucursalDevolucionId) : null,
    });
    const cargos = a.recargo + a.cargoCombustible + a.cargoDanos;
    const donde = a.sucursalDevolucionId ? ` Queda en ${nombreSucursal(a.sucursalDevolucionId)}.` : "";
    mostrar(cargos === 0
      ? `${a.vehiculo.matricula} devuelto a tiempo, sin cargos. Ya está disponible.${donde}`
      : cargos === a.recargo
        ? `${a.vehiculo.matricula} devuelto con retraso. Recargo cobrado: ${euros(a.recargo)}. Total del alquiler: ${euros(a.costeTotal)}.${donde}`
        : `${a.vehiculo.matricula} devuelto. Cargos cobrados: ${euros(cargos)}. Total del alquiler: ${euros(a.costeTotal)}.${donde}`);
    estado.resaltarAlquiler = a.id;
    await cargarAlquileres();
    mostrarTicket(a, "devolucion");
  });
});

/* ----------------------------------------------- RESGUARDO (TICKET) */
/* Al alquilar o devolver aparece un resguardo con los datos y el cobro.
 * Se construye con el() (textContent), como el resto de la página. */
function marcaAnimada() {   // círculo y ✓ que se dibujan solos (ver .marca-ok en el CSS)
  return svgEl("svg", { class: "marca-ok", viewBox: "0 0 52 52", "aria-hidden": "true" },
    svgEl("circle", { cx: 26, cy: 26, r: 23, pathLength: 1 }),
    svgEl("path", { d: "M15 27l7.5 7.5L37 19", pathLength: 1 }));
}

const filaTicket = (etiqueta, valor) => el("div", { clase: "ticket-fila" }, el("dt", {}, etiqueta), el("dd", {}, valor));

function mostrarTicket(a, tipo) {
  const devolucion = tipo === "devolucion";
  const pago = a.pagos[a.pagos.length - 1];   // el último cobro: el alquiler o el recargo
  const filas = [
    filaTicket("Cliente", nombreCliente(a.clienteId)),
    filaTicket("Vehículo", [matricula(a.vehiculo.matricula, "pequena"), ` ${a.vehiculo.marca} ${a.vehiculo.modelo}`]),
    filaTicket("Recogida", fecha(a.fechaInicio)),
    filaTicket("Devolución prevista", fecha(a.fechaFin)),
  ];
  let nota;
  if (devolucion) {
    const retraso = Math.max(0, diasEntre(a.fechaFin, a.fechaDevolucionReal));
    filas.push(filaTicket("Devuelto el", fecha(a.fechaDevolucionReal)));
    if (a.sucursalDevolucionId) filas.push(filaTicket("Devuelto en", nombreSucursal(a.sucursalDevolucionId)));
    filas.push(filaTicket("Días de retraso", retraso ? String(retraso) : "Ninguno"));
    if (a.recargo > 0) filas.push(filaTicket("Recargo cobrado", euros(a.recargo)));
    if (a.cargoCombustible > 0) filas.push(filaTicket("Combustible", euros(a.cargoCombustible)));
    if (a.cargoDanos > 0) filas.push(filaTicket(`Daños: ${a.descripcionDanos}`, euros(a.cargoDanos)));
    if (a.recargo + a.cargoCombustible + a.cargoDanos > 0) {
      filas.push(filaTicket("Forma de pago de los cargos", NOMBRE_PAGO[pago.metodo]),
                 filaTicket("Referencia del pago", pago.referencia || "—"));
    }
    nota = a.sucursalDevolucionId
      ? `El vehículo queda disponible en ${nombreSucursal(a.sucursalDevolucionId)}.`
      : "El vehículo vuelve a estar disponible para alquilar.";
  } else {
    filas.push(filaTicket("Días", String(a.dias)),
               filaTicket(`Vehículo (${a.dias} × ${euros(a.vehiculo.precioDia)})`, euros(a.costeBase)));
    (a.extras || []).forEach(x =>
      filas.push(filaTicket(`${x.nombre} (${a.dias} × ${euros(x.precioDia)})`, euros(x.importe))));
    if (a.descuento > 0) filas.push(filaTicket(`Descuento por ${DIAS_DESCUENTO} días o más (10 %)`, `−${euros(a.descuento)}`));
    filas.push(filaTicket("Forma de pago", NOMBRE_PAGO[pago.metodo]),
               filaTicket("Referencia del pago", pago.referencia || "—"));
    nota = `Si se devuelve tarde, se cobrarán ${euros(a.vehiculo.precioDia * FACTOR_RECARGO)} ` +
           "por cada día de retraso (1,5 × el precio por día).";
  }

  $("ticketContenido").replaceChildren(
    el("div", { clase: "ticket-cabecera" },
      matricula(EMPRESA.nombre, "ticket-logo"),
      el("span", { clase: "ticket-numero" }, `Alquiler nº ${a.id}`)),
    marcaAnimada(),
    el("h3", { id: "ticketTitulo" }, devolucion ? "Vehículo devuelto" : "Alquiler confirmado"),
    el("p", { clase: "nota" }, devolucion
      ? (a.recargo + a.cargoCombustible + a.cargoDanos > 0
          ? "Se han cobrado los cargos de la devolución." : "Devuelto a tiempo, sin cargos.")
      : "El pago se ha aprobado y el coche queda reservado."),
    el("dl", { clase: "ticket-datos" }, filas),
    el("div", { clase: "ticket-total" },
      el("span", {}, devolucion ? "Total del alquiler" : "Total cobrado"),
      el("strong", {}, euros(devolucion ? a.costeTotal : a.importePagado))),
    el("p", { clase: "nota ticket-nota" }, nota));
  $("ticket").showModal();
}

$("btnCerrarTicket").addEventListener("click", () => $("ticket").close());
$("btnImprimirTicket").addEventListener("click", () => window.print());
// Clic fuera del resguardo (en el fondo oscuro): se cierra
$("ticket").addEventListener("click", e => { if (e.target === $("ticket")) $("ticket").close(); });

/* --------------------------------------------------------- 4c. CLIENTES */
async function cargarClientes(dni) {
  estado.clientes = await api.listarClientes(dni || undefined);
  const tbody = $("tablaClientes").tBodies[0];
  if (!estado.clientes.length) {
    return vacio(tbody, 7, dni
      ? `No hay ningún cliente con el DNI ${dni}. Puedes registrarlo con «Registrar un cliente nuevo».`
      : "Aún no hay clientes. Regístralos con «Registrar un cliente nuevo» para poder alquilarles vehículos.");
  }
  tbody.replaceChildren(...estado.clientes.map(c => el("tr", {},
    el("td", {}, c.id), el("td", {}, c.nombre), el("td", {}, c.dni), el("td", {}, c.email),
    el("td", {}, c.telefono), el("td", {}, c.carnetConducir),
    el("td", { clase: "acciones-tabla" },
      el("button", { clase: "enlace", datos: { accion: "ver", id: c.id } }, "Ver alquileres"),
      el("button", { clase: "enlace", datos: { accion: "editar", id: c.id } }, "Editar contacto")))));
}

$("formCliente").addEventListener("submit", e => {
  e.preventDefault();
  intentar(async () => {
    const c = await api.crearCliente(datosDe(e.target));
    mostrar(`Cliente registrado: ${c.nombre} (${c.dni}). Ya puede entrar con su email y contraseña.`);
    e.target.reset();
    await cargarClientes();
  });
});

$("formBuscarCliente").addEventListener("submit", e => {
  e.preventDefault();
  intentar(() => cargarClientes($("buscarDni").value.trim()));
});
$("btnVerTodosClientes").addEventListener("click", () => {
  $("buscarDni").value = "";
  intentar(() => cargarClientes());
});

$("tablaClientes").addEventListener("click", e => {
  const boton = e.target.closest("button[data-accion]");
  if (!boton) return;
  const id = Number(boton.dataset.id);
  const c = estado.clientes.find(x => x.id === id);
  if (boton.dataset.accion === "ver") {
    $("fClienteAlquiler").dataset.deseado = id;
    $("fEstadoAlquiler").value = "";
    cambiarPestana("alquileres");
  }
  if (boton.dataset.accion === "editar") {
    const fila = boton.closest("tr");
    const siguiente = fila.nextElementSibling;
    if (siguiente && siguiente.classList.contains("detalle")) { siguiente.remove(); return; }
    fila.after(el("tr", { clase: "detalle" }, el("td", { colspan: 7 },
      el("form", { clase: "fila", datos: { accion: "editar", id } },
        el("label", {}, "Teléfono", el("input", { name: "telefono", value: c.telefono, required: true })),
        el("label", {}, "Email", el("input", { name: "email", type: "email", value: c.email, required: true })),
        el("button", { clase: "primario", type: "submit" }, "Guardar cambios")))));
  }
});

$("tablaClientes").addEventListener("submit", e => {
  const formulario = e.target.closest("form[data-accion='editar']");
  if (!formulario) return;
  e.preventDefault();
  intentar(async () => {
    const c = await api.modificarCliente(Number(formulario.dataset.id), datosDe(formulario));
    mostrar(`Datos de ${c.nombre} actualizados.`);
    await cargarClientes();
  });
});

/* ------------------------------------------------ 4d. MIS ALQUILERES */
async function cargarHistorial() {
  const lista = (await api.listarAlquileres()).sort((a, b) => b.id - a.id);
  const pagado = lista.reduce((suma, a) => suma + a.importePagado, 0);
  const activos = lista.filter(a => a.estado === "ACTIVO").length;
  $("resumenHistorial").hidden = !lista.length;
  $("resumenHistorial").replaceChildren(
    cifra("llave", lista.length, lista.length === 1 ? "alquiler en total" : "alquileres en total"),
    cifra("coche", activos, activos === 1 ? "coche contigo ahora" : "coches contigo ahora"),
    cifra("rayo", euros(pagado), "pagado en total"));
  const tbody = $("tablaHistorial").tBodies[0];
  if (!lista.length) {
    return vacio(tbody, 8, "Todavía no has alquilado ningún vehículo. Pásate por cualquier sucursal: " +
                           "en la pestaña «Vehículos» puedes ver los que están libres.");
  }
  tbody.replaceChildren(...lista.map(a => el("tr", {},
    el("td", {}, a.id),
    el("td", {}, matricula(a.vehiculo.matricula, "pequena"), " ", `${a.vehiculo.marca} ${a.vehiculo.modelo}`),
    el("td", {}, fecha(a.fechaInicio)), el("td", {}, fecha(a.fechaFin)),
    el("td", {}, fecha(a.fechaDevolucionReal)),
    el("td", {}, etiquetaEstado(a.estado),
      diasRetraso(a) ? el("small", { clase: "retraso" }, `Con ${diasRetraso(a)} ${diasRetraso(a) === 1 ? "día" : "días"} de retraso`) : null),
    el("td", { clase: "num" }, a.recargo > 0 ? euros(a.recargo) : "—"),
    el("td", { clase: "num" }, euros(a.costeTotal)))));
}

/* ------------------------------------------------------ 4e. SUCURSALES */
async function cargarSucursales() {
  [estado.sucursales, estado.vehiculos] = await Promise.all([api.listarSucursales(), api.listarVehiculos()]);
  const tbody = $("tablaSucursales").tBodies[0];
  if (!estado.sucursales.length) return vacio(tbody, 6, "No hay sucursales.");
  tbody.replaceChildren(...estado.sucursales.map(s => {
    const libres = estado.vehiculos.filter(v => v.sucursalId === s.id && v.estado === "DISPONIBLE").length;
    return el("tr", {},
      el("td", {}, s.id), el("td", {}, s.nombre), el("td", {}, s.direccion),
      el("td", { clase: "num" }, s.numeroVehiculos), el("td", { clase: "num" }, libres),
      el("td", { clase: "acciones-tabla" },
        el("button", { clase: "enlace", datos: { accion: "ver", id: s.id } }, "Ver sus vehículos"),
        puede("ADMINISTRADOR") && s.numeroVehiculos === 0
          ? el("button", { clase: "peligro", datos: { accion: "eliminar", id: s.id } }, "Eliminar")
          : null));
  }));
}

$("tablaSucursales").addEventListener("click", e => {
  const boton = e.target.closest("button[data-accion]");
  if (!boton) return;
  const id = Number(boton.dataset.id);
  if (boton.dataset.accion === "ver") {
    $("fSucursalVehiculo").dataset.deseado = id;
    estado.filtroEstado = "";
    estado.busqueda = "";
    $("buscarVehiculo").value = "";
    cambiarPestana("vehiculos");
  }
  if (boton.dataset.accion === "eliminar") {
    if (!confirm(`¿Eliminar la sucursal «${nombreSucursal(id)}»?`)) return;
    intentar(async () => {
      await api.eliminarSucursal(id);
      mostrar("Sucursal eliminada.");
      await cargarSucursales();
    });
  }
});

$("formSucursal").addEventListener("submit", e => {
  e.preventDefault();
  intentar(async () => {
    const s = await api.crearSucursal(datosDe(e.target));
    mostrar(`Sucursal «${s.nombre}» creada. Ya puedes asignarle vehículos.`);
    e.target.reset();
    await cargarSucursales();
  });
});

/* ------------------------------------------------------- 4f. EMPLEADOS */
async function cargarEmpleados() {
  const lista = await api.listarEmpleados();
  $("tablaEmpleados").tBodies[0].replaceChildren(...lista.map(u => el("tr", {},
    el("td", {}, u.id), el("td", {}, u.nombre), el("td", {}, u.email),
    el("td", {}, u.numeroEmpleado), el("td", {}, NOMBRE_ROL[u.rol] || u.rol))));
}

$("formEmpleado").addEventListener("submit", e => {
  e.preventDefault();
  intentar(async () => {
    const u = await api.crearEmpleado(datosDe(e.target));
    mostrar(`${NOMBRE_ROL[u.rol]} dado de alta: ${u.nombre}. Ya puede entrar con su email.`);
    e.target.reset();
    await cargarEmpleados();
  });
});

/* ------------------------------------------------- 4g. ESTADO DEL SISTEMA */
const SERVICIOS = [
  ["gateway", "API Gateway", "Punto de entrada: reparte cada petición al servicio que toca"],
  ["auth", "Autenticación", "Inicio de sesión y tokens JWT"],
  ["clientes", "Clientes", "Registro y consulta de clientes"],
  ["flota", "Flota", "Vehículos y sucursales"],
  ["alquileres", "Alquileres", "Alquileres, devoluciones y pagos"],
  ["pasarela_pago", "Pasarela de pago", "Cobros (sistema externo simulado)"],
];

async function cargarSistema() {
  let estados;
  try {
    estados = { gateway: "ok", ...(await api.estadoServicios()) };
  } catch (e) {
    estados = { gateway: "caido" };
  }
  $("listaServicios").replaceChildren(...SERVICIOS.map(([clave, nombre, descripcion]) => {
    const ok = estados[clave] === "ok";
    return el("li", { clase: ok ? "ok" : "caido" },
      el("strong", {}, nombre), el("span", {}, descripcion),
      el("span", { clase: "estado-servicio" }, ok ? "Funcionando" : "Sin respuesta"));
  }));
  $("enlaceApi").textContent = $("enlaceApi").href = BASE_URL;
  $("enlaceDocs").textContent = $("enlaceDocs").href = BASE_URL + "/docs";
}

$("btnComprobar").addEventListener("click", () => intentar(cargarSistema));

/* ------------------------------------------------------------ arranque */
(async function arrancar() {
  document.querySelectorAll("[data-empresa]").forEach(n => (n.textContent = EMPRESA.nombre));
  document.querySelectorAll("[data-lema]").forEach(n => (n.textContent = EMPRESA.lema));
  document.title = `${EMPRESA.nombre} · ${EMPRESA.lema}`;
  $("baseUrl").value = BASE_URL;
  if (!sesion.activa()) return mostrarInicio();
  try {
    estado.usuario = await api.yo();
    iniciarApp();
  } catch (e) {
    sesion.cerrar();
    mostrarLogin(e.estado === 401 ? "Tu sesión ha caducado. Vuelve a entrar." : e.message);
  }
})();

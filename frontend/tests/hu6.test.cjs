const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const frontend = path.resolve(__dirname, '..');
const CURSO = 'python-intro';

function cargar(contexto, archivos) {
  for (const archivo of archivos) {
    vm.runInContext(fs.readFileSync(path.join(frontend, 'js', 'hu6', archivo), 'utf8'), contexto);
  }
}

function demo() {
  const contexto = vm.createContext({ structuredClone });
  cargar(contexto, ['datos-demo.js', 'servicio.js']);
  return contexto.HU6Servicio.crearDemo();
}

// Respuesta del backend con el formato de backend/app/progreso.py.
function progresoBackend(completados, equipados = []) {
  const titulos = ['Primeros pasos', 'Control de flujo', 'Estructuras de datos', 'Funciones y ficheros'];
  const objetos = [['botas', 'Botas de montaña'], ['camiseta', 'Camiseta técnica'], ['gorro', 'Gorro'], ['mochila', 'Mochila']];
  return {
    curso_id: CURSO,
    modulos: titulos.map((titulo, i) => ({
      id: i + 1, titulo, saltado: false, videos_completados: i < completados ? 3 : 0, videos_total: 3,
      estado: i < completados ? 'completado' : i === completados ? 'actual' : 'bloqueado',
    })),
    modulo_actual: completados < 4 ? completados + 1 : null,
    objetos: objetos.map(([id, nombre], i) => ({
      id, nombre, modulo: i + 1, desbloqueado: i < completados, equipado: i < completados && equipados.includes(id),
    })),
    insignia: completados === 4,
  };
}

// Servicio real con un api() falso que responde lo que diga `respuestas[ruta]`.
function servicioReal(respuestas) {
  const llamadas = [];
  const contexto = vm.createContext({
    api: async (ruta, opciones = {}) => {
      llamadas.push([ruta, opciones.metodo || 'GET', opciones.datos]);
      const r = respuestas[ruta];
      return typeof r === 'function' ? r(opciones) : r;
    },
  });
  cargar(contexto, ['datos-demo.js', 'servicio.js']);
  return { servicio: contexto.HU6Servicio.crearReal(), llamadas };
}

function almacenFalso(inicial = {}) {
  const datos = { ...inicial };
  return { getItem: k => (k in datos ? datos[k] : null), setItem: (k, v) => { datos[k] = String(v); }, datos };
}

function controlador({ servicio, almacen = almacenFalso(), movimientoReducido = false, tiempos = [] } = {}) {
  const pasos = [];
  const location = { href: '/montana.html' };
  const contexto = vm.createContext({
    structuredClone,
    location,
    matchMedia: () => ({ matches: movimientoReducido }),
    requestAnimationFrame: callback => {
      const tiempo = tiempos.shift();
      if (tiempo === undefined) throw new Error('La animación superó los pasos previstos');
      pasos.push(tiempo);
      callback(tiempo);
    },
  });
  cargar(contexto, ['datos-demo.js', 'servicio.js', 'montana.js']);
  const pantalla = contexto.pantallaMontana({ servicio: servicio || contexto.HU6Servicio.crearDemo(), almacen });
  return { pantalla, pasos, camino: contexto.HU6Camino, location, almacen };
}

const CLAVE = `hu6:ultimo-progreso:${CURSO}`;
const ok = datos => ({ ok: true, status: 200, datos });

// ---------- Servicio real (contrato del backend) ----------

test('el servicio real lee el progreso de /cursos/python-intro/progreso', async () => {
  const { servicio, llamadas } = servicioReal({ [`/cursos/${CURSO}/progreso`]: ok(progresoBackend(1)) });
  const progreso = await servicio.leerProgreso(CURSO);
  assert.equal(progreso.modulos[0].estado, 'completado');
  assert.deepEqual(llamadas, [[`/cursos/${CURSO}/progreso`, 'GET', undefined]]);
});

test('el servicio real equipa con POST /personaje/equipar y vuelve a leer el progreso', async () => {
  const { servicio, llamadas } = servicioReal({
    '/personaje/equipar': ok({ objeto: 'botas', equipado: true, equipados: ['botas'] }),
    [`/cursos/${CURSO}/progreso`]: ok(progresoBackend(1, ['botas'])),
  });
  const r = await servicio.equipar('botas', true, CURSO);
  assert.equal(r.ok, true);
  assert.equal(r.nuevo.objetos[0].equipado, true);
  assert.deepEqual(llamadas.map(l => l.slice(0, 2)), [['/personaje/equipar', 'POST'], [`/cursos/${CURSO}/progreso`, 'GET']]);
  assert.deepEqual(JSON.parse(JSON.stringify(llamadas[0][2])), { objeto: 'botas', equipado: true });
});

test('el servicio real devuelve el estado y el mensaje de los errores', async () => {
  const { servicio } = servicioReal({
    [`/cursos/${CURSO}/progreso`]: { ok: false, status: 401, datos: null, error: 'Inicia sesión para continuar' },
    '/personaje/equipar': { ok: false, status: 409, datos: null, error: 'Completa el módulo 3 para desbloquear este objeto' },
  });
  const lectura = await servicio.leerProgreso(CURSO);
  assert.equal(lectura.ok, false);
  assert.equal(lectura.status, 401);
  const r = await servicio.equipar('gorro', true, CURSO);
  assert.equal(r.status, 409);
  assert.equal(r.error, 'Completa el módulo 3 para desbloquear este objeto');
});

// ---------- Pantalla con el backend ----------

test('la pantalla pide el curso python-intro y coloca al montañista en el módulo actual', async () => {
  const { servicio, llamadas } = servicioReal({ [`/cursos/${CURSO}/progreso`]: ok(progresoBackend(0)) });
  const { pantalla } = controlador({ servicio });
  await pantalla.iniciar();
  assert.equal(llamadas[0][0], `/cursos/${CURSO}/progreso`);
  assert.equal(pantalla.actual.id, 1);
  assert.deepEqual({ ...pantalla.pos }, { x: 90, y: 560 });
  assert.equal(pantalla.hoja, null);
  assert.equal(pantalla.error, '');
});

test('sin sesión (401) lleva al login', async () => {
  const { servicio } = servicioReal({ [`/cursos/${CURSO}/progreso`]: { ok: false, status: 401, error: 'x' } });
  const { pantalla, location } = controlador({ servicio });
  await pantalla.iniciar();
  assert.equal(location.href, '/login.html');
});

test('otros errores al cargar muestran un error genérico', async () => {
  const { servicio } = servicioReal({ [`/cursos/${CURSO}/progreso`]: { ok: false, status: 500, error: 'Detalle interno' } });
  const { pantalla, location } = controlador({ servicio });
  await pantalla.iniciar();
  assert.equal(pantalla.error, 'No se pudo mostrar la montaña. Inténtalo de nuevo.');
  assert.equal(location.href, '/montana.html');
});

test('al equipar: 409 muestra el mensaje del backend, 401 lleva al login y el resto da un error genérico', async () => {
  const casos = [
    [{ ok: false, status: 409, error: 'Completa el módulo 1 para desbloquear este objeto' }, 'Completa el módulo 1 para desbloquear este objeto', '/montana.html'],
    [{ ok: false, status: 500, error: 'Detalle interno' }, 'Ha ocurrido un error. Inténtalo de nuevo.', '/montana.html'],
    [{ ok: false, status: 401, error: 'x' }, '', '/login.html'],
  ];
  for (const [respuesta, aviso, destino] of casos) {
    const { servicio } = servicioReal({
      [`/cursos/${CURSO}/progreso`]: ok(progresoBackend(1)),
      '/personaje/equipar': respuesta,
    });
    const { pantalla, location } = controlador({ servicio });
    await pantalla.iniciar();
    await pantalla.alternarObjeto('botas', true);
    assert.equal(pantalla.aviso, aviso);
    assert.equal(location.href, destino);
    assert.equal(pantalla.guardando, '');
  }
});

test('equipar con éxito actualiza el montañista con lo que devuelve el servidor', async () => {
  let equipados = [];
  const { servicio } = servicioReal({
    [`/cursos/${CURSO}/progreso`]: () => ok(progresoBackend(1, equipados)),
    '/personaje/equipar': () => { equipados = ['botas']; return ok({ objeto: 'botas', equipado: true, equipados }); },
  });
  const { pantalla } = controlador({ servicio });
  await pantalla.iniciar();
  assert.equal(pantalla.equipado('botas'), false);
  await pantalla.alternarObjeto('botas', true);
  assert.equal(pantalla.equipado('botas'), true);
  assert.equal(pantalla.aviso, '');
});

// ---------- Subida al volver a la montaña ----------

test('primera visita: no hay animación ni hoja, y se guarda el progreso visto', async () => {
  const { pantalla, pasos, almacen } = controlador({ tiempos: [] });
  await pantalla.iniciar();
  assert.deepEqual(pasos, []);
  assert.equal(pantalla.hoja, null);
  assert.ok(almacen.datos[CLAVE]);
});

test('si el progreso ha avanzado desde la última visita, sube con animación y muestra la recompensa', async () => {
  const almacen = almacenFalso({ [CLAVE]: JSON.stringify(progresoBackend(0)) });
  const { servicio } = servicioReal({ [`/cursos/${CURSO}/progreso`]: ok(progresoBackend(1)) });
  const { pantalla, pasos } = controlador({ servicio, almacen, tiempos: [0, 450, 900] });
  await pantalla.iniciar();
  assert.deepEqual(pasos, [0, 450, 900]);
  assert.deepEqual({ ...pantalla.pos }, { x: 250, y: 450 });
  assert.equal(pantalla.caminoRecorrido, 'M180 625 L90 560 L250 450');
  assert.equal(pantalla.hoja.id, 'botas');
  assert.equal(pantalla.hoja.nombre, 'Botas de montaña');
  assert.equal(pantalla.moviendo, false);
  // Al volver otra vez sin cambios, ya no se repite
  const otra = controlador({ servicio, almacen, tiempos: [] });
  await otra.pantalla.iniciar();
  assert.equal(otra.pantalla.hoja, null);
});

test('si avanza varias paradas de golpe, sube una a una y enseña el último objeto', async () => {
  const almacen = almacenFalso({ [CLAVE]: JSON.stringify(progresoBackend(1)) });
  const { servicio } = servicioReal({ [`/cursos/${CURSO}/progreso`]: ok(progresoBackend(3)) });
  const { pantalla, pasos } = controlador({ servicio, almacen, tiempos: [0, 900, 1000, 1900] });
  await pantalla.iniciar();
  assert.deepEqual(pasos, [0, 900, 1000, 1900]);
  assert.equal(pantalla.actual.id, 4);
  assert.equal(pantalla.hoja.id, 'gorro');
});

test('al llegar a la cima se muestra la insignia con la mochila', async () => {
  const almacen = almacenFalso({ [CLAVE]: JSON.stringify(progresoBackend(3)) });
  const { servicio } = servicioReal({ [`/cursos/${CURSO}/progreso`]: ok(progresoBackend(4)) });
  const { pantalla } = controlador({ servicio, almacen, movimientoReducido: true });
  await pantalla.iniciar();
  assert.deepEqual({ ...pantalla.pos }, { x: 180, y: 105 });
  assert.equal(pantalla.hoja.id, 'mochila');
  assert.equal(pantalla.hoja.insignia, true);
});

test('un módulo opcional saltado avanza sin hoja de recompensa', async () => {
  const almacen = almacenFalso({ [CLAVE]: JSON.stringify(progresoBackend(0)) });
  const nuevo = progresoBackend(1);
  nuevo.modulos[0].saltado = true;
  nuevo.objetos[0].desbloqueado = false;
  const { servicio } = servicioReal({ [`/cursos/${CURSO}/progreso`]: ok(nuevo) });
  const { pantalla } = controlador({ servicio, almacen, movimientoReducido: true });
  await pantalla.iniciar();
  assert.equal(pantalla.hoja, null);
  assert.equal(pantalla.aviso, 'Módulo opcional saltado. Avanzas sin desbloquear su objeto.');
});

test('con movimiento reducido sube sin pedir fotogramas', async () => {
  const almacen = almacenFalso({ [CLAVE]: JSON.stringify(progresoBackend(0)) });
  const { servicio } = servicioReal({ [`/cursos/${CURSO}/progreso`]: ok(progresoBackend(2)) });
  const { pantalla, pasos } = controlador({ servicio, almacen, movimientoReducido: true });
  await pantalla.iniciar();
  assert.equal(pantalla.movimientoReducido, true);
  assert.equal(pantalla.completados, 2);
  assert.deepEqual(pasos, []);
});

test('un progreso guardado menor o ilegible no provoca animación', async () => {
  for (const guardado of [JSON.stringify(progresoBackend(3)), '{no es json']) {
    const almacen = almacenFalso({ [CLAVE]: guardado });
    const { servicio } = servicioReal({ [`/cursos/${CURSO}/progreso`]: ok(progresoBackend(1)) });
    const { pantalla, pasos } = controlador({ servicio, almacen, tiempos: [] });
    await pantalla.iniciar();
    assert.deepEqual(pasos, []);
    assert.equal(pantalla.hoja, null);
    assert.equal(pantalla.actual.id, 2);
  }
});

// ---------- Modo real y modo demo según la URL (?demo=1) ----------

// Pantalla creada como en el navegador: sin servicio inyectado, eligiéndolo por la URL.
function pantallaPorUrl(search, { tiempos = [], movimientoReducido = false } = {}) {
  const llamadas = [];
  const pasos = [];
  const almacen = almacenFalso();
  const escrituras = [];
  const setItem = almacen.setItem;
  almacen.setItem = (k, v) => { escrituras.push(k); setItem(k, v); };
  const contexto = vm.createContext({
    structuredClone,
    URLSearchParams,
    location: { href: `/montana.html${search}`, search },
    localStorage: almacen,
    matchMedia: () => ({ matches: movimientoReducido }),
    requestAnimationFrame: callback => {
      const tiempo = tiempos.shift();
      if (tiempo === undefined) throw new Error('La animación superó los pasos previstos');
      pasos.push(tiempo);
      callback(tiempo);
    },
    api: async (ruta, opciones = {}) => {
      llamadas.push([ruta, opciones.metodo || 'GET']);
      return ruta === '/personaje/equipar' ? ok({ objeto: 'botas', equipado: true, equipados: ['botas'] }) : ok(progresoBackend(1));
    },
  });
  cargar(contexto, ['datos-demo.js', 'servicio.js', 'montana.js']);
  return { pantalla: contexto.pantallaMontana(), llamadas, escrituras, pasos, camino: contexto.HU6Camino };
}

test('sin ?demo=1 usa el backend real y no activa la demo', async () => {
  for (const search of ['', '?demo=0', '?otro=1']) {
    const { pantalla, llamadas, escrituras } = pantallaPorUrl(search);
    assert.equal(pantalla.demo, false);
    await pantalla.iniciar();
    assert.deepEqual(llamadas, [[`/cursos/${CURSO}/progreso`, 'GET']]);
    assert.deepEqual(escrituras, [CLAVE]);
    // Los controles de la demo no hacen nada fuera del modo demo
    await pantalla.simularCompletar();
    assert.equal(pantalla.completados, 1);
  }
});

test('con ?demo=1 usa la demo en memoria y no hace peticiones a la API ni escribe en localStorage', async () => {
  const { pantalla, llamadas, escrituras } = pantallaPorUrl('?demo=1', { movimientoReducido: true });
  assert.equal(pantalla.demo, true);
  await pantalla.iniciar();
  assert.equal(pantalla.actual.id, 2); // escenario inicial de David: "En camino · 1 de 4"
  await pantalla.simularCompletar();
  await pantalla.alternarObjeto('camiseta', true);
  pantalla.escenario = 'cima';
  await pantalla.cambiarEscenario();
  assert.equal(pantalla.progreso.insignia, true);
  assert.deepEqual(llamadas, []);
  assert.deepEqual(escrituras, []);
});

test('demo: el camino y la posición avanzan desde el módulo actual hacia la siguiente parada', async () => {
  const { pantalla, pasos, camino } = pantallaPorUrl('?demo=1', { tiempos: [0, 450, 900] });
  await pantalla.iniciar();
  assert.equal(pantalla.pos.x, 250);
  assert.equal(pantalla.pos.y, 450);
  assert.equal(pantalla.caminoRecorrido, 'M180 625 L90 560 L250 450');
  await pantalla.simularCompletar();
  assert.deepEqual(pasos, [0, 450, 900]);
  assert.equal(pantalla.pos.x, 160);
  assert.equal(pantalla.pos.y, 340);
  assert.equal(pantalla.caminoRecorrido, 'M180 625 L90 560 L250 450 L160 340');
  assert.equal(pantalla.hoja.nombre, 'Camiseta técnica');
  assert.equal(camino.posicionDe(pantalla.progreso).x, 160);
});

test('demo: con movimiento reducido el progreso cambia sin pedir fotogramas', async () => {
  const { pantalla, pasos } = pantallaPorUrl('?demo=1', { movimientoReducido: true });
  await pantalla.iniciar();
  await pantalla.simularCompletar();
  assert.equal(pantalla.completados, 2);
  assert.deepEqual(pasos, []);
});

test('la caja "Modo demostración" de David solo se pinta con ?demo=1', () => {
  const html = fs.readFileSync(path.join(frontend, 'montana.html'), 'utf8');
  const caja = html.match(/<template x-if="demo">\s*<section class="hu6-demo"[\s\S]*?<\/section>\s*<\/template>/);
  assert.ok(caja, 'la caja de demo debe estar dentro de <template x-if="demo">');
  for (const texto of ['Modo demostración', 'id="hu6-scenario"', 'Simular módulo completado', 'Simular salto de módulo opcional']) {
    assert.ok(caja[0].includes(texto), texto);
  }
  // Fuera de esa plantilla no hay ningún control de la demo
  const resto = html.replace(caja[0], '');
  assert.doesNotMatch(resto, /hu6-demo|simularCompletar|cambiarEscenario|Modo demostración/);
});

test('el itinerario enlaza a "Ver mi montaña"', () => {
  const html = fs.readFileSync(path.join(frontend, 'itinerario.html'), 'utf8');
  assert.match(html, /<a href="\/montana\.html"[^>]*>Ver mi montaña<\/a>/);
  assert.doesNotMatch(html, /Ver montaña de progreso \(demo\)/);
});

// ---------- Demo en memoria (solo para tests) ----------

test('los escenarios de la demo muestran cuatro paradas y el primer módulo pendiente como actual', async () => {
  const servicio = demo();
  for (const escenario of ['inicio', 'avance', 'opcional', 'salto', 'cima']) {
    servicio.elegirEscenario(escenario);
    const progreso = await servicio.leerProgreso(CURSO);
    assert.equal(progreso.modulos.length, 4);
    assert.equal(progreso.objetos.length, 4);
    const actual = progreso.modulos.findIndex(modulo => modulo.estado === 'actual');
    const completados = progreso.modulos.filter(modulo => modulo.estado === 'completado').length;
    assert.equal(actual, completados === 4 ? -1 : completados);
    assert.equal(progreso.insignia, completados === 4);
  }
});

test('demo: completar un módulo desbloquea su objeto, y equipar solo admite objetos ganados', async () => {
  const servicio = demo();
  servicio.elegirEscenario('inicio');
  assert.equal((await servicio.equipar('botas', true)).ok, false);
  const cambio = await servicio.completarActual();
  assert.equal(cambio.recompensa.id, 'botas');
  assert.equal(cambio.nuevo.modulos[0].estado, 'completado');
  assert.equal(cambio.nuevo.modulos[1].estado, 'actual');
  assert.equal(cambio.nuevo.objetos[0].desbloqueado, true);
  assert.equal((await servicio.equipar('botas', true)).ok, true);
  assert.equal((await servicio.leerProgreso(CURSO)).objetos[0].equipado, true);
  assert.equal((await servicio.equipar('botas', false)).ok, true);
  assert.equal((await servicio.leerProgreso(CURSO)).objetos[0].equipado, false);
});

test('demo: saltar un módulo opcional avanza sin conceder su recompensa', async () => {
  const servicio = demo();
  servicio.elegirEscenario('opcional');
  const cambio = await servicio.completarActual({ saltar: true });
  assert.equal(cambio.recompensa, null);
  assert.equal(cambio.nuevo.modulos[0].estado, 'completado');
  assert.equal(cambio.nuevo.objetos[0].desbloqueado, false);
  assert.equal((await servicio.equipar('botas', true)).ok, false);
});

test('demo: la cima desbloquea la mochila y la insignia', async () => {
  const servicio = demo();
  servicio.elegirEscenario('antes_cima');
  const cambio = await servicio.completarActual();
  assert.equal(cambio.recompensa.id, 'mochila');
  assert.equal(cambio.nuevo.insignia, true);
  assert.equal(cambio.nuevo.modulos.every(modulo => modulo.estado === 'completado'), true);
});

test('demo: los cambios no persisten al crear un servicio nuevo', async () => {
  const primero = demo();
  primero.elegirEscenario('inicio');
  await primero.completarActual();
  const segundo = demo();
  segundo.elegirEscenario('inicio');
  assert.equal((await segundo.leerProgreso(CURSO)).modulos[0].estado, 'actual');
});

// ---------- HTML ----------

test('la interfaz conserva cuatro paradas SVG y reduce sus animaciones cuando se solicita', () => {
  const html = fs.readFileSync(path.join(frontend, 'montana.html'), 'utf8');
  const css = fs.readFileSync(path.join(frontend, 'css', 'montana.css'), 'utf8');
  assert.equal((html.match(/class="hu6-node"/g) || []).length, 4);
  assert.equal((html.match(/r="26" fill="transparent" class="hu6-hit"/g) || []).length, 4);
  assert.match(css, /prefers-reduced-motion:\s*reduce/);
});

test('la pantalla carga api.js antes del servicio', () => {
  const html = fs.readFileSync(path.join(frontend, 'montana.html'), 'utf8');
  assert.match(html, /<script src="\/js\/api\.js"><\/script>[\s\S]*<script src="\/js\/hu6\/servicio\.js">/);
});

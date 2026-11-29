const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const frontend = path.resolve(__dirname, '..');

function entorno() {
  const llamadas = [];
  const contexto = vm.createContext({
    api: async (ruta, opciones = {}) => {
      llamadas.push([ruta, opciones.metodo || 'GET']);
      return { ok: true, status: 200, datos: {} };
    },
  });
  vm.runInContext(fs.readFileSync(path.join(frontend, 'js/hu2/servicio.js'), 'utf8'), contexto);
  return { servicio: contexto.HU2Servicio, llamadas };
}

test('la capa de HU2 utiliza solo los contratos del backend', async () => {
  const { servicio, llamadas } = entorno();
  await servicio.perfil();
  await servicio.cursos();
  await servicio.inscribir('python');
  await servicio.itinerario('python');
  assert.deepEqual(llamadas, [
    ['/perfil', 'GET'], ['/cursos', 'GET'],
    ['/cursos/python/inscripciones', 'POST'], ['/cursos/python/itinerario', 'GET'],
  ]);
});

function pantallaCursosParaSalida(respuesta) {
  const llamadas = [];
  const ubicacion = { href: '/cursos.html' };
  const contexto = vm.createContext({
    location: ubicacion,
    api: async (ruta, opciones) => {
      llamadas.push([ruta, opciones.metodo]);
      return respuesta;
    },
    HU2Servicio: {},
  });
  const html = fs.readFileSync(path.join(frontend, 'cursos.html'), 'utf8');
  const codigo = html.match(/<script>\s*(function pantallaCursos\(\)[\s\S]*?)<\/script>/)?.[1];
  assert.ok(codigo, 'la pantalla conserva su controlador');
  vm.runInContext(codigo, contexto);
  return { pantalla: contexto.pantallaCursos(), llamadas, ubicacion };
}

test('cerrar sesión en cursos espera al servidor antes de navegar', async () => {
  const { pantalla, llamadas, ubicacion } = pantallaCursosParaSalida({ ok: true, status: 204 });
  await pantalla.salir();
  assert.deepEqual(llamadas, [['/auth/logout', 'POST']]);
  assert.equal(ubicacion.href, '/login.html');
});

test('un error al cerrar sesión mantiene la pantalla y muestra el error', async () => {
  const { pantalla, llamadas, ubicacion } = pantallaCursosParaSalida({ ok: false, error: 'Sin conexión' });
  await pantalla.salir();
  assert.deepEqual(llamadas, [['/auth/logout', 'POST']]);
  assert.equal(ubicacion.href, '/cursos.html');
  assert.equal(pantalla.errorSalida, 'Sin conexión');
});

test('cursos refresca la lista tras la inscripción confirmada por el backend', async () => {
  let inscrito = false;
  const contexto = vm.createContext({
    location: { href: '/cursos.html' },
    HU2Servicio: {
      perfil: async () => ({ ok: true, status: 200 }),
      cursos: async () => ({ ok: true, datos: inscrito
        ? { inscritos: [{ id: 'python', progreso: 0 }], disponibles: [] }
        : { inscritos: [], disponibles: [{ id: 'python' }] } }),
      inscribir: async () => { inscrito = true; return { ok: true, status: 201 }; },
    },
  });
  const html = fs.readFileSync(path.join(frontend, 'cursos.html'), 'utf8');
  vm.runInContext(html.match(/<script>\s*(function pantallaCursos\(\)[\s\S]*?)<\/script>/)[1], contexto);
  const pantalla = contexto.pantallaCursos();
  await pantalla.iniciar();
  assert.equal(pantalla.cursos.disponibles.length, 1);
  await pantalla.inscribir('python');
  assert.equal(pantalla.cursos.inscritos.length, 1);
  assert.equal(pantalla.cursos.disponibles.length, 0);
});

test('itinerario muestra las sesiones recibidas de la API', async () => {
  const sesiones = [{ dia: 1, modulos: [{ id: 1, titulo: 'Primeros pasos', tipo: 'recomendado', motivo: 'Fundamentos' }] }];
  const contexto = vm.createContext({
    location: { href: '/itinerario.html' },
    HU2Servicio: {
      perfil: async () => ({ ok: true, status: 200 }),
      cursos: async () => ({ ok: true, datos: { inscritos: [{ id: 'python' }] } }),
      itinerario: async () => ({ ok: true, datos: { curso_id: 'python', sesiones } }),
    },
  });
  const html = fs.readFileSync(path.join(frontend, 'itinerario.html'), 'utf8');
  vm.runInContext(html.match(/<script>\s*(function pantallaItinerario\(\)[\s\S]*?)<\/script>/)[1], contexto);
  const pantalla = contexto.pantallaItinerario();
  await pantalla.iniciar();
  assert.equal(pantalla.sesiones, sesiones);
  assert.equal(pantalla.cargando, false);
});

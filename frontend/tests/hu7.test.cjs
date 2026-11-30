const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function repaso({ enLinea = true, respuestaApi } = {}) {
  const almacen = {};
  const llamadas = [];
  const contexto = vm.createContext({
    navigator: { onLine: enLinea },
    localStorage: { getItem: k => almacen[k] ?? null, setItem: (k, v) => { almacen[k] = String(v); } },
    location: { href: '/repaso.html' },
    addEventListener: () => {},
    api: async (ruta, opciones = {}) => { llamadas.push([ruta, opciones.metodo || 'GET']); return respuestaApi ? respuestaApi(ruta) : { ok: true, status: 200, datos: {} }; },
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'js', 'repaso.js'), 'utf8'), contexto);
  return { pantalla: contexto.pantallaRepaso(), almacen, llamadas };
}

const tarjeta = (n) => ({ concepto: `c${n}`, pregunta: '¿?', respuesta: 'r', explicacion: 'e', video_id: 'v01', video: 'Intro' });

test('sin conexión las respuestas se guardan en el dispositivo y no se pierden', () => {
  const { pantalla, almacen, llamadas } = repaso({ enLinea: false });
  pantalla.mazo = [tarjeta(1), tarjeta(2)];
  pantalla.nuevaSesion();
  pantalla.responder(true);
  assert.equal(JSON.parse(almacen['repaso-pendientes']).length, 1);
  assert.equal(llamadas.length, 0);
});

test('al volver la conexión se envían por lotes como eventos tarjeta', async () => {
  const { pantalla, almacen, llamadas } = repaso();
  almacen['repaso-pendientes'] = JSON.stringify([{ tipo: 'tarjeta', video_id: 'v01', valor: 1 }]);
  await pantalla.enviarPendientes();
  assert.deepEqual(JSON.parse(JSON.stringify(llamadas)), [['/ia/eventos', 'POST']]);
  assert.equal(JSON.parse(almacen['repaso-pendientes']).length, 0);
});

test('una tarjeta que no sabías vuelve una vez al final de la ronda', () => {
  const { pantalla } = repaso({ enLinea: false });
  pantalla.mazo = [tarjeta(1)];
  pantalla.nuevaSesion();
  pantalla.responder(false);
  assert.equal(pantalla.actual.concepto, 'c1');
  pantalla.responder(false);
  assert.equal(pantalla.actual, null);
  assert.equal(pantalla.terminado, true);
});

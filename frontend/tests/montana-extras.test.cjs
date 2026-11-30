// Mejoras de la montaña sobre la pantalla de la HU6: siguiente paso único, avance dentro de la
// parada actual, aviso de racha visible en el móvil y celebración al subir.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const frontend = path.join(__dirname, '..');

function pantalla({ movimientoReducido = false, vibraciones = [] } = {}) {
  const contexto = vm.createContext({
    structuredClone, location: { href: '/montana.html', search: '' },
    matchMedia: () => ({ matches: movimientoReducido }),
    navigator: { vibrate: ms => vibraciones.push(ms) },
  });
  for (const f of ['js/hu6/datos-demo.js', 'js/hu6/servicio.js', 'js/hu6/montana.js']) {
    vm.runInContext(fs.readFileSync(path.join(frontend, f), 'utf8'), contexto);
  }
  const p = contexto.pantallaMontana({ demo: true });
  p.movimientoReducido = movimientoReducido;
  return p;
}

const videos = (hechos, total) => Array.from({ length: total }, (_, i) =>
  ({ id: `v0${i + 1}`, titulo: `Vídeo ${i + 1}`, minutos: 12, completado: i < hechos }));

test('el avance dentro de la parada actual sale de sus vídeos hechos', () => {
  const p = pantalla();
  p.videosActual = videos(3, 5);
  assert.equal(p.progresoParada, 0.6);
  assert.equal(p.textoParada, '3 de 5 vídeos');
  p.videosActual = [];
  assert.equal(p.progresoParada, 0);
});

test('el siguiente paso es el primer vídeo sin hacer, con su duración', () => {
  const p = pantalla();
  p.videosActual = videos(2, 4);
  assert.equal(p.siguientePaso.id, 'v03');
  assert.equal(p.textoSiguiente, 'Continuar · Vídeo 3 · 12 min');
  p.videosActual = videos(4, 4);
  assert.equal(p.siguientePaso, null);
});

test('si hoy no ha estudiado, el aviso de racha se ve como texto (no solo en title)', () => {
  const p = pantalla();
  p.actividad = { racha: 4, hoy: false, xp: 100, semana: [] };
  assert.equal(p.avisoRacha, 'Estudia hoy para no perder tu racha de 4 días');
  p.actividad = { racha: 0, hoy: false, xp: 0, semana: [] };
  assert.equal(p.avisoRacha, 'Estudia hoy y empieza tu racha');
  p.actividad = { racha: 4, hoy: true, xp: 100, semana: [] };
  assert.equal(p.avisoRacha, '');
  const html = fs.readFileSync(path.join(frontend, 'montana.html'), 'utf8');
  assert.match(html, /x-text="avisoRacha"/);
});

test('al subir se celebra con confeti y vibración, salvo con movimiento reducido', () => {
  const vib = [];
  const p = pantalla({ vibraciones: vib });
  assert.equal(p.celebrar(), true);
  assert.equal(p.confeti.length > 0, true);
  assert.deepEqual(vib, [40]);
  const quieta = pantalla({ movimientoReducido: true, vibraciones: vib });
  assert.equal(quieta.celebrar(), false);
  assert.equal(quieta.confeti.length, 0);
});

test('solo hay un botón principal para seguir estudiando en la cabecera', () => {
  const html = fs.readFileSync(path.join(frontend, 'montana.html'), 'utf8');
  assert.match(html, /x-text="textoSiguiente"/);
  // El del detalle solo aparece si la parada abierta no es la actual
  assert.match(html, /detalle\?\.id !== actual\?\.id/);
});

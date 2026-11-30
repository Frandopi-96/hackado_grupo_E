// Reto obligatorio por módulo (uno, el del último vídeo con reto) y test final del curso.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const frontend = path.join(__dirname, '..');
const plano = x => JSON.parse(JSON.stringify(x));

function cargar(archivos, extra = {}) {
  const contexto = vm.createContext({ URLSearchParams, structuredClone, location: { search: '?v=v03', href: '' }, navigator: {}, ...extra });
  for (const f of archivos) vm.runInContext(fs.readFileSync(path.join(frontend, f), 'utf8'), contexto);
  return contexto;
}

const modulo = { id: 1, videos: [{ id: 'v01', mini_reto: {} }, { id: 'v02', mini_reto: {} }, { id: 'v03', mini_reto: {} }, { id: 'v03b' }] };

test('el reto del módulo es el del último vídeo que tiene reto', () => {
  const { HU3Leccion } = cargar(['js/video.js']);
  assert.equal(HU3Leccion.videoReto(modulo), 'v03');
  assert.equal(HU3Leccion.videoReto({ id: 2, videos: [{ id: 'x' }] }), null);
});

test('el reto se corrige en la ruta del módulo, no en la del Examinador suelto', async () => {
  const llamadas = [];
  const contexto = cargar(['js/video.js'], {
    api: async (ruta, o = {}) => { llamadas.push([ruta, o.metodo, o.datos]); return { ok: true, datos: { ok: true, aprobado: true, nota: 8, modulo_completado: true } }; },
  });
  const p = contexto.pantallaVideo();
  p.curso = 'python-intro';
  p.v = { modulo_id: 1, mini_reto: true };
  p.respuestaReto = 'print("hola")';
  await p.corregirReto();
  assert.deepEqual(plano(llamadas), [['/cursos/python-intro/modulos/1/reto', 'POST', { respuesta: 'print("hola")' }]]);
  assert.equal(p.correccion.modulo_completado, true);
});

test('la pantalla del reto no tiene botón de saltar: es obligatorio para completar el módulo', () => {
  const html = fs.readFileSync(path.join(frontend, 'video.html'), 'utf8');
  assert.match(html, /RETO DEL MÓDULO/);
  assert.match(html, /obligatorio/i);
  assert.doesNotMatch(html, /Saltar el reto/i);
});

test('el test final corrige en el servidor y no recibe las respuestas al abrirlo', async () => {
  const llamadas = [];
  const preguntas = [{ enunciado: '¿1?', opciones: ['a', 'b'], video: 'Intro' }, { enunciado: '¿2?', opciones: ['a', 'b'], video: 'Bucles' }];
  const contexto = cargar(['js/test-final.js'], {
    api: async (ruta, o = {}) => {
      llamadas.push([ruta, o.metodo || 'GET', o.datos]);
      if (!o.metodo) return { ok: true, status: 200, datos: { preguntas, aciertos_para_aprobar: 2 } };
      return { ok: true, status: 200, datos: { aprobado: true, aciertos: 2, total: 2, aciertos_para_aprobar: 2, acertadas: [true, true] } };
    },
  });
  const t = contexto.pantallaTestFinal();
  await t.iniciar();
  assert.equal(t.preguntas.length, 2);
  t.elegir(0, 1); t.elegir(1, 0);
  assert.equal(t.completo, true);
  await t.enviar();
  assert.deepEqual(plano(llamadas), [['/cursos/python-intro/test-final', 'GET', null],
                                     ['/cursos/python-intro/test-final', 'POST', { respuestas: [1, 0] }]]);
  assert.equal(t.resultado.aprobado, true);
});

test('si el test final está bloqueado, se explica y se vuelve a la montaña', async () => {
  const contexto = cargar(['js/test-final.js'], {
    api: async () => ({ ok: false, status: 409, error: 'Completa todos los módulos para hacer el test final' }),
  });
  const t = contexto.pantallaTestFinal();
  await t.iniciar();
  assert.equal(t.bloqueado, 'Completa todos los módulos para hacer el test final');
});

test('en la montaña, con los vídeos hechos y el reto pendiente, el siguiente paso es el reto', () => {
  const contexto = cargar(['js/hu6/datos-demo.js', 'js/hu6/servicio.js', 'js/hu6/montana.js'], { matchMedia: () => ({ matches: true }) });
  const p = contexto.pantallaMontana({ demo: true });
  p.progreso = { modulos: [{ id: 1, estado: 'actual', reto_video_id: 'v03', reto_aprobado: false }], objetos: [], insignia: false,
                 test_final: { desbloqueado: false, aprobado: false } };
  p.videosActual = [{ id: 'v01', titulo: 'A', completado: true }, { id: 'v03', titulo: 'C', completado: true }];
  assert.equal(p.siguientePaso.id, 'v03');
  assert.equal(p.textoSiguiente, 'Hacer el reto del módulo 1');
  assert.equal(p.urlSiguiente, '/video.html?v=v03&reto=1');
});

test('con todos los módulos hechos, el siguiente paso es el test final', () => {
  const contexto = cargar(['js/hu6/datos-demo.js', 'js/hu6/servicio.js', 'js/hu6/montana.js'], { matchMedia: () => ({ matches: true }) });
  const p = contexto.pantallaMontana({ demo: true });
  p.progreso = { modulos: [{ id: 1, estado: 'completado', reto_aprobado: true }], objetos: [], insignia: false,
                 test_final: { desbloqueado: true, aprobado: false } };
  assert.equal(p.textoSiguiente, 'Hacer el test final');
  assert.equal(p.urlSiguiente, '/test-final.html');
});

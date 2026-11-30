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

test('salir de la página con el reto abierto lo cierra en el servidor (el Profesor vuelve a responder)', () => {
  const balizas = [];
  const contexto = cargar(['js/video.js'], { navigator: { sendBeacon: (url) => { balizas.push(url); return true; } } });
  const p = contexto.pantallaVideo();
  p.fase = 'reto';
  p.correccion = null;
  p.alSalir();
  assert.deepEqual(balizas, ['/api/ia/evaluacion/cerrar']);
  balizas.length = 0;
  p.fase = 'inicio';
  p.alSalir();
  assert.deepEqual(balizas, []);
});

test('la lección no dice que el reto basta para completar el módulo', () => {
  const html = fs.readFileSync(path.join(frontend, 'video.html'), 'utf8');
  assert.doesNotMatch(html, /el módulo se completa al aprobarlo\./);
});

// ---------- El Profesor solo se bloquea durante una evaluación de verdad ----------

test('al abrir una lección se cierra cualquier evaluación que se quedara abierta', async () => {
  const llamadas = [];
  const contexto = cargar(['js/video.js'], {
    document: { title: '' }, localStorage: { getItem: () => null, setItem: () => {} },
    api: async (ruta, o = {}) => {
      llamadas.push([ruta, o.metodo || 'GET']);
      if (ruta === '/catalogo') return { ok: true, status: 200, datos: { curso: { id: 'python-intro' }, modulos: [] } };
      return { ok: true, status: 200, datos: { id: 'v03', titulo: 'V3' } };
    },
  });
  const p = contexto.pantallaVideo();
  await p.cargar();
  assert.deepEqual(plano(llamadas[0]), ['/ia/evaluacion/cerrar', 'POST']);
});

test('salir con el test previo a medias lo cierra en el servidor', () => {
  const balizas = [];
  const contexto = cargar(['js/video.js'], { navigator: { sendBeacon: (url) => { balizas.push(url); return true; } } });
  const p = contexto.pantallaVideo();
  p.fase = 'test';
  p.alSalir();
  assert.deepEqual(balizas, ['/api/ia/evaluacion/cerrar']);
});

test('salir del test final sin entregarlo lo cierra; después de entregarlo, no hace falta', () => {
  const balizas = [];
  const contexto = cargar(['js/test-final.js'], { navigator: { sendBeacon: (url) => { balizas.push(url); return true; } } });
  const t = contexto.pantallaTestFinal();
  t.preguntas = [{ enunciado: '¿?', opciones: ['a'] }];
  t.alSalir();
  assert.deepEqual(balizas, ['/api/ia/evaluacion/cerrar']);
  balizas.length = 0;
  t.resultado = { aprobado: false };
  t.alSalir();
  assert.deepEqual(balizas, []);
});

test('el Profesor solo se ofrece dentro de la lección, no en la portada del vídeo', () => {
  const html = fs.readFileSync(path.join(frontend, 'video.html'), 'utf8');
  const fab = html.match(/<button type="button" x-show="([^"]*)" class="vid-fab"/);
  assert.ok(fab, 'falta el botón del Profesor');
  assert.doesNotMatch(fab[1], /inicio/);
  assert.match(fab[1], /fase === 'leccion'/);
  assert.match(fs.readFileSync(path.join(frontend, 'test-final.html'), 'utf8'), /@pagehide\.window="alSalir\(\)"/);
});

test('al aprobar el test final se ofrece obtener el certificado', () => {
  const html = fs.readFileSync(path.join(frontend, 'test-final.html'), 'utf8');
  assert.match(html, /<a x-show="resultado\.aprobado" href="\/certificados\.html" class="hu2-button">Obtener mi certificado<\/a>/);
  assert.match(fs.readFileSync(path.join(frontend, 'certificados.html'), 'utf8'), /Cuando apruebes el test final del curso/);
});

test('en un módulo opcional, el botón principal se salta los vídeos opcionales y va al reto', () => {
  const contexto = cargar(['js/hu6/datos-demo.js', 'js/hu6/servicio.js', 'js/hu6/montana.js'], { matchMedia: () => ({ matches: true }) });
  const p = contexto.pantallaMontana({ demo: true });
  p.progreso = { modulos: [{ id: 1, estado: 'actual', reto_video_id: 'v03', reto_aprobado: false }], objetos: [], insignia: false,
                 test_final: { desbloqueado: false, aprobado: false } };
  p.videosActual = [{ id: 'v01', titulo: 'Intro', tipo: 'opcional', completado: false },
                    { id: 'v03', titulo: 'Tipos', tipo: 'opcional', completado: false }];
  assert.equal(p.textoSiguiente, 'Hacer el reto del módulo 1');
  assert.equal(p.urlSiguiente, '/video.html?v=v03&reto=1');
  p.videosActual = [{ id: 'v04', titulo: 'Condicionales', tipo: 'recomendado', completado: false, minutos: 23 }];
  assert.match(p.textoSiguiente, /^Continuar · Condicionales/);
});

test('el perfil concuerda «1 día» y «2 días» esta semana', () => {
  const html = fs.readFileSync(path.join(frontend, 'cuenta.html'), 'utf8');
  assert.match(html, /=== 1 \? 'día esta semana' : 'días esta semana'/);
});

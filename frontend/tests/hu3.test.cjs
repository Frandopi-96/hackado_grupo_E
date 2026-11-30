const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function leccion() {
  const contexto = vm.createContext({ location: { search: '?v=v04' } });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'js', 'video.js'), 'utf8'), contexto);
  return contexto.HU3Leccion;
}

const pregunta = { enunciado: '¿?', opciones: ['a', 'b'], correcta: 1 };

test('cada sección es vídeo, pregunta y diapositivas, y la lección acaba en repaso y fin', () => {
  const pasos = leccion().construirPasos([
    { id: 'f1', resumen: 'Uno', pregunta, diapositivas: [{ tipo: 'flujo' }, { tipo: 'codigo' }] },
    { id: 'f2', resumen: 'Dos', pregunta },
  ], [{ concepto: 'if' }]);
  assert.deepEqual(JSON.parse(JSON.stringify(pasos.map(p => `${p.tipo}${p.i}${p.d ? ":" + p.d.tipo : ""}`))),
    ['video0', 'pregunta0', 'diapositiva0:flujo', 'diapositiva0:codigo', 'video1', 'pregunta1', 'diapositiva1:idea', 'repaso1', 'fin1']);
});

test('sin diapositivas del creador, la sección se cierra con su resumen; sin pregunta ni tarjetas, no hay esos pasos', () => {
  const pasos = leccion().construirPasos([{ id: 'f1', resumen: 'Lo que se ha visto' }], []);
  assert.deepEqual(JSON.parse(JSON.stringify(pasos.map(p => p.tipo))), ['video', 'diapositiva', 'fin']);
  assert.equal(pasos[1].d.texto, 'Lo que se ha visto');
});

function pantalla() {
  const enviados = [];
  const contexto = vm.createContext({ URLSearchParams, location: { search: '?v=v04' }, navigator: {}, api: async (ruta, o) => { enviados.push(o.datos.eventos); return { ok: true }; } });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'js', 'video.js'), 'utf8'), contexto);
  const p = contexto.pantallaVideo();
  p.fragmentos = [{ id: 'v04-f1', inicio_s: 0, fin_s: 100 }];
  return { p, enviados };
}
const plano = x => JSON.parse(JSON.stringify(x));

test('ver la sección entera manda lo visto y ningún salto', () => {
  const { p, enviados } = pantalla();
  p.visionado = { visto: 0, saltado: 0, ultimo: 0 };
  for (let t = 0.25; t <= 100; t += 0.25) p.medir(t);
  p.reportarSeccion(0, false);
  assert.deepEqual(plano(enviados), [[{ tipo: 'fragmento_visto', video_id: 'v04', fragmento_id: 'v04-f1', valor: 1 }]]);
});

test('adelantar con la barra o el teclado cuenta como salto aunque no se pulse el botón', () => {
  const { p, enviados } = pantalla();
  p.visionado = { visto: 0, saltado: 0, ultimo: 0 };
  for (let t = 0.25; t <= 20; t += 0.25) p.medir(t);   // ve 20 s
  p.medir(90);                                           // salta de 20 a 90
  p.reportarSeccion(0, false);
  const [visto, salto] = plano(enviados)[0];
  assert.equal(visto.valor, 0.2);
  assert.equal(salto.tipo, 'salto_video');
  assert.equal(salto.valor, 0.7);
});

test('el botón «Saltar sección» manda el salto y cada sección se informa una sola vez', () => {
  const { p, enviados } = pantalla();
  p.visionado = { visto: 10, saltado: 0, ultimo: 10 };
  p.reportarSeccion(0, true);
  p.reportarSeccion(0, false);
  assert.equal(enviados.length, 1);
  assert.equal(plano(enviados)[0][1].valor, 0.9);
});

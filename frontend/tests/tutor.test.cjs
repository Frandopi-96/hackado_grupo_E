const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function panel(respuesta) {
  const llamadas = [];
  const contexto = vm.createContext({
    sessionStorage: { getItem: () => 'clave', setItem: () => {}, removeItem: () => {} },
    location: { search: '' },
    URLSearchParams,
    fetch: async (url, opciones = {}) => {
      llamadas.push([url, opciones.headers?.['X-Token-Tutor']]);
      return { ok: true, status: 200, json: async () => respuesta };
    },
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'js', 'tutor.js'), 'utf8'), contexto);
  return { p: contexto.panelTutor(), llamadas };
}

const lectura = { origen: 'ia', resumen: 'El grupo va bien.', acciones: ['Repasar bucles'],
  lecturas: [{ grafica: 'retencion', texto: 'Solo se ve el 30 %.', ref: 'v05-f3' }], enviado_ia: {} };

test('la lectura de las gráficas se pide bajo demanda, con la clave de tutor', async () => {
  const { p, llamadas } = panel(lectura);
  assert.equal(p.lectura, null);
  await p.cargarLectura();
  assert.deepEqual(llamadas, [['/api/ia/tutor/analitica/lectura', 'clave']]);
  assert.equal(p.lectura.origen, 'ia');
  assert.equal(p.nombreGrafica[p.lectura.lecturas[0].grafica], 'Retención');
  assert.equal(p.cargandoLectura, false);
});

test('regenerar pide una lectura nueva y salir la borra', async () => {
  const { p, llamadas } = panel(lectura);
  await p.cargarLectura(true);
  assert.equal(llamadas[0][0], '/api/ia/tutor/analitica/lectura?regenerar=true');
  p.salir();
  assert.equal(p.lectura, null);
});

test('la pantalla etiqueta si la lectura es de la IA o de las reglas', () => {
  const html = fs.readFileSync(path.join(__dirname, '..', 'tutor.html'), 'utf8');
  assert.match(html, /lectura\.origen === 'ia' \? 'IA' : 'Reglas'/);
  assert.match(html, /Ver lo enviado a la IA/);
});

test('en el informe, los alias que escribe la IA (A1, A2…) se cambian por el nombre del alumno', () => {
  const { p } = panel({});
  p.alumnos = [{ id: 'u1', nombre: 'Lucía Ejemplo' }, { id: 'u2', nombre: 'Marcos Ejemplo' }];
  p.informe = { alias: { A1: 'u1', A2: 'u2', A12: 'u2' } };
  assert.equal(p.conNombres('Contactar con A2; A1 va bien. A12 también.'), 'Contactar con Marcos Ejemplo; Lucía Ejemplo va bien. Marcos Ejemplo también.');
  assert.equal(p.conNombres('A9 no existe'), 'A9 no existe');
  assert.equal(p.conNombres(''), '');
  const html = fs.readFileSync(path.join(__dirname, '..', 'tutor.html'), 'utf8');
  for (const campo of ['informe.resumen_grupo', 'f.resumen', 'f.accion_tutor', 'f.dificultades']) {
    assert.match(html, new RegExp(`conNombres\\(${campo.replace('.', '\\.')}\\)`), campo);
  }
});

test('el informe avisa si está incompleto y no enseña «Qué hacer:» vacío', () => {
  const html = fs.readFileSync(path.join(__dirname, '..', 'tutor.html'), 'utf8');
  assert.match(html, /x-show="informe\.degradado"/);
  assert.match(html, /<p class="tut-action" x-show="f\.accion_tutor">/);
});

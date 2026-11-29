const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const frontend = path.resolve(__dirname, '..');

function demo() {
  const contexto = vm.createContext({ structuredClone });
  for (const archivo of ['datos-demo.js', 'servicio.js']) {
    vm.runInContext(fs.readFileSync(path.join(frontend, 'js', 'hu6', archivo), 'utf8'), contexto);
  }
  return contexto.HU6Servicio.crearDemo();
}

function controlador({ movimientoReducido = false, tiempos = [] } = {}) {
  const pasos = [];
  const contexto = vm.createContext({
    structuredClone,
    matchMedia: () => ({ matches: movimientoReducido }),
    requestAnimationFrame: callback => {
      const tiempo = tiempos.shift();
      if (tiempo === undefined) throw new Error('La animación superó los pasos previstos');
      pasos.push(tiempo);
      callback(tiempo);
    },
  });
  for (const archivo of ['datos-demo.js', 'servicio.js', 'montana.js']) {
    vm.runInContext(fs.readFileSync(path.join(frontend, 'js', 'hu6', archivo), 'utf8'), contexto);
  }
  return { pantalla: contexto.pantallaMontana(), pasos, camino: contexto.HU6Camino };
}

test('los escenarios muestran cuatro paradas y el primer módulo pendiente como actual', async () => {
  const servicio = demo();
  for (const escenario of ['inicio', 'avance', 'opcional', 'salto', 'cima']) {
    servicio.elegirEscenario(escenario);
    const progreso = await servicio.leerProgreso('python');
    assert.equal(progreso.modulos.length, 4);
    assert.equal(progreso.objetos.length, 4);
    const actual = progreso.modulos.findIndex(modulo => modulo.estado === 'actual');
    const completados = progreso.modulos.filter(modulo => modulo.estado === 'completado').length;
    assert.equal(actual, completados === 4 ? -1 : completados);
    assert.equal(progreso.insignia, completados === 4);
  }
});

test('completar un módulo desbloquea su objeto, y equipar solo admite objetos ganados', async () => {
  const servicio = demo();
  servicio.elegirEscenario('inicio');
  assert.equal((await servicio.equipar('botas', true)).ok, false);
  const cambio = await servicio.completarActual();
  assert.equal(cambio.recompensa.id, 'botas');
  assert.equal(cambio.nuevo.modulos[0].estado, 'completado');
  assert.equal(cambio.nuevo.modulos[1].estado, 'actual');
  assert.equal(cambio.nuevo.objetos[0].desbloqueado, true);
  assert.equal((await servicio.equipar('botas', true)).ok, true);
  assert.equal((await servicio.leerProgreso('python')).objetos[0].equipado, true);
  assert.equal((await servicio.equipar('botas', false)).ok, true);
  assert.equal((await servicio.leerProgreso('python')).objetos[0].equipado, false);
});

test('saltar un módulo opcional avanza sin conceder su recompensa', async () => {
  const servicio = demo();
  servicio.elegirEscenario('opcional');
  const cambio = await servicio.completarActual({ saltar: true });
  assert.equal(cambio.recompensa, null);
  assert.equal(cambio.nuevo.modulos[0].estado, 'completado');
  assert.equal(cambio.nuevo.objetos[0].desbloqueado, false);
  assert.equal((await servicio.equipar('botas', true)).ok, false);
});

test('la cima desbloquea la mochila y la insignia', async () => {
  const servicio = demo();
  servicio.elegirEscenario('antes_cima');
  const cambio = await servicio.completarActual();
  assert.equal(cambio.recompensa.id, 'mochila');
  assert.equal(cambio.nuevo.insignia, true);
  assert.equal(cambio.nuevo.modulos.every(modulo => modulo.estado === 'completado'), true);
});

test('los cambios de la demo no persisten al crear un servicio nuevo', async () => {
  const primero = demo();
  primero.elegirEscenario('inicio');
  await primero.completarActual();
  const segundo = demo();
  segundo.elegirEscenario('inicio');
  assert.equal((await segundo.leerProgreso('python')).modulos[0].estado, 'actual');
});

test('el camino y la posición avanzan desde el módulo actual hacia la siguiente parada', async () => {
  const { pantalla, pasos, camino } = controlador({ tiempos: [0, 450, 900] });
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

test('con movimiento reducido el progreso cambia sin pedir fotogramas', async () => {
  const { pantalla, pasos } = controlador({ movimientoReducido: true });
  await pantalla.iniciar();
  await pantalla.simularCompletar();
  assert.equal(pantalla.movimientoReducido, true);
  assert.equal(pantalla.completados, 2);
  assert.deepEqual(pasos, []);
});

test('la interfaz conserva cuatro paradas SVG y reduce sus animaciones cuando se solicita', () => {
  const html = fs.readFileSync(path.join(frontend, 'montana.html'), 'utf8');
  const css = fs.readFileSync(path.join(frontend, 'css', 'montana.css'), 'utf8');
  assert.equal((html.match(/class="hu6-node"/g) || []).length, 4);
  assert.equal((html.match(/r="26" fill="transparent" class="hu6-hit"/g) || []).length, 4);
  assert.match(css, /prefers-reduced-motion:\s*reduce/);
});

// Interfaz de datos de HU6 (montaña). Dos implementaciones con los mismos métodos:
// - crearReal(): la que usa la pantalla. Habla con el backend (backend/app/progreso.py):
//     GET  /api/cursos/{curso_id}/progreso
//     POST /api/personaje/equipar  {objeto, equipado}
// - crearDemo(): en memoria, solo para los tests (frontend/tests/hu6.test.cjs).
// Los errores se devuelven como { ok: false, status, error }.
(function (raiz) {
  function fallo(respuesta) {
    return { ok: false, status: respuesta.status, error: respuesta.error };
  }

  function crearReal() {
    async function leerProgreso(cursoId) {
      const r = await raiz.api(`/cursos/${encodeURIComponent(cursoId)}/progreso`);
      return r.ok ? r.datos : fallo(r);
    }

    return {
      leerProgreso,
      // Tras equipar se vuelve a leer el progreso: así la pantalla muestra lo que guarda el servidor.
      async equipar(objetoId, equipado, cursoId) {
        const r = await raiz.api('/personaje/equipar', {
          metodo: 'POST', datos: { objeto: objetoId, equipado: Boolean(equipado) },
        });
        if (!r.ok) return fallo(r);
        const nuevo = await leerProgreso(cursoId);
        if (nuevo.ok === false) return nuevo;
        return { ok: true, nuevo };
      },
    };
  }

  function crearDemo() {
    let estado = raiz.HU6Datos.crearEstado('avance');
    const copia = () => structuredClone(estado);

    return {
      elegirEscenario(id) {
        estado = raiz.HU6Datos.crearEstado(id);
      },
      async leerProgreso(cursoId) {
        if (cursoId !== 'python-intro') return { ok: false, error: 'Curso no disponible en la demo.' };
        return copia();
      },
      async completarActual({ saltar = false } = {}) {
        const indice = estado.modulos.findIndex(modulo => modulo.estado === 'actual');
        if (indice < 0) return { ok: false, error: 'El curso ya está completado.' };
        if (saltar && estado.modulos[indice].tipo !== 'opcional') {
          return { ok: false, error: 'Solo puedes saltar un módulo opcional.' };
        }
        const anterior = copia();
        estado.modulos[indice].estado = 'completado';
        estado.modulos[indice].saltado = saltar;
        if (indice < 3) estado.modulos[indice + 1].estado = 'actual';
        else estado.insignia = true;
        if (!saltar) estado.objetos[indice].desbloqueado = true;
        const modulo = raiz.HU6Datos.modulos[indice];
        return { ok: true, anterior, nuevo: copia(), recompensa: saltar ? null : {
          id: modulo.objeto, nombre: modulo.nombreObjeto, insignia: indice === 3,
        } };
      },
      async equipar(objetoId, equipado) {
        const objeto = estado.objetos.find(item => item.id === objetoId);
        if (!objeto || !objeto.desbloqueado) {
          return { ok: false, error: 'Este objeto aún no está desbloqueado.' };
        }
        objeto.equipado = Boolean(equipado);
        return { ok: true, nuevo: copia() };
      },
    };
  }

  raiz.HU6Servicio = { crearReal, crearDemo };
})(globalThis);

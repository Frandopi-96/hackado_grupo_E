// Interfaz de datos de HU6. Esta implementación es exclusivamente una demo en memoria.
// El proveedor real deberá sustituir estos métodos cuando el backend confirme su contrato.
(function (raiz) {
  function crearDemo() {
    let estado = raiz.HU6Datos.crearEstado('avance');
    const copia = () => structuredClone(estado);

    return {
      elegirEscenario(id) {
        estado = raiz.HU6Datos.crearEstado(id);
      },
      async leerProgreso(cursoId) {
        if (cursoId !== 'python') return { ok: false, error: 'Curso no disponible en la demo.' };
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

  raiz.HU6Servicio = { crearDemo };
})(globalThis);

// Contenido de demostración de HU6. No representa datos persistidos ni un contrato de API.
(function (raiz) {
  const modulos = [
    { id: 1, titulo: 'Primeros pasos', objeto: 'botas', nombreObjeto: 'Botas de montaña', x: 90, y: 560, lado: 'derecha' },
    { id: 2, titulo: 'Control de flujo', objeto: 'camiseta', nombreObjeto: 'Camiseta técnica', x: 250, y: 450, lado: 'izquierda' },
    { id: 3, titulo: 'Estructuras de datos', objeto: 'gorro', nombreObjeto: 'Gorro', x: 160, y: 340, lado: 'derecha' },
    { id: 4, titulo: 'Funciones y ficheros', objeto: 'mochila', nombreObjeto: 'Mochila', x: 205, y: 225, lado: 'izquierda' },
  ];

  const escenarios = [
    { id: 'inicio', nombre: 'Inicio · 0 de 4', completados: 0 },
    { id: 'avance', nombre: 'En camino · 1 de 4', completados: 1, equipados: ['botas'] },
    { id: 'opcional', nombre: 'Módulo opcional · 0 de 4', completados: 0, opcionales: [1] },
    { id: 'salto', nombre: 'Opcional saltado · 1 de 4', completados: 1, opcionales: [1], saltados: [1] },
    { id: 'antes_cima', nombre: 'Cerca de la cima · 3 de 4', completados: 3, equipados: ['botas', 'camiseta', 'gorro'] },
    { id: 'cima', nombre: 'Cima · 4 de 4', completados: 4, equipados: ['botas', 'camiseta', 'gorro', 'mochila'] },
  ];

  function crearEstado(id) {
    const escenario = escenarios.find(item => item.id === id);
    if (!escenario) throw new Error('Escenario de demostración desconocido');
    const saltados = escenario.saltados || [];
    return {
      modulos: modulos.map((modulo, indice) => ({
        id: modulo.id,
        titulo: modulo.titulo,
        tipo: (escenario.opcionales || []).includes(modulo.id) ? 'opcional' : 'recomendado',
        estado: indice < escenario.completados ? 'completado' : indice === escenario.completados ? 'actual' : 'bloqueado',
        saltado: saltados.includes(modulo.id),
      })),
      objetos: modulos.map((modulo, indice) => ({
        id: modulo.objeto,
        desbloqueado: indice < escenario.completados && !saltados.includes(modulo.id),
        equipado: (escenario.equipados || []).includes(modulo.objeto),
      })),
      insignia: escenario.completados === 4,
    };
  }

  raiz.HU6Datos = { modulos, escenarios, crearEstado };
})(globalThis);

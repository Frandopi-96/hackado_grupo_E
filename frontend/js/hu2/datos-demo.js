// Datos de demostración de HU2. No son un contrato de la API ni contenido generado por IA.
globalThis.HU2_DATOS = {
  curso: {
    id: 'python',
    titulo: 'Introducción a Python',
    descripcion: 'Cuatro módulos para empezar a programar con Python.',
    modulos: [
      { id: 1, titulo: 'Primeros pasos' },
      { id: 2, titulo: 'Control de flujo' },
      { id: 3, titulo: 'Estructuras de datos' },
      { id: 4, titulo: 'Funciones y ficheros' },
    ],
  },
  itinerarios: {
    nunca: [
      { dia: 1, modulos: [{ id: 1, tipo: 'recomendado', motivo: 'Empieza por los fundamentos si nunca has programado.' }] },
      { dia: 2, modulos: [{ id: 2, tipo: 'recomendado', motivo: 'Practica las decisiones y los bucles desde cero.' }] },
      { dia: 3, modulos: [{ id: 3, tipo: 'recomendado', motivo: 'Aprende a organizar los datos antes de avanzar.' }] },
      { dia: 4, modulos: [{ id: 4, tipo: 'recomendado', motivo: 'Aplica lo aprendido con funciones y ficheros.' }] },
    ],
    algo: [
      { dia: 1, modulos: [
        { id: 1, tipo: 'opcional', motivo: 'Puedes repasar la base si ya has programado algo.' },
        { id: 2, tipo: 'recomendado', motivo: 'Refuerza el control de flujo en Python.' },
      ] },
      { dia: 2, modulos: [{ id: 3, tipo: 'recomendado', motivo: 'Consolida el uso de listas y diccionarios.' }] },
      { dia: 3, modulos: [{ id: 4, tipo: 'recomendado', motivo: 'Practica funciones y trabajo con ficheros.' }] },
    ],
    otro_lenguaje: [
      { dia: 1, modulos: [
        { id: 1, tipo: 'opcional', motivo: 'La introducción puede servirte de repaso.' },
        { id: 2, tipo: 'opcional', motivo: 'Ya conoces estos conceptos en otro lenguaje.' },
      ] },
      { dia: 2, modulos: [
        { id: 3, tipo: 'recomendado', motivo: 'Compara las estructuras de datos propias de Python.' },
        { id: 4, tipo: 'recomendado', motivo: 'Aprende la sintaxis de funciones y ficheros en Python.' },
      ] },
    ],
  },
};

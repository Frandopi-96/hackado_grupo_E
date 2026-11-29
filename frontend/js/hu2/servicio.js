// Capa de HU2: el navegador solo consulta los contratos de la API del backend.
(function (raiz) {
  raiz.HU2Servicio = {
    perfil() { return raiz.api('/perfil'); },
    cursos() { return raiz.api('/cursos'); },
    inscribir(cursoId) {
      return raiz.api(`/cursos/${encodeURIComponent(cursoId)}/inscripciones`, { metodo: 'POST' });
    },
    itinerario(cursoId) {
      return raiz.api(`/cursos/${encodeURIComponent(cursoId)}/itinerario`);
    },
  };
})(globalThis);

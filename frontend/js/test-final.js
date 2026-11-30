// Test final del curso: una pregunta por vídeo, corregida en el servidor (backend/app/evaluacion.py).
// Se desbloquea al completar todos los módulos; aprobarlo lleva a la cima de la montaña.
(function (raiz) {
  const CURSO = 'python-intro';
  const ruta = `/cursos/${CURSO}/test-final`;

  function pantallaTestFinal() {
    return {
      cargando: true, bloqueado: '', error: '',
      preguntas: [], respuestas: [], paso: 0, necesarios: 0,
      enviando: false, resultado: null,

      async iniciar() {
        this.cargando = true; this.error = ''; this.resultado = null; this.paso = 0;
        const r = await raiz.api(ruta);
        this.cargando = false;
        if (r.status === 401) { raiz.location.href = '/login.html'; return; }
        if (r.status === 409) { this.bloqueado = r.error; return; }
        if (!r.ok) { this.error = r.error || 'No se pudo abrir el test.'; return; }
        this.preguntas = r.datos.preguntas;
        this.necesarios = r.datos.aciertos_para_aprobar;
        this.respuestas = this.preguntas.map(() => null);
      },

      elegir(i, j) { this.respuestas[i] = j; },

      // Salir sin entregarlo: se cierra en el servidor para que el Profesor vuelva a responder.
      alSalir() {
        if (this.preguntas.length && !this.resultado) navigator.sendBeacon?.('/api/ia/evaluacion/cerrar');
      },
      get completo() { return this.respuestas.length > 0 && this.respuestas.every(r => r !== null); },
      get respondidas() { return this.respuestas.filter(r => r !== null).length; },

      siguiente() {
        if (this.paso < this.preguntas.length - 1) this.paso++;
        else this.enviar();
      },

      async enviar() {
        if (!this.completo || this.enviando) return;
        this.enviando = true;
        const r = await raiz.api(ruta, { metodo: 'POST', datos: { respuestas: this.respuestas } });
        this.enviando = false;
        if (!r.ok) { this.error = r.error || 'No se pudo corregir.'; return; }
        this.resultado = r.datos;
        raiz.scrollTo?.({ top: 0 });
      },
    };
  }

  raiz.pantallaTestFinal = pantallaTestFinal;
})(globalThis);

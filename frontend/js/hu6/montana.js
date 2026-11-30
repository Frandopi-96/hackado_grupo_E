// Pantalla de la montaña (HU6). Datos reales del backend a través de HU6Servicio.crearReal().
//
// El backend no tiene "completar módulo": el progreso avanza al aprobar tests (HU4) o ver
// vídeos (HU3) en otras pantallas. Para enseñar la subida y la recompensa, al cargar se
// compara el progreso con el último que se vio en este navegador (localStorage). Si ha
// avanzado, el montañista sube parada a parada y aparece la hoja del objeto desbloqueado.
//
// Con ?demo=1 en la URL se usa la demo en memoria de David (HU6Servicio.crearDemo()) con su
// caja "Modo demostración": no se llama al backend ni se escribe nada en localStorage.
(function (raiz) {
  const CURSO = 'python-intro';
  const CLAVE_MEMORIA = `hu6:ultimo-progreso:${CURSO}`;
  const ERROR_GENERICO = 'Ha ocurrido un error. Inténtalo de nuevo.';
  const base = { x: 180, y: 625 };
  const cima = { x: 180, y: 105 };
  const puntos = raiz.HU6Datos.modulos;

  // Con los módulos hechos pero el test final sin aprobar, el montañista espera en la última
  // parada: la cima se gana con el test final (backend/app/evaluacion.py).
  function esperaTestFinal(progreso) {
    return Boolean(progreso.test_final && progreso.test_final.desbloqueado && !progreso.test_final.aprobado);
  }

  function posicionDe(progreso) {
    const actual = progreso.modulos.find(modulo => modulo.estado === 'actual');
    if (actual) return puntos.find(punto => punto.id === actual.id);
    return esperaTestFinal(progreso) ? puntos[puntos.length - 1] : cima;
  }

  function caminoHasta(progreso, posicion) {
    const completados = progreso.modulos.filter(modulo => modulo.estado === 'completado').length;
    const visitados = [base, ...puntos.slice(0, completados)];
    if (completados === 4 && esperaTestFinal(progreso)) return visitados.map((punto, indice) => `${indice ? 'L' : 'M'}${punto.x} ${punto.y}`).join(' ');
    if (completados === 4) visitados.push(cima);
    else visitados.push(posicion || puntos[completados]);
    return visitados.map((punto, indice) => `${indice ? 'L' : 'M'}${punto.x} ${punto.y}`).join(' ');
  }

  function completadosDe(progreso) {
    return progreso.modulos.filter(modulo => modulo.estado === 'completado').length;
  }

  // Copia del progreso con los n primeros módulos completados: las paradas intermedias de la subida.
  function etapa(progreso, n) {
    const copia = structuredClone(progreso);
    copia.modulos.forEach((modulo, indice) => {
      modulo.estado = indice < n ? 'completado' : indice === n ? 'actual' : 'bloqueado';
    });
    copia.insignia = false;
    return copia;
  }

  // Último progreso visto en este navegador. Sin datos personales: solo estados de módulos y objetos.
  function crearMemoria(almacen) {
    return {
      leer() {
        try {
          const texto = almacen?.getItem(CLAVE_MEMORIA);
          return texto ? JSON.parse(texto) : null;
        } catch { return null; }
      },
      guardar(progreso) {
        try { almacen?.setItem(CLAVE_MEMORIA, JSON.stringify(progreso)); } catch { /* sin almacenamiento */ }
      },
    };
  }

  function esModoDemo(location) {
    try {
      return new URLSearchParams(location?.search || '').get('demo') === '1';
    } catch { return false; }
  }

  function pantallaMontana(opciones = {}) {
    const demo = 'demo' in opciones ? Boolean(opciones.demo) : esModoDemo(raiz.location);
    const servicio = opciones.servicio || (demo ? raiz.HU6Servicio.crearDemo() : raiz.HU6Servicio.crearReal());
    return {
      demo,
      servicio,
      // En modo demo, memoria vacía: ni lee ni escribe el progreso real en localStorage.
      memoria: crearMemoria(demo ? null : 'almacen' in opciones ? opciones.almacen : raiz.localStorage),
      cursoId: CURSO,
      catalogo: null,
      itinerario: null,
      actividad: null,
      siguienteActual: null,
      videosActual: [],
      confeti: [],
      videosModulo: [],
      planModulo: { tipo: 'recomendado', motivo: '' },
      escenarios: raiz.HU6Datos.escenarios,
      escenario: 'avance',
      puntos,
      progreso: null,
      cargando: true,
      error: '',
      aviso: '',
      vista: 'montana',
      detalle: null,
      hoja: null,
      moviendo: false,
      guardando: '',
      pos: { x: base.x, y: base.y },
      caminoRecorrido: '',
      movimientoReducido: false,

      async iniciar() {
        this.movimientoReducido = Boolean(raiz.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
        this.cargando = true;
        this.error = '';
        this.aviso = '';
        let nuevo;
        try {
          nuevo = await this.servicio.leerProgreso(CURSO);
        } catch {
          nuevo = { ok: false, status: 0 };
        }
        if (nuevo.ok === false) {
          if (nuevo.status === 401) { this.irA('/login.html'); return; }
          this.error = 'No se pudo mostrar la montaña. Inténtalo de nuevo.';
          this.cargando = false;
          return;
        }
        if (this.demo) {
          // La demo sube con "Simular módulo completado", no al cargar.
          this.aplicarProgreso(nuevo);
          this.cargando = false;
          return;
        }

        const anterior = this.memoria.leer();
        this.memoria.guardar(nuevo);
        const desde = anterior?.modulos?.length === nuevo.modulos.length ? completadosDe(anterior) : null;
        const hasta = completadosDe(nuevo);
        if (desde === null || hasta <= desde) {
          this.aplicarProgreso(nuevo);
          this.cargando = false;
          return;
        }
        // Ha avanzado desde la última visita: se pinta donde estaba y se sube.
        this.aplicarProgreso(etapa(nuevo, desde));
        this.cargando = false;
        await this.subir(nuevo, desde, hasta);
        this.aplicarProgreso(nuevo);
        this.mostrarRecompensa(anterior, nuevo);
      },

      // Extras de la pantalla real, después de iniciar() (los llama el x-init de montana.html):
      // la racha y los XP (GET /api/actividad) y el siguiente vídeo del módulo actual para "Continuar".
      async cargarExtras() {
        if (this.demo || typeof raiz.api !== 'function' || this.error) return;
        raiz.api('/actividad').then(r => { if (r?.ok) this.actividad = r.datos; }).catch(() => {});
        if (!this.actual) return;
        await this.cargarVideos(this.actual.id);
        this.videosActual = this.videosModulo;
        this.siguienteActual = this.siguienteVideo;
      },

      // ---------- Siguiente paso, avance de la parada, racha y celebración ----------

      // Siguiente paso: el primer vídeo sin hacer; con los vídeos hechos, el reto obligatorio del
      // módulo; con todos los módulos completados, el test final del curso.
      get siguientePaso() {
        const tf = this.progreso?.test_final;
        if (tf?.desbloqueado) return tf.aprobado ? null : { id: 'test-final', titulo: 'Test final', tipo: 'test' };
        // Los vídeos opcionales de su itinerario no son el siguiente paso: en un módulo
        // opcional, el botón lleva directo al reto.
        const video = this.videosActual.find(v => !v.completado && v.tipo !== 'opcional');
        if (video) return { ...video, tipo: 'video' };
        const m = this.actual;
        if (m?.reto_video_id && m.reto_aprobado === false) {
          return { id: m.reto_video_id, titulo: `Reto del módulo ${m.id}`, tipo: 'reto', modulo: m.id };
        }
        return null;
      },
      get textoSiguiente() {
        const v = this.siguientePaso;
        if (!v) return '';
        if (v.tipo === 'test') return 'Hacer el test final';
        if (v.tipo === 'reto') return `Hacer el reto del módulo ${v.modulo}`;
        return `Continuar · ${v.titulo}` + (v.minutos ? ` · ${v.minutos} min` : '');
      },
      get urlSiguiente() {
        const v = this.siguientePaso;
        if (!v) return '';
        if (v.tipo === 'test') return '/test-final.html';
        return `/video.html?v=${encodeURIComponent(v.id)}` + (v.tipo === 'reto' ? '&reto=1' : '');
      },
      get progresoParada() {
        const total = this.videosActual.length;
        return total ? this.videosActual.filter(v => v.completado).length / total : 0;
      },
      get textoParada() {
        return `${this.videosActual.filter(v => v.completado).length} de ${this.videosActual.length} vídeos`;
      },
      // Arco alrededor de la parada actual (circunferencia de r = 27)
      get arcoParada() {
        const largo = 2 * Math.PI * 27;
        return `${(largo * this.progresoParada).toFixed(1)} ${largo.toFixed(1)}`;
      },
      get avisoRacha() {
        const a = this.actividad;
        if (!a || a.hoy) return '';
        return a.racha ? `Estudia hoy para no perder tu racha de ${a.racha} ${a.racha === 1 ? 'día' : 'días'}` : 'Estudia hoy y empieza tu racha';
      },
      // Confeti de CSS (sin librerías) y una vibración corta. Nada con movimiento reducido.
      celebrar() {
        if (this.movimientoReducido) return false;
        const colores = ['#39FE90', '#1CF9FC', '#FF4950', '#F7F7F7'];
        this.confeti = Array.from({ length: 28 }, (_, i) => ({
          id: `${Date.now()}-${i}`, x: Math.round(Math.random() * 100), retraso: Math.round(Math.random() * 300),
          giro: Math.round(Math.random() * 360), color: colores[i % colores.length],
        }));
        raiz.navigator?.vibrate?.(40);
        raiz.setTimeout?.(() => { this.confeti = []; }, 1800);
        return true;
      },

      // Vídeos del módulo con su estado, para ir directamente a estudiar.
      async cargarVideos(moduloId) {
        this.videosModulo = [];
        if (this.demo || typeof raiz.api !== 'function') return;
        if (!this.catalogo) {
          const r = await raiz.api('/catalogo');
          if (!r?.ok) return;
          this.catalogo = r.datos;
        }
        if (!this.itinerario) {
          const r = await raiz.api(`/cursos/${encodeURIComponent(this.cursoId)}/itinerario`);
          this.itinerario = r?.ok ? r.datos : { sesiones: [] };
        }
        const modulo = this.catalogo.modulos.find(m => m.id === moduloId);
        if (!modulo) return;
        // Lo que dice el itinerario del alumno (HU2): si el módulo o sus vídeos son opcionales y por qué.
        const plan = (this.itinerario.sesiones || []).flatMap(s => s.modulos).find(m => m.id === moduloId) || {};
        const planVideo = id => (plan.videos || []).find(v => v.id === id) || {};
        this.planModulo = { tipo: plan.tipo || 'recomendado', motivo: plan.motivo || '' };
        const estados = await Promise.all(modulo.videos.map(v => raiz.api(`/videos/${encodeURIComponent(v.id)}`)));
        this.videosModulo = modulo.videos.map((v, i) => ({
          id: v.id, titulo: v.titulo, minutos: Math.round((v.duracion_s || 0) / 60),
          tipo: planVideo(v.id).tipo || 'recomendado', motivo: planVideo(v.id).motivo || '',
          completado: Boolean(estados[i]?.ok && estados[i].datos.completado),
        }));
      },

      get siguienteVideo() {
        return this.videosModulo.find(v => !v.completado) || null;
      },

      aplicarProgreso(progreso) {
        this.progreso = progreso;
        const destino = posicionDe(progreso);
        this.pos = { x: destino.x, y: destino.y };
        this.caminoRecorrido = caminoHasta(progreso, this.pos);
      },

      async subir(nuevo, desde, hasta) {
        this.moviendo = true;
        for (let n = desde; n < hasta; n++) {
          const siguiente = etapa(nuevo, n + 1);
          await this.animarSubida(etapa(nuevo, n), { ...this.pos }, posicionDe(siguiente));
          this.aplicarProgreso(siguiente);
        }
        this.moviendo = false;
      },

      mostrarRecompensa(anterior, nuevo) {
        const antes = new Set((anterior.objetos || []).filter(o => o.desbloqueado).map(o => o.id));
        const ganados = nuevo.objetos.filter(o => o.desbloqueado && !antes.has(o.id));
        const ultimo = ganados[ganados.length - 1];
        const llegaCima = nuevo.insignia && !anterior.insignia;
        this.detalle = null;
        if (ultimo) {
          const punto = puntos.find(p => p.objeto === ultimo.id);
          this.hoja = { id: ultimo.id, nombre: ultimo.nombre || punto?.nombreObjeto, insignia: llegaCima && ultimo.id === 'mochila' };
          this.celebrar();
          this.$nextTick?.(() => raiz.requestAnimationFrame?.(() => this.$refs?.tituloHoja?.focus()));
        }
        if (llegaCima && !this.hoja?.insignia) this.aviso = 'Has llegado a la cima. Insignia del curso conseguida.';
        else if (!ultimo) this.aviso = 'Módulo opcional saltado. Avanzas sin desbloquear su objeto.';
      },

      gestionarError(resultado) {
        if (resultado.status === 401) { this.irA('/login.html'); return; }
        this.aviso = resultado.status === 409 && resultado.error ? resultado.error : ERROR_GENERICO;
      },

      irA(url) { raiz.location.href = url; },

      // ---------- Solo modo demo (?demo=1), lógica original de David ----------

      async cambiarEscenario() {
        this.servicio.elegirEscenario(this.escenario);
        this.detalle = null;
        this.hoja = null;
        this.aviso = '';
        this.vista = 'montana';
        await this.iniciar();
      },

      async simularCompletar(saltar = false) {
        if (!this.demo || this.moviendo || !this.actual) return;
        this.aviso = '';
        const cambio = await this.servicio.completarActual({ saltar });
        if (!cambio.ok) { this.aviso = cambio.error; return; }
        this.moviendo = true;
        const origen = { ...this.pos };
        const destino = posicionDe(cambio.nuevo);
        await this.animarSubida(cambio.anterior, origen, destino);
        this.aplicarProgreso(cambio.nuevo);
        this.moviendo = false;
        this.detalle = null;
        if (cambio.recompensa) {
          this.hoja = cambio.recompensa;
          this.celebrar();
          this.$nextTick?.(() => raiz.requestAnimationFrame?.(() => this.$refs?.tituloHoja?.focus()));
        } else {
          this.aviso = 'Módulo opcional saltado. Avanzas sin desbloquear su objeto.';
        }
      },

      get completados() {
        return this.progreso ? completadosDe(this.progreso) : 0;
      },

      get actual() {
        return this.progreso?.modulos.find(modulo => modulo.estado === 'actual') || null;
      },

      get ariaProgreso() {
        if (!this.progreso) return 'Progreso del curso, cargando';
        if (!this.actual) return 'Progreso del curso: cima alcanzada, 4 de 4 módulos completados';
        return `Progreso del curso: módulo ${this.actual.id} de 4, ${this.actual.titulo}`;
      },

      modulo(id) { return this.progreso?.modulos.find(item => item.id === id); },
      objeto(id) { return this.progreso?.objetos.find(item => item.id === id); },
      equipado(id) { return Boolean(this.objeto(id)?.equipado); },
      nombreEstado(modulo) {
        if (modulo.estado === 'actual') return 'En curso';
        if (modulo.saltado) return 'Completado sin recompensa';
        return modulo.estado === 'completado' ? 'Completado' : 'Más adelante';
      },

      async seleccionarParada(id) {
        const modulo = this.modulo(id);
        if (!modulo || this.moviendo) return;
        // Como en el itinerario, se puede adelantar: la parada solo cuenta al completarla.
        this.aviso = '';
        this.detalle = modulo;
        await this.cargarVideos(id);
      },

      animarSubida(anterior, origen, destino) {
        if (this.movimientoReducido || !raiz.requestAnimationFrame) return Promise.resolve();
        return new Promise(resolver => {
          let inicio;
          const paso = tiempo => {
            if (inicio === undefined) inicio = tiempo;
            const t = Math.min((tiempo - inicio) / 900, 1);
            const suave = t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
            this.pos = {
              x: origen.x + (destino.x - origen.x) * suave,
              y: origen.y + (destino.y - origen.y) * suave,
            };
            this.caminoRecorrido = caminoHasta(anterior, this.pos);
            if (t < 1) raiz.requestAnimationFrame(paso);
            else resolver();
          };
          raiz.requestAnimationFrame(paso);
        });
      },

      abrirEquipo() {
        this.vista = 'equipo';
        this.detalle = null;
        this.aviso = '';
        this.$nextTick?.(() => this.$refs?.tituloEquipo?.focus());
      },
      volverMontana() {
        this.vista = 'montana';
        this.$nextTick?.(() => this.$refs?.botonEquipo?.focus());
      },

      async alternarObjeto(id, valor) {
        if (this.guardando || !this.objeto(id)?.desbloqueado) return;
        this.guardando = id;
        this.aviso = '';
        let resultado;
        try {
          resultado = await this.servicio.equipar(id, valor, CURSO);
        } catch {
          resultado = { ok: false, status: 0 };
        }
        if (resultado.ok) {
          this.aplicarProgreso(resultado.nuevo);
          this.memoria.guardar(resultado.nuevo);
        } else {
          this.gestionarError(resultado);
        }
        this.guardando = '';
      },

      async equiparRecompensa() {
        if (!this.hoja) return;
        await this.alternarObjeto(this.hoja.id, true);
        if (!this.aviso) this.cerrarHoja();
      },

      cerrarHoja() {
        this.hoja = null;
        this.$nextTick?.(() => {
          const botonDemo = this.$refs?.botonDemoCompletar;
          const destino = botonDemo?.getClientRects().length ? botonDemo : this.$refs?.botonEquipo;
          destino?.focus();
        });
      },

      teclaHoja(evento) {
        if (evento.key === 'Escape') {
          evento.preventDefault();
          this.cerrarHoja();
          return;
        }
        if (evento.key !== 'Tab') return;
        const controles = [...(this.$refs?.dialogoHoja?.querySelectorAll('button:not([disabled])') || [])];
        if (!controles.length) return;
        const primero = controles[0];
        const ultimo = controles[controles.length - 1];
        if (evento.shiftKey && (evento.target === primero || evento.target === this.$refs?.tituloHoja)) {
          evento.preventDefault();
          ultimo.focus();
        } else if (!evento.shiftKey && evento.target === ultimo) {
          evento.preventDefault();
          primero.focus();
        }
      },
    };
  }

  raiz.pantallaMontana = pantallaMontana;
  raiz.HU6Camino = { posicionDe, caminoHasta, etapa };
})(globalThis);

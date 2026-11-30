// Lección de un vídeo: resumen y test previo (HU4), lección por secciones (HU3: vídeo, pregunta,
// diapositivas y gráficos), Profesor IA (HU5) y mini reto con el Examinador (HU9).
// Todo pasa por /api: el móvil nunca habla con la IA directamente.
(function (raiz) {
  function markdownSeguro(texto) {
    const html = raiz.marked ? raiz.marked.parse(texto || '') : (texto || '');
    return raiz.DOMPurify ? raiz.DOMPurify.sanitize(html) : String(texto || '').replace(/[<>&]/g, c => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;' }[c]));
  }

  const AVISOS_PROFESOR = {
    en_examen: 'Durante el test o el mini reto el profesor IA no está disponible.',
    sin_cupo: 'Has usado todas tus dudas de este mes.',
    ia_no_disponible: 'El profesor no está disponible ahora mismo. Inténtalo en un momento.',
  };

  // Secuencia de la lección: por cada sección, su vídeo, su pregunta y sus diapositivas.
  function construirPasos(fragmentos, tarjetas) {
    const pasos = [];
    fragmentos.forEach((f, i) => {
      pasos.push({ tipo: 'video', i });
      if (f.pregunta) pasos.push({ tipo: 'pregunta', i });
      const diapositivas = f.diapositivas?.length ? f.diapositivas : [{ tipo: 'idea', titulo: 'En resumen', texto: f.resumen }];
      diapositivas.forEach(d => pasos.push({ tipo: 'diapositiva', i, d }));
    });
    if (tarjetas?.length) pasos.push({ tipo: 'repaso', i: fragmentos.length - 1 });
    pasos.push({ tipo: 'fin', i: fragmentos.length - 1 });
    return pasos;
  }

  // Un reto por módulo, obligatorio: el del último vídeo del módulo que tiene reto
  // (la misma regla que backend/app/evaluacion.py).
  function videoReto(modulo) {
    const conReto = (modulo?.videos || []).filter(v => v.mini_reto);
    return conReto.length ? conReto[conReto.length - 1].id : null;
  }

  function pantallaVideo() {
    const id = new URLSearchParams(location.search).get('v') || '';
    return {
      v: null, cargando: true, error: '', fase: 'inicio',
      fragmentos: [], tarjetas: [], pasos: [], paso: 0, maxPaso: 0, respondidas: {},
      elegida: null, notaActiva: null, girada: {},
      // Reproductor propio
      local: false, reproduciendo: false, tiempo: 0, velocidad: 1, seccionTerminada: false, avisoTeclado: '',
      // Test previo, reto y Profesor
      preguntas: [], respuestas: [], pasoTest: 0, resultado: null, enviando: false,
      reto: null, respuestaReto: '', corrigiendo: false, correccion: null, curso: 'python-intro',
      chat: false, duda: '', mensajes: [], consultas: [], pensando: false, cupo: null,
      guardado: null, actividad: null, xpGanado: 0,
      // Lo que ve de verdad de la sección actual (segundos) y lo que se salta adelantando.
      visionado: { visto: 0, saltado: 0, ultimo: null }, reportadas: {},
      sugerencias: ['Explícamelo con otro ejemplo', '¿Para qué sirve esto en un programa real?', 'No entiendo la última pregunta'],

      get actual() { return this.pasos[this.paso] || null; },
      get frag() { return this.fragmentos[this.actual?.i] || null; },
      get aciertos() { return Object.values(this.respondidas).filter(Boolean).length; },
      get preguntaActual() { return this.actual?.tipo === 'pregunta' ? this.frag.pregunta : null; },
      get duracionSeccion() { return this.frag ? this.frag.fin_s - this.frag.inicio_s : 0; },
      get tiempoSeccion() { return this.frag ? Math.min(Math.max(this.tiempo - this.frag.inicio_s, 0), this.duracionSeccion) : 0; },
      get srcYoutube() {
        if (!this.frag || !this.v) return '';
        return `https://www.youtube-nocookie.com/embed/${this.v.youtube_id}?start=${Math.floor(this.frag.inicio_s)}&end=${Math.ceil(this.frag.fin_s)}&rel=0&playsinline=1`;
      },
      minuto(s) { s = Math.max(0, s || 0); return `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`; },
      estadoSeccion(i) {
        const primero = this.pasos.findIndex(p => p.i === i);
        const ultimo = this.pasos.length - 1 - [...this.pasos].reverse().findIndex(p => p.i === i);
        if (this.maxPaso > ultimo) return 'hecha';
        if (this.actual?.i === i) return 'actual';
        return this.maxPaso >= primero ? 'vista' : 'pendiente';
      },
      rellenoSeccion(i) {
        const enSeccion = this.pasos.map((p, k) => [p, k]).filter(([p]) => p.i === i);
        const hechos = enSeccion.filter(([, k]) => k < this.paso || (k === this.paso && this.actual?.tipo === 'fin')).length;
        return this.estadoSeccion(i) === 'hecha' ? 100 : Math.round(hechos / enSeccion.length * 100);
      },

      async cargar() {
        // Si quedó abierto un test o un reto de antes (se salió sin terminarlo), se cierra: si no,
        // el Profesor diría que estás en un examen. Si ahora se abre uno, se vuelve a abrir.
        await api('/ia/evaluacion/cerrar', { metodo: 'POST' });
        const [r, cat] = await Promise.all([api('/videos/' + encodeURIComponent(id)), api('/catalogo')]);
        this.cargando = false;
        if (r.status === 401) { location.href = '/login.html'; return; }
        if (!r.ok) { this.error = r.error; return; }
        let extra = {};
        for (const m of (cat.ok ? cat.datos.modulos : [])) {
          const encontrado = m.videos.find(x => x.id === id);
          if (encontrado) extra = { ...encontrado, modulo_id: m.id, modulo_titulo: m.titulo, es_reto: videoReto(m) === id };
        }
        if (cat.ok && cat.datos.curso?.id) this.curso = cat.datos.curso.id;
        this.fragmentos = extra.fragmentos || [];
        this.tarjetas = extra.tarjetas || [];
        this.pasos = construirPasos(this.fragmentos, this.tarjetas);
        this.v = { ...r.datos, modulo_id: extra.modulo_id, modulo_titulo: extra.modulo_titulo,
                   mini_reto: Boolean(extra.es_reto), url_video: extra.url_video };
        document.title = `${this.v.titulo} · 480 Academy`;
        // Retomar donde lo dejó (se guarda en este dispositivo).
        try { this.guardado = JSON.parse(localStorage.getItem(`leccion-${id}`) || 'null'); } catch { this.guardado = null; }
        if (this.guardado && (this.guardado.paso <= 0 || this.guardado.paso >= this.pasos.length - 1)) this.guardado = null;
        // ¿Está el vídeo en el servidor? Si no, la lección usa YouTube recortado a cada sección.
        if (this.v.url_video) {
          try {
            const h = await fetch(this.v.url_video, { method: 'HEAD' });
            this.local = h.ok && (h.headers.get('content-type') || '').startsWith('video/');
          } catch { this.local = false; }
        }
        // Desde la montaña: «Hacer el reto del módulo» abre directamente el reto.
        if (this.v.mini_reto && new URLSearchParams(location.search).get('reto') === '1') await this.abrirReto();
      },

      // ---------- Lección ----------
      empezar(continuar = false) {
        this.error = '';
        this.fase = 'leccion';
        if (continuar && this.guardado) {
          this.respondidas = this.guardado.respondidas || {};
          this.maxPaso = this.guardado.maxPaso || 0;
          this.irA(this.guardado.paso);
        } else {
          this.irA(0);
        }
      },
      guardar() {
        try { localStorage.setItem(`leccion-${id}`, JSON.stringify({ paso: this.paso, maxPaso: this.maxPaso, respondidas: this.respondidas })); } catch { /* sin almacenamiento */ }
      },

      irA(k) {
        const reproductor = this.$refs.reproductor;
        reproductor?.pause();
        if (this.actual?.tipo === 'video' && this.local) this.reportarSeccion(this.actual.i, false);
        this.paso = Math.max(0, Math.min(k, this.pasos.length - 1));
        this.maxPaso = Math.max(this.maxPaso, this.paso);
        this.elegida = this.actual?.tipo === 'pregunta' && this.respondidas[this.actual.i] !== undefined ? this.frag.pregunta.correcta : null;
        this.notaActiva = null;
        this.seccionTerminada = false;
        window.scrollTo({ top: 0, behavior: 'smooth' });
        if (this.actual?.tipo === 'video' && this.local) this.$nextTick(() => this.prepararVideo());
        if (this.actual?.tipo === 'fin') this.completar();
        this.guardar();
      },
      siguiente() { this.irA(this.paso + 1); },
      anterior() { this.irA(this.paso - 1); },
      irASeccion(i) {
        const k = this.pasos.findIndex(p => p.i === i);
        if (k >= 0 && k <= this.maxPaso) this.irA(k);
      },

      // ---------- Reproductor propio ----------
      prepararVideo() {
        const r = this.$refs.reproductor;
        if (!r) return;
        const ir = () => {
          r.currentTime = this.frag.inicio_s; this.tiempo = this.frag.inicio_s; r.playbackRate = this.velocidad;
          this.visionado = { visto: 0, saltado: 0, ultimo: this.frag.inicio_s };
        };
        if (r.readyState >= 1) ir(); else r.addEventListener('loadedmetadata', ir, { once: true });
        r.play().catch(() => { this.reproduciendo = false; });
      },
      alAvanzar() {
        const r = this.$refs.reproductor;
        if (!r || !this.frag || this.actual?.tipo !== 'video') return;
        this.tiempo = r.currentTime;
        this.medir(r.currentTime);
        if (r.currentTime >= this.frag.fin_s - 0.15 && !this.seccionTerminada) {
          r.pause();
          this.seccionTerminada = true;
        }
      },
      alternar() {
        const r = this.$refs.reproductor;
        if (!r) return;
        if (this.seccionTerminada) { this.siguiente(); return; }
        if (r.paused) r.play(); else r.pause();
      },
      buscar(evento) {
        const r = this.$refs.reproductor;
        const barra = evento.currentTarget.getBoundingClientRect();
        const x = (evento.touches?.[0]?.clientX ?? evento.clientX) - barra.left;
        const t = this.frag.inicio_s + Math.min(Math.max(x / barra.width, 0), 1) * this.duracionSeccion;
        r.currentTime = Math.min(t, this.frag.fin_s - 0.5);
        this.tiempo = r.currentTime;
        this.seccionTerminada = false;
      },
      saltar(segundos) {
        const r = this.$refs.reproductor;
        if (!r) return;
        r.currentTime = Math.min(Math.max(r.currentTime + segundos, this.frag.inicio_s), this.frag.fin_s - 0.5);
      },
      cambiarVelocidad() {
        const opciones = [1, 1.25, 1.5, 2];
        this.velocidad = opciones[(opciones.indexOf(this.velocidad) + 1) % opciones.length];
        if (this.$refs.reproductor) this.$refs.reproductor.playbackRate = this.velocidad;
      },
      pantallaCompleta() {
        const caja = this.$refs.cajaVideo;
        if (document.fullscreenElement) document.exitFullscreen();
        else (caja.requestFullscreen || caja.webkitRequestFullscreen)?.call(caja);
      },
      saltarSeccion() {
        // Pasa a la pregunta sin terminar la sección: el Analizador lo sabrá.
        this.reportarSeccion(this.actual.i, true);
        this.siguiente();
      },

      // Cuenta como visto solo el avance normal del vídeo; un salto hacia delante (barra, ±10,
      // teclado) cuenta como saltado. Hacia atrás no resta: volver a ver no es saltarse nada.
      medir(t) {
        const v = this.visionado;
        if (v.ultimo !== null) {
          const avance = t - v.ultimo;
          if (avance > 0 && avance < 1.5) v.visto += avance;
          else if (avance >= 1.5) v.saltado += avance;
        }
        v.ultimo = t;
      },

      // Al dejar una sección se manda al Analizador qué parte vio y, si adelantó, qué parte se saltó.
      reportarSeccion(i, porBoton, alCerrar = false) {
        const f = this.fragmentos[i];
        if (!f || this.reportadas[i]) return;
        this.reportadas[i] = true;
        const duracion = Math.max(f.fin_s - f.inicio_s, 1);
        const visto = Math.min(this.visionado.visto / duracion, 1);
        const saltado = Math.min(Math.max(this.visionado.saltado / duracion, porBoton ? 1 - visto : 0), 1);
        const eventos = [{ tipo: 'fragmento_visto', video_id: id, fragmento_id: f.id, valor: Math.round(visto * 100) / 100 }];
        if (porBoton || saltado >= 0.25) eventos.push({ tipo: 'salto_video', video_id: id, fragmento_id: f.id, valor: Math.round(Math.max(saltado, 0.01) * 100) / 100 });
        this.enviarEventos(eventos, alCerrar);
      },

      // Si cierra la página a mitad de una sección, también cuenta.
      alSalir() {
        if (this.fase === 'leccion' && this.actual?.tipo === 'video' && this.local) this.reportarSeccion(this.actual.i, false, true);
        // Si sale con el reto abierto (enlace «Mi montaña», atrás, cerrar la pestaña…), se cierra en
        // el servidor: si no, el Profesor no respondería hasta que caducase (45 min).
        if ((this.fase === 'reto' && !this.correccion?.ok) || this.fase === 'test') navigator.sendBeacon?.('/api/ia/evaluacion/cerrar');
      },
      teclado(e) {
        if (this.fase !== 'leccion' || this.actual?.tipo !== 'video' || !this.local || this.chat) return;
        if (e.target.closest('input, textarea')) return;
        if (e.key === ' ' || e.key === 'k') { e.preventDefault(); this.alternar(); }
        if (e.key === 'ArrowRight') this.saltar(10);
        if (e.key === 'ArrowLeft') this.saltar(-10);
      },

      // ---------- Pregunta de la sección ----------
      responder(j) {
        if (this.elegida !== null) return;
        this.elegida = j;
        const acierto = j === this.frag.pregunta.correcta;
        this.respondidas[this.actual.i] = acierto;
        this.enviarEventos([{ tipo: 'respuesta_fragmento', video_id: id, fragmento_id: this.frag.id, valor: acierto ? 1 : 0 }]);
      },

      lineasCodigo(d) { return (d.codigo || '').split('\n'); },
      notaDeLinea(d, n) { return (d.notas || []).find(x => x.linea === n); },

      async completar() {
        const yaEstaba = this.v.completado;
        const r = await api(`/videos/${encodeURIComponent(id)}/visto`, { metodo: 'POST' });
        if (r.ok) this.v.completado = true;
        this.xpGanado = (yaEstaba ? 0 : 50) + this.aciertos * 10;
        try { localStorage.removeItem(`leccion-${id}`); } catch { /* sin almacenamiento */ }
        const a = await api('/actividad');
        if (a.ok) this.actividad = a.datos;
      },

      enviarEventos(eventos, alCerrar = false) {
        if (alCerrar && navigator.sendBeacon) {
          navigator.sendBeacon('/api/ia/eventos', new Blob([JSON.stringify({ eventos })], { type: 'application/json' }));
          return;
        }
        api('/ia/eventos', { metodo: 'POST', datos: { eventos } });
      },

      // ---------- Test previo (HU4, corregido en el servidor) ----------
      async empezarTest() {
        this.error = '';
        const r = await api('/videos/' + encodeURIComponent(id) + '/test');
        if (!r.ok) { this.error = r.error; return; }
        this.preguntas = r.datos.preguntas;
        this.respuestas = this.preguntas.map(() => null);
        this.pasoTest = 0;
        this.resultado = null;
        this.fase = 'test';
      },

      async siguienteTest() {
        if (this.pasoTest < this.preguntas.length - 1) { this.pasoTest++; return; }
        this.enviando = true;
        const r = await api('/videos/' + encodeURIComponent(id) + '/test', { metodo: 'POST', datos: { respuestas: this.respuestas } });
        this.enviando = false;
        if (!r.ok) { this.error = r.error; return; }
        this.resultado = r.datos;
        if (r.datos.aprobado) this.v.completado = true;
        this.fase = 'resultado';
      },

      // ---------- Mini reto (HU9) ----------
      async abrirReto() {
        this.error = '';
        this.$refs.reproductor?.pause();
        const r = await api('/ia/reto/' + encodeURIComponent(id));
        if (!r.ok) { this.error = r.error; return; }
        this.reto = r.datos;
        this.correccion = null;
        this.fase = 'reto';
        window.scrollTo({ top: 0 });
      },

      async corregirReto() {
        this.corrigiendo = true;
        // Reto del módulo: lo corrige el servidor y, si aprueba, el módulo puede completarse.
        const r = await api(`/cursos/${encodeURIComponent(this.curso)}/modulos/${this.v.modulo_id}/reto`,
                            { metodo: 'POST', datos: { respuesta: this.respuestaReto } });
        this.corrigiendo = false;
        if (!r.ok) { this.error = r.error; return; }
        this.correccion = r.datos;
      },

      async salirReto() {
        if (!this.correccion?.ok) await api('/ia/evaluacion/cerrar', { metodo: 'POST' });
        this.fase = this.maxPaso > 0 ? 'leccion' : 'inicio';
      },

      // ---------- Profesor IA (HU5) ----------
      abrirDuda() {
        this.$refs.reproductor?.pause();
        this.chat = true;
        this.$nextTick(() => document.getElementById('vid-duda')?.focus());
      },

      preguntarSugerencia(texto) {
        this.duda = texto;
        this.enviarDuda();
      },

      // Editor del mini reto: el tabulador mete 4 espacios en vez de saltar al botón.
      tabular(e) {
        const t = e.target;
        const inicio = t.selectionStart;
        this.respuestaReto = this.respuestaReto.slice(0, inicio) + '    ' + this.respuestaReto.slice(t.selectionEnd);
        this.$nextTick(() => { t.selectionStart = t.selectionEnd = inicio + 4; });
      },

      async enviarDuda() {
        const texto = this.duda.trim();
        if (texto.length < 2 || this.pensando) return;
        this.mensajes.push({ de: 'alumno', texto });
        this.duda = '';
        this.pensando = true;
        const segundo = this.fase === 'leccion' && this.frag ? Math.max(this.tiempo, this.frag.inicio_s) : 0;
        const r = await api('/ia/profesor', { metodo: 'POST', datos: { duda: texto, video_id: id, segundo, consulta_previa_ids: this.consultas.slice(-3) } });
        this.pensando = false;
        if (!r.ok) { this.mensajes.push({ de: 'ia', html: markdownSeguro(r.error) }); return; }
        const d = r.datos;
        if (!d.ok) { this.mensajes.push({ de: 'ia', html: markdownSeguro(d.respuesta || AVISOS_PROFESOR[d.motivo] || 'No he podido responder.') }); return; }
        if (d.consulta_id) this.consultas.push(d.consulta_id);
        if (d.cupo) this.cupo = d.cupo.restantes;
        const quitados = d.privacidad?.datos_quitados || [];
        this.mensajes.push({
          de: 'ia', html: markdownSeguro(d.respuesta),
          nota: [quitados.length ? `Antes de preguntar a la IA se quitó: ${quitados.join(', ')}.` : '',
                 d.avisar_tutor ? 'He avisado a tu tutor para que te eche una mano.' : ''].filter(Boolean).join(' '),
        });
        this.$nextTick(() => { const l = this.$refs.chatLista; if (l) l.scrollTop = l.scrollHeight; });
      },
    };
  }

  raiz.pantallaVideo = pantallaVideo;
  raiz.HU3Leccion = { construirPasos, videoReto };
})(globalThis);

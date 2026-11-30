// Panel del tutor (HU8): analítica del curso (código, al momento y gratis) e informe semanal
// del Analizador (IA). Acceso con la clave de tutor (X-Token-Tutor) hasta que exista el rol.
(function (raiz) {
  const escapar = t => String(t ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  function panelTutor() {
    const guardada = (() => { try { return sessionStorage.getItem('tutor-token') || ''; } catch { return ''; } })();
    return {
      token: guardada, clave: '', pestana: 'analitica', error: '',
      analitica: null, alertas: [], videoId: '', alumnos: [], alumnoSel: '',
      informe: null, cargandoInforme: false, alias_: {},
      lectura: null, cargandoLectura: false,
      nombreGrafica: { retencion: 'Retención', fallo: 'Fallo', actividad: 'Actividad' },
      tipHtml: '', tipX: 0, tipY: 0,
      nombreAlerta: { rojo: 'Rojo', ambar: 'Ámbar', verde: 'Verde' },

      async pedir(ruta, opciones = {}) {
        const r = await fetch('/api/ia' + ruta, { ...opciones, headers: { 'X-Token-Tutor': this.token } });
        if (r.status === 401 || r.status === 403 || r.status === 503) { this.salir(); throw new Error('Clave de tutor no válida.'); }
        if (!r.ok) throw new Error('No se pudieron cargar los datos.');
        return r.status === 204 ? null : r.json();
      },
      iniciar() {
        // ?alumno=<id> abre directamente las estadísticas de ese alumno.
        this.alumnoSel = new URLSearchParams(raiz.location?.search || '').get('alumno') || '';
        if (this.token) this.cargarAnalitica();
      },
      entrar() {
        this.token = this.clave.trim();
        try { sessionStorage.setItem('tutor-token', this.token); } catch { /* sin almacenamiento */ }
        this.cargarAnalitica();
      },
      salir() {
        this.token = ''; this.informe = null; this.analitica = null; this.lectura = null;
        try { sessionStorage.removeItem('tutor-token'); } catch { /* sin almacenamiento */ }
      },

      async cargarAnalitica() {
        this.error = '';
        try {
          this.analitica = null;
          const filtro = this.alumnoSel ? `?alumno_id=${encodeURIComponent(this.alumnoSel)}` : '';
          const [a, al] = await Promise.all([this.pedir('/tutor/analitica' + filtro), this.pedir('/tutor/alertas')]);
          if (!this.alumnos.length) {
            const r = await fetch('/api/tutor/alumnos', { headers: { 'X-Token-Tutor': this.token } });
            if (r.ok) this.alumnos = (await r.json()).alumnos;
          }
          this.analitica = a;
          this.alertas = al.alertas;
          // Por defecto, el vídeo con más datos.
          const conDatos = [...a.videos].sort((x, y) => (y.respondieron + y.saltos * 2) - (x.respondieron + x.saltos * 2));
          this.videoId = conDatos[0]?.id || '';
        } catch (e) { this.error = e.message; }
      },
      // El Analizador interpreta las gráficas del grupo (GET /api/ia/tutor/analitica/lectura).
      async cargarLectura(regenerar = false) {
        this.cargandoLectura = true; this.error = '';
        try {
          this.lectura = await this.pedir('/tutor/analitica/lectura' + (regenerar ? '?regenerar=true' : ''));
        } catch (e) { this.error = e.message; }
        this.cargandoLectura = false;
      },
      abrirInforme() {
        this.pestana = 'informe';
        if (!this.informe) this.cargarInforme();
      },
      async cargarInforme(regenerar = false) {
        this.cargandoInforme = true; this.error = '';
        try {
          this.informe = await this.pedir('/tutor/informe' + (regenerar ? '?regenerar=true' : ''));
          this.informe.fichas.forEach((f, i) => { this.alias_[f.alumno_id] = `Alumno ${String.fromCharCode(65 + (i % 26))}`; });
        } catch (e) { this.error = e.message; }
        this.cargandoInforme = false;
      },
      verAlumno(id) {
        this.alumnoSel = id;
        this.pestana = 'analitica';
        this.cargarAnalitica();
        raiz.scrollTo?.({ top: 0, behavior: 'smooth' });
      },
      async atender(a) {
        await this.pedir(`/tutor/alertas/${encodeURIComponent(a.id)}/atendida`, { method: 'POST' });
        this.alertas = this.alertas.filter(x => x.id !== a.id);
      },

      // ---------- Datos derivados para las gráficas ----------
      get maxActivos() { return Math.max(1, ...(this.analitica?.diario || []).map(d => d.activos)); },
      get maxDudas() { return Math.max(1, ...(this.analitica?.conceptos_dudas || []).map(c => c.dudas)); },
      get video() { return this.analitica?.videos.find(v => v.id === this.videoId) || null; },
      get videosConFallo() {
        return (this.analitica?.videos || []).filter(v => v.fallo_pct !== null).sort((a, b) => b.fallo_pct - a.fallo_pct).slice(0, 8);
      },
      get peorSeccion() {
        const s = (this.video?.secciones || []).filter(x => x.visto_medio_pct !== null).sort((a, b) => a.visto_medio_pct - b.visto_medio_pct)[0];
        return s && s.visto_medio_pct < 75 ? `La sección que menos se ve es «${s.titulo}»: ${s.visto_medio_pct} % de media y ${s.saltos} saltos.` : '';
      },
      get fichasOrdenadas() {
        const orden = { rojo: 0, ambar: 1, verde: 2 };
        return [...(this.informe?.fichas || [])].sort((a, b) => orden[a.alerta] - orden[b.alerta]);
      },

      // ---------- Formato ----------
      pct(v) { return v === null || v === undefined ? '—' : `${v} %`; },
      alias(id) { return this.alias_[id] || 'Alumno'; },
      // El tutor ve el nombre; la IA nunca lo ha visto (solo alias).
      nombre(id) { return this.alumnos.find(a => a.id === id)?.nombre || this.alias(id); },
      // La IA escribe alias (A1, A2…); aquí, en el panel del tutor, se cambian por el nombre.
      conNombres(texto) {
        const mapa = this.informe?.alias || {};
        return String(texto ?? '').replace(/\bA(\d+)\b/g, (todo, n) => (mapa[`A${n}`] ? this.nombre(mapa[`A${n}`]) : todo));
      },
      fecha(t) { return t ? new Date(typeof t === 'number' ? t * 1000 : t).toLocaleString('es-ES', { dateStyle: 'short', timeStyle: 'short' }) : ''; },
      fechaCorta(d) { return new Date(d + 'T12:00').toLocaleDateString('es-ES', { weekday: 'long', day: 'numeric', month: 'short' }); },
      diaSemana(d) { return 'DLMXJVS'[new Date(d + 'T12:00').getDay()]; },
      fragmento(id) {
        const d = this.informe.contenido.datos.fragmentos.find(x => x.fragmento_id === id) || {};
        return `${d.video || ''} › ${d.fragmento || id}`;
      },
      cifras(id) {
        const d = this.informe.contenido.datos.fragmentos.find(x => x.fragmento_id === id) || {};
        return `Fallo ${d.fallo_pct || 0} % de ${d.respondieron || 0} · ${d.dudas || 0} dudas · ${d.saltos || 0} saltos` +
               (d.visto_medio_pct !== null && d.visto_medio_pct !== undefined ? ` · se ve el ${d.visto_medio_pct} %` : '');
      },

      // ---------- Tooltip ----------
      tip(html) { this.tipHtml = html.replace(/<(?!\/?(strong|br)>)/g, '&lt;'); },
      tipOff() { this.tipHtml = ''; },
      moverTip(e) {
        if (!this.tipHtml) return;
        this.tipX = Math.min(e.clientX + 14, (raiz.innerWidth || 800) - 240);
        this.tipY = e.clientY + 14;
      },
      escapar,
    };
  }

  raiz.panelTutor = panelTutor;
})(globalThis);

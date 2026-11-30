// Repaso con tarjetas (HU7, Modo 4G). Las tarjetas de las lecciones completadas se guardan en
// el dispositivo para repasar sin conexión; los resultados se envían a /api/ia/eventos (por lotes)
// cuando vuelve la conexión.
(function (raiz) {
  const MAZO = 'repaso-mazo';
  const PENDIENTES = 'repaso-pendientes';
  const POR_SESION = 10;

  function leer(clave, porDefecto) {
    try { return JSON.parse(raiz.localStorage.getItem(clave)) ?? porDefecto; } catch { return porDefecto; }
  }
  function escribir(clave, valor) {
    try { raiz.localStorage.setItem(clave, JSON.stringify(valor)); } catch { /* sin almacenamiento */ }
  }

  function barajar(lista, azar = Math.random) {
    const copia = [...lista];
    for (let i = copia.length - 1; i > 0; i--) {
      const j = Math.floor(azar() * (i + 1));
      [copia[i], copia[j]] = [copia[j], copia[i]];
    }
    return copia;
  }

  function pantallaRepaso() {
    return {
      cargando: true, sinConexion: !raiz.navigator?.onLine, mazo: [], cola: [], actual: null, girada: false,
      sabidas: 0, repasadas: 0, terminado: false, pendientes: leer(PENDIENTES, []).length,

      async iniciar() {
        raiz.addEventListener?.('online', () => { this.sinConexion = false; this.enviarPendientes(); });
        raiz.addEventListener?.('offline', () => { this.sinConexion = true; });
        await this.cargarMazo();
        this.enviarPendientes();
        this.nuevaSesion();
        this.cargando = false;
      },

      async cargarMazo() {
        const cat = await raiz.api('/catalogo');
        if (cat.status === 401) { raiz.location.href = '/login.html'; return; }
        if (!cat.ok) { this.mazo = leer(MAZO, []); this.sinConexion = true; return; }
        const videos = cat.datos.modulos.flatMap(m => m.videos);
        const estados = await Promise.all(videos.map(v => raiz.api(`/videos/${encodeURIComponent(v.id)}`)));
        this.mazo = videos.filter((v, i) => estados[i].ok && estados[i].datos.completado)
          .flatMap(v => (v.tarjetas || []).map(t => ({ ...t, video_id: v.id, video: v.titulo })));
        escribir(MAZO, this.mazo);
      },

      nuevaSesion() {
        this.cola = barajar(this.mazo).slice(0, POR_SESION);
        this.sabidas = 0;
        this.repasadas = 0;
        this.terminado = false;
        this.siguiente();
      },

      siguiente() {
        this.girada = false;
        this.actual = this.cola.shift() || null;
        if (!this.actual && this.mazo.length) this.terminado = true;
      },

      responder(sabia) {
        const t = this.actual;
        if (!t) return;
        this.repasadas++;
        if (sabia) this.sabidas++;
        else if (!t.repetida) this.cola.push({ ...t, repetida: true });   // vuelve al final una vez
        const pendientes = leer(PENDIENTES, []);
        pendientes.push({ tipo: 'tarjeta', video_id: t.video_id, valor: sabia ? 1 : 0 });
        escribir(PENDIENTES, pendientes);
        this.pendientes = pendientes.length;
        if (!this.sinConexion) this.enviarPendientes();
        this.siguiente();
      },

      async enviarPendientes() {
        const pendientes = leer(PENDIENTES, []);
        if (!pendientes.length) return;
        const r = await raiz.api('/ia/eventos', { metodo: 'POST', datos: { eventos: pendientes.slice(0, 100) } });
        if (r.ok) {
          escribir(PENDIENTES, pendientes.slice(100));
          this.pendientes = Math.max(0, pendientes.length - 100);
        } else if (r.status === 0) {
          this.sinConexion = true;
        }
      },

      get progreso() {
        const total = this.repasadas + this.cola.length + (this.actual ? 1 : 0);
        return total ? Math.round(this.repasadas / total * 100) : 0;
      },
    };
  }

  raiz.pantallaRepaso = pantallaRepaso;
  raiz.HU7Repaso = { barajar };
})(globalThis);

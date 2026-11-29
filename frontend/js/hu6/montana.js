(function (raiz) {
  const base = { x: 180, y: 625 };
  const cima = { x: 180, y: 105 };
  const puntos = raiz.HU6Datos.modulos;

  function posicionDe(progreso) {
    const actual = progreso.modulos.find(modulo => modulo.estado === 'actual');
    return actual ? puntos.find(punto => punto.id === actual.id) : cima;
  }

  function caminoHasta(progreso, posicion) {
    const completados = progreso.modulos.filter(modulo => modulo.estado === 'completado').length;
    const visitados = [base, ...puntos.slice(0, completados)];
    if (completados === 4) visitados.push(cima);
    else visitados.push(posicion || puntos[completados]);
    return visitados.map((punto, indice) => `${indice ? 'L' : 'M'}${punto.x} ${punto.y}`).join(' ');
  }

  function pantallaMontana() {
    return {
      servicio: raiz.HU6Servicio.crearDemo(),
      escenarios: raiz.HU6Datos.escenarios,
      puntos,
      escenario: 'avance',
      progreso: null,
      cargando: true,
      error: '',
      aviso: '',
      vista: 'montana',
      detalle: null,
      hoja: null,
      moviendo: false,
      guardando: '',
      pos: { x: 250, y: 450 },
      caminoRecorrido: '',
      movimientoReducido: false,

      async iniciar() {
        this.movimientoReducido = Boolean(raiz.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
        this.cargando = true;
        this.error = '';
        try {
          const progreso = await this.servicio.leerProgreso('python');
          if (progreso.ok === false) throw new Error(progreso.error);
          this.aplicarProgreso(progreso);
        } catch {
          this.error = 'No se pudo mostrar la montaña. Inténtalo de nuevo.';
        }
        this.cargando = false;
      },

      aplicarProgreso(progreso) {
        this.progreso = progreso;
        const destino = posicionDe(progreso);
        this.pos = { x: destino.x, y: destino.y };
        this.caminoRecorrido = caminoHasta(progreso, this.pos);
      },

      async cambiarEscenario() {
        this.servicio.elegirEscenario(this.escenario);
        this.detalle = null;
        this.hoja = null;
        this.aviso = '';
        this.vista = 'montana';
        await this.iniciar();
      },

      get completados() {
        return this.progreso?.modulos.filter(modulo => modulo.estado === 'completado').length || 0;
      },

      get actual() {
        return this.progreso?.modulos.find(modulo => modulo.estado === 'actual') || null;
      },

      get ariaProgreso() {
        if (!this.progreso) return 'Progreso del curso, cargando';
        if (this.progreso.insignia) return 'Progreso del curso: cima alcanzada, 4 de 4 módulos completados';
        return `Progreso del curso: módulo ${this.actual.id} de 4, ${this.actual.titulo}`;
      },

      modulo(id) { return this.progreso?.modulos.find(item => item.id === id); },
      objeto(id) { return this.progreso?.objetos.find(item => item.id === id); },
      equipado(id) { return Boolean(this.objeto(id)?.equipado); },
      nombreEstado(modulo) {
        if (modulo.estado === 'actual') return 'En curso';
        if (modulo.saltado) return 'Completado sin recompensa';
        return modulo.estado === 'completado' ? 'Completado' : 'Bloqueado';
      },

      seleccionarParada(id) {
        const modulo = this.modulo(id);
        if (!modulo || this.moviendo) return;
        if (modulo.estado === 'bloqueado') {
          this.aviso = 'Completa el módulo anterior para desbloquearlo';
          return;
        }
        this.aviso = '';
        this.detalle = modulo;
      },

      async simularCompletar(saltar = false) {
        if (this.moviendo || !this.actual) return;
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
          this.$nextTick?.(() => raiz.requestAnimationFrame?.(() => this.$refs?.tituloHoja?.focus()));
        } else {
          this.aviso = 'Módulo opcional saltado. Avanzas sin desbloquear su objeto.';
        }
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
        const resultado = await this.servicio.equipar(id, valor);
        if (resultado.ok) this.aplicarProgreso(resultado.nuevo);
        else this.aviso = resultado.error;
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
  raiz.HU6Camino = { posicionDe, caminoHasta };
})(globalThis);

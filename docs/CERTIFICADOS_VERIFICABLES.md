# Certificados verificables

Certificado de curso completado que una empresa puede comprobar por su cuenta: va firmado digitalmente por la academia y cualquiera puede verificar la firma con la clave pública. Convive con el certificado visual de [CERTIFICADO.md](CERTIFICADO.md), pensado para compartir; este sirve para demostrar que el curso se completó de verdad.

Código: `backend/app/certificados.py`. Tests: `tests/test_certificados.py`.

## Cómo funciona

- **Criterio para emitir:** tener aprobado el test final (HU10). Solo se puede abrir con todos los módulos completados, así que aprobarlo implica haber completado el curso. Se configura en `CRITERIOS`.
- **Quién lo emite:** el propio alumno, con su sesión. Nunca se emite a menores de edad. Si se pide dos veces, devuelve el mismo certificado.
- **Firma:** JWT con algoritmo EdDSA (Ed25519), sin caducidad. El payload solo lleva `jti` (el id, con formato `XXXX-XXXX`), `nombre`, `curso` y `fecha_emision`.
- **Datos guardados:** tabla `certificado` en PostgreSQL, con el JWT y una marca de revocado.
- **Verificación:** se comprueba la firma con la clave pública, que el id esté registrado y que no esté revocado.
- **Privacidad:** el JWT va firmado pero no cifrado, así que quien tenga el QR o el enlace ve el nombre y el curso, que es justo lo que se verifica. Nada de este flujo pasa por la IA.

## Claves

```bash
python scripts/generar_claves_certificado.py
```

Crea `claves/certificado_privada.pem` y `claves/certificado_publica.pem`. La carpeta `claves/` está en `.gitignore` y Docker la monta en el backend en solo lectura. Si ya existen, no las sobrescribe: cambiarlas invalida todos los certificados emitidos. En lugar del archivo también se puede pasar la clave en la variable `CERT_CLAVE_PRIVADA` (PEM).

`BASE_URL` (en `.env`) es la URL pública que va en el QR y en LinkedIn. Por defecto es `http://localhost:8080`.

## Endpoints

| Método y ruta | Qué hace |
|---|---|
| `POST /api/certificados/emitir` | Emite el certificado del alumno de la sesión (409 si no cumple el criterio) |
| `GET /api/certificados` | Certificados del alumno de la sesión, con sus URL y la de LinkedIn |
| `GET /api/certificados/{id}/pdf` | PDF con QR a `/verificar/{id}` (solo para su alumno) |
| `GET /verificar?t=<JWT>` | Página para móvil: «Certificado válido» en verde o «no válido o manipulado» en rojo |
| `GET /verificar/{id}` | La misma página, buscando el JWT guardado de ese id |
| `GET /api/verificar?t=<JWT>` | JSON para empresas: `{"valido", "motivo", "datos"}` |
| `GET /.well-known/certificados-pubkey` | Clave pública en formato PEM |

En la app, el alumno llega desde **Mis cursos → Mis certificados** (`certificados.html`): ahí puede descargar el PDF, abrir la verificación o pulsar **Añadir a LinkedIn**, que abre el formulario de certificaciones de LinkedIn ya relleno.

## Guion de la demo

```bash
docker compose exec backend python /ia/scripts/demo_certificado.py
```

El script crea la alumna de demo con el curso completado, emite su certificado e imprime la URL válida, una URL manipulada (con un carácter cambiado en el payload), la URL corta, la de LinkedIn, la del JSON y el usuario y la contraseña. Cada ejecución vuelve a crear la alumna con un id nuevo, así que conviene ejecutarlo una sola vez, justo antes de presentar.

1. En el móvil, entra con ese usuario y ve a **Mis certificados → Descargar PDF**.
2. Escanea el QR: sale en verde.
3. Abre la URL manipulada: sale en rojo.
4. Pulsa **Añadir a LinkedIn**.
5. Para revocarlo, ejecuta `docker compose exec backend python /ia/scripts/demo_certificado.py --revocar <id>` y vuelve a escanear: sale en rojo, con el motivo.

## Abrirlo desde el móvil

- **Túnel HTTPS (cloudflared):**
  1. Arranca el túnel con `docker compose --profile tunel up -d tunel`.
  2. Copia la URL que aparece en `docker compose logs tunel`, del tipo `https://xxxx.trycloudflare.com`.
  3. Ponla en `BASE_URL` en el `.env`.
  4. Recrea el backend con `docker compose up -d backend`.
  5. Ejecuta el script de demo.

  La URL cambia cada vez que arranca el túnel. Para apagarlo: `docker compose --profile tunel down`.
- **Si la red bloquea el túnel:** cloudflared necesita el puerto 7844, que la red de clase bloqueaba. Hay dos salidas: conectar el portátil al hotspot del móvil, o usar `BASE_URL=http://<IP-del-portátil>:8080` con el móvil en la misma wifi.

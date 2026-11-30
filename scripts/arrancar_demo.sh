#!/usr/bin/env bash
# Arranca 480 Academy para la demo con la IA real (Scaleway, París).
#
#   scripts/arrancar_demo.sh            arranca (y siembra la demo si la base de datos está vacía)
#   scripts/arrancar_demo.sh --limpia   borra la base de datos y vuelve a sembrar la demo
#   scripts/arrancar_demo.sh --tunel    además abre el túnel HTTPS para el móvil
#
# La clave de Scaleway solo vive en .env (en .gitignore). Este script nunca la imprime.
# Sembrar la demo con la IA real hace unas 13 llamadas: ~0,015 €.
set -euo pipefail
cd "$(dirname "$0")/.."

LIMPIA=0; TUNEL=0
for a in "$@"; do
  case "$a" in
    --limpia) LIMPIA=1 ;;
    --tunel) TUNEL=1 ;;
    *) echo "Opción desconocida: $a"; exit 2 ;;
  esac
done

# 1. .env: se crea a partir de .env.example con contraseñas aleatorias
if [ ! -f .env ]; then
  cp .env.example .env
  pw=$(python3 -c "import secrets; print(secrets.token_urlsafe(18))")
  tk=$(python3 -c "import secrets; print(secrets.token_urlsafe(18))")
  python3 - "$pw" "$tk" <<'PY'
import pathlib, sys
p = pathlib.Path(".env")
t = p.read_text()
t = t.replace("POSTGRES_PASSWORD=cambia_esta_contrasena", f"POSTGRES_PASSWORD={sys.argv[1]}")
t = t.replace("IA_TOKEN_TUTOR=\n", f"IA_TOKEN_TUTOR={sys.argv[2]}\n")
p.write_text(t)
PY
  chmod 600 .env
  echo "Creado .env con contraseñas nuevas."
  LIMPIA=1
fi

if ! grep -Eq '^SCW_SECRET_KEY=.+' .env; then
  echo "Falta la clave de Scaleway. Pégala en .env, en la línea SCW_SECRET_KEY=, guarda y vuelve a lanzar este script."
  open -e .env 2>/dev/null || true
  exit 1
fi
if grep -Eq '^IA_MODO=simulado' .env; then
  echo "IA_MODO=simulado en .env: déjalo vacío para usar la IA real."; exit 1
fi

# 2. Apaga la pila simulada de pruebas si está encendida (ocupa el puerto 8080)
docker compose -p app down >/dev/null 2>&1 || true

# 3. Arranca
if [ "$LIMPIA" = 1 ]; then docker compose down -v >/dev/null 2>&1 || true; fi
docker compose up -d --build

echo -n "Esperando a la API"
for _ in $(seq 1 60); do
  if curl -fs http://localhost:8080/api/ia/estado >/dev/null 2>&1; then break; fi
  echo -n "."; sleep 2
done
echo
modo=$(curl -fs http://localhost:8080/api/ia/estado | python3 -c "import json,sys; print(json.load(sys.stdin)['modo'])")
if [ "$modo" != "scaleway" ]; then
  echo "La IA está en modo '$modo', no en Scaleway. Revisa SCW_SECRET_KEY en .env."; exit 1
fi
echo "IA real activa: Scaleway (París)."

# 4. Datos de la demo: con --limpia, o si aún no existe la cuenta de la demo (base de datos nueva)
login=$(curl -s -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' \
  -d '{"email":"demo@480academy.es","password":"demo-480-academy"}' http://localhost:8080/api/auth/login)
if [ "$LIMPIA" = 1 ] || [ "$login" != "200" ]; then
  python3 scripts/preparar_demo.py
  docker compose exec -T backend python /ia/scripts/historia_demo.py
fi

# 5. Túnel HTTPS para el móvil
if [ "$TUNEL" = 1 ]; then
  docker compose --profile tunel up -d tunel
  echo -n "Esperando la URL del túnel"
  for _ in $(seq 1 30); do
    url=$(docker compose logs tunel 2>/dev/null | grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' | tail -1 || true)
    [ -n "$url" ] && break; echo -n "."; sleep 2
  done
  echo; echo "Móvil: ${url:-no se ha obtenido la URL, mira: docker compose logs tunel}"
fi

echo
echo "Listo:   http://localhost:8080"
echo "Alumno:  demo@480academy.es  /  demo-480-academy"
echo "Tutor:   http://localhost:8080/tutor.html  (token: grep IA_TOKEN_TUTOR .env)"
echo "Gasto:   curl -s -H \"X-Token-Tutor: \$(grep ^IA_TOKEN_TUTOR= .env | cut -d= -f2-)\" http://localhost:8080/api/ia/coste"

#!/usr/bin/env bash
# Configura el launcher de FIFA 13 Históricos en esta PC (se hace UNA vez). Después todo se actualiza solo.
#   bash configurar.sh            (desde la carpeta del launcher, bajada de GitHub o de Backblaze)
# Necesita antes: ~/.local/share/fifa13-historicos/config/b2.env y config/restic-clave (las llaves).
set -euo pipefail
B="${FIFA13H_BASE:-$HOME/.local/share/fifa13-historicos}"; AQUI="$(cd "$(dirname "$0")" && pwd)"
[ "$(id -u)" != 0 ] || { echo "Ejecutalo sin sudo."; exit 1; }
mkdir -p "$B/config"
for f in b2.env restic-clave; do      # las llaves pueden venir en llaves/, al lado de este archivo
  if [ -s "$AQUI/llaves/$f" ]; then install -m600 "$AQUI/llaves/$f" "$B/config/$f"; fi
done
[ -s "$B/config/b2.env" ] && [ -s "$B/config/restic-clave" ] || { echo "Faltan las llaves en $B/config/ (b2.env y restic-clave): poné la carpeta llaves/ al lado de este archivo."; exit 1; }
chmod 700 "$B/config"; chmod 600 "$B/config/"*
echo "1/4 Copiando el launcher a $B/bin..."
mkdir -p "$B/bin"
for f in fifa13-launcher motor.py arranque.sh abrir.sh instalador.py restic configurar.sh; do
  if [ ! "$AQUI/$f" -ef "$B/bin/$f" ]; then install -m755 "$AQUI/$f" "$B/bin/$f.nuevo"; mv -f "$B/bin/$f.nuevo" "$B/bin/$f"; fi
done
echo "2/4 Armando el espejo con lo que ya está instalado (para no bajar 8 GB de nuevo)..."
python3 "$B/bin/motor.py" sembrar
echo "3/4 Bajando e instalando la última versión (solo lo que cambió)..."
python3 "$B/bin/motor.py" actualizar | while read -r o resto; do
  case "$o" in PROGRESO) printf '\r  %s   ' "$resto";; LISTO) echo; echo "  listo: $(cat "$B/instalada")";; ERROR) echo; echo "  ERROR: $resto"; exit 1;; esac
done
echo "4/4 Poniendo el launcher antes del juego en Lutris (el acceso de Steam queda igual)..."
python3 "$B/bin/motor.py" lutris poner
echo
echo "Listo. Abrí FIFA 13 como siempre (modo juego de Steam): antes del juego aparece el launcher."
echo "Para sacarlo:  python3 $B/bin/motor.py lutris quitar"

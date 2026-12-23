#!/usr/bin/env bash
# Acceso "FIFA 13 Históricos" (menú y escritorio). La primera vez muestra el launcher, que baja e instala el parche, y lo deja puesto en
# Lutris; después abre el juego por Lutris, como siempre. Lo que pasa queda en launcher.log e instalar.log.
B="${FIFA13H_BASE:-$HOME/.local/share/fifa13-historicos}"
exec >> "$B/instalar.log" 2>&1
echo "=== $(date '+%F %T')"
exec 9> "$B/.abrir"; flock -n 9 || exit 0           # doble clic repetido: uno solo
aviso() { echo "$1"; for v in "kdialog --title FIFA13 --error" "zenity --error --title FIFA13 --text" "notify-send FIFA13"; do command -v "${v%% *}" >/dev/null && { $v "$1"; return; }; done; }
if [ ! -s "$B/instalada" ]; then
  "$B/bin/fifa13-launcher" -- python3 "$B/bin/motor.py" >> "$B/launcher.log" 2>&1 9>&-
  [ -s "$B/instalada" ] || exit 1                    # el launcher ya mostró por qué no se pudo
  touch "$B/saltear-una-vez"                         # recién instalado: que no vuelva a aparecer antes del juego
fi
python3 "$B/bin/motor.py" lutris poner || { aviso "No se pudo poner el launcher en Lutris. Mirá $B/instalar.log"; exit 1; }
URL="$(python3 "$B/bin/motor.py" lanzable | head -1)"
[ -n "$URL" ] || { aviso "FIFA 13 no está en Lutris."; exit 1; }
if command -v lutris >/dev/null; then exec lutris "$URL" 9>&-; else exec flatpak run net.lutris.Lutris "$URL" 9>&-; fi

#!/usr/bin/env bash
# Instala FIFA 13 Históricos en Linux. Se corre una sola vez, como usuario común (sin sudo):
#   curl -fsSL https://raw.githubusercontent.com/AngeloAscheri/fifa13-launcher/main/instalar.sh | bash
# Termina enseguida: deja abierta la ventana del launcher, que baja el parche (8 GB), lo instala y abre el juego.
# Sin escritorio (SSH), o con FIFA13H_TERMINAL=1, hace todo en la terminal y tarda lo que tarde la descarga.
set -euo pipefail
main() {
  [ "$(id -u)" != 0 ] || { echo "Corrélo sin sudo."; exit 1; }
  export FIFA13H_BASE="${FIFA13H_BASE:-$HOME/.local/share/fifa13-historicos}"
  local B="$FIFA13H_BASE" T; T="$(mktemp -d)"; trap "rm -rf '$T'" EXIT
  local U="${FIFA13H_PAQUETE:-https://github.com/AngeloAscheri/fifa13-launcher/releases/latest/download/FIFA13-Launcher-Linux.tar.gz}"
  echo "Bajando el launcher..."
  curl -fsSL "$U" | tar xz -C "$T"
  local D="$T/FIFA13-Launcher-Linux" f
  python3 "$D/motor.py" lanzable > "$T/juego" || exit 1             # dice qué falta si el juego no está en Lutris
  [ -s "$B/config/restic-clave" ] || python3 "$D/motor.py" llaves
  if [ -n "${FIFA13H_TERMINAL:-}" ] || [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then bash "$D/configurar.sh" < /dev/null; return; fi
  mkdir -p "$B/bin"
  for f in "$D"/*; do
    [ -f "$f" ] || continue; f="${f##*/}"; [ "$f" != llaves.cif ] || continue
    install -m755 "$D/$f" "$B/bin/$f.nuevo"; mv -f "$B/bin/$f.nuevo" "$B/bin/$f"
  done
  local E="FIFA13-Historicos.desktop" A; A="${XDG_DATA_HOME:-$HOME/.local/share}/applications"; mkdir -p "$A"
  printf '%s\n' "[Desktop Entry]" "Type=Application" "Name=FIFA 13 Históricos" "Comment=Actualiza el parche y abre el juego" \
    "Exec=\"$B/bin/abrir.sh\"" "Icon=$(sed -n 2p "$T/juego")" "Categories=Game;" "Terminal=false" > "$A/$E"
  chmod +x "$A/$E"
  local X; X="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
  if [ -d "$X" ] && [ "$X" != "$HOME" ]; then install -m755 "$A/$E" "$X/$E"; fi
  setsid -f "$B/bin/abrir.sh" < /dev/null > /dev/null 2>&1
  echo "Listo: se abrió el launcher. Baja el parche, lo instala y abre el juego; no hace falta esperar acá."
  echo "La próxima vez entrá desde \"FIFA 13 Históricos\" (menú o escritorio), o como siempre desde Lutris o Steam."
}
main

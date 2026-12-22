#!/usr/bin/env bash
# Instala el launcher de FIFA 13 Históricos en Linux (FIFA 13 tiene que estar en Lutris). Se corre una sola vez:
#   curl -fsSL https://raw.githubusercontent.com/AngeloAscheri/fifa13-launcher/main/instalar.sh | bash
set -euo pipefail
main() {
  [ "$(id -u)" != 0 ] || { echo "Corrélo sin sudo."; exit 1; }
  local T; T="$(mktemp -d)"; trap "rm -rf '$T'" EXIT
  local U="${FIFA13H_PAQUETE:-https://github.com/AngeloAscheri/fifa13-launcher/releases/latest/download/FIFA13-Launcher-Linux.tar.gz}"
  echo "Bajando el launcher..."
  curl -fsSL "$U" | tar xz -C "$T"
  local D="$T/FIFA13-Launcher-Linux" C
  if [ ! -s "${FIFA13H_BASE:-$HOME/.local/share/fifa13-historicos}/config/restic-clave" ]; then
    while :; do
      read -rp "Pegá el código que te pasaron: " C < "${FIFA13H_TTY:-/dev/tty}" || exit 1
      FIFA13H_CODIGO="$C" python3 "$D/motor.py" codigo entorno && break
    done
  fi
  bash "$D/configurar.sh" < /dev/null
}
main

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
  local D="$T/FIFA13-Launcher-Linux"
  if [ ! -s "${FIFA13H_BASE:-$HOME/.local/share/fifa13-historicos}/config/restic-clave" ]; then
    python3 "$D/motor.py" llaves
  fi
  bash "$D/configurar.sh" < /dev/null
}
main

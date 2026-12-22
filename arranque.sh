#!/usr/bin/env bash
# Lo llama Lutris antes de abrir FIFA 13 ("script antes de lanzar", esperando a que termine).
# Muestra el launcher (buscar / actualizar) y termina SIEMPRE con 0: el juego abre pase lo que pase.
B="${FIFA13H_BASE:-$HOME/.local/share/fifa13-historicos}"
L="$B/bin/fifa13-launcher"
[ -f "$B/launcher.log" ] && [ "$(stat -c %s "$B/launcher.log")" -gt 1048576 ] && mv -f "$B/launcher.log" "$B/launcher.log.1"
if [ -x "$L" ] && [ ! -e "$B/sin-launcher" ]; then
  echo "=== $(date '+%F %T')" >> "$B/launcher.log"
  "$L" -- python3 "$B/bin/motor.py" >> "$B/launcher.log" 2>&1
fi
exit 0

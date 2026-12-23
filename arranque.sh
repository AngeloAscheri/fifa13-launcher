#!/usr/bin/env bash
# Lo llama Lutris antes de abrir FIFA 13 ("script antes de lanzar", esperando a que termine).
# Muestra el launcher (buscar / actualizar) y termina SIEMPRE con 0: el juego abre pase lo que pase.
B="${FIFA13H_BASE:-$HOME/.local/share/fifa13-historicos}"
L="$B/bin/fifa13-launcher"
[ -f "$B/launcher.log" ] && [ "$(stat -c %s "$B/launcher.log")" -gt 1048576 ] && mv -f "$B/launcher.log" "$B/launcher.log.1"
if [ -e "$B/saltear-una-vez" ]; then rm -f "$B/saltear-una-vez"      # recién instalado con la ventana del launcher (abrir.sh)
elif [ -x "$L" ] && [ ! -e "$B/sin-launcher" ]; then
  echo "=== $(date '+%F %T')" >> "$B/launcher.log"
  "$L" -- python3 "$B/bin/motor.py" >> "$B/launcher.log" 2>&1
fi
# modo consola: un ayudante de fondo abre el teclado de Steam cuando el juego pide escribir (no hace nada en el escritorio)
[ -f "$B/bin/motor.py" ] && setsid -f python3 "$B/bin/motor.py" teclado </dev/null >/dev/null 2>&1
exit 0

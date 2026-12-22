# Launcher de FIFA 13 Históricos

Busca actualizaciones del parche antes de abrir FIFA 13, las instala y abre el juego. Funciona en Linux (Lutris, también en el
modo juego de Steam) y en Windows, con mando o teclado.

Acá está **solo el launcher**. No incluye el juego ni el parche, y necesita unas **llaves privadas** que se piden al autor.

## Instalar (una sola vez)
Hace falta FIFA 13 1.7 ya instalado y unos 14 GB libres. FIFA 13 tiene que estar cerrado.

**Windows**
1. Bajar `FIFA13-Launcher-Windows.zip` de [la última release](../../releases/latest) y extraerlo entero.
2. Poner la carpeta `llaves` (con `b2.env` y `restic-clave`) adentro, al lado de `CONFIGURAR.bat`.
3. Doble clic en `CONFIGURAR.bat`. Si no encuentra el juego: `CONFIGURAR.bat "D:\ruta\a\Game"`.
4. Abrir el juego con **FIFA 13 Historicos** del escritorio.

**Linux (Lutris)**
1. Bajar `FIFA13-Launcher-Linux.tar.gz` de [la última release](../../releases/latest) y extraerlo.
2. Poner la carpeta `llaves` adentro, al lado de `configurar.sh`.
3. `bash configurar.sh`. Si no encuentra el juego, escribir la ruta de la carpeta `Game` (la que tiene `fifa13.exe`) en
   `~/.local/share/fifa13-historicos/config/juego` y repetir.
4. Abrir el juego como siempre.

Si el parche ya estaba instalado, baja solo lo que cambió. Si no, la primera vez baja unos 8 GB.

## Usar
- Con versión nueva: **A** (o Enter) actualiza, **B** juega sin actualizar.
- Al día: el juego abre solo a los 3 segundos.
- El launcher se actualiza solo con cada versión del parche.

## Problemas
- Registros: `motor.log` y `launcher.log`, en `~/.local/share/fifa13-historicos/` o `%LOCALAPPDATA%\fifa13-historicos\`.
- Linux, saltear el launcher: crear el archivo `~/.local/share/fifa13-historicos/sin-launcher`.
- Linux, sacarlo: `python3 ~/.local/share/fifa13-historicos/bin/motor.py lutris quitar`.

## Componentes de terceros
Los paquetes incluyen [restic](https://github.com/restic/restic) (BSD 2-Clause); el de Windows, además,
[SDL2](https://libsdl.org) (zlib) y [Python](https://python.org) (PSF). Las letras son Noto Sans (SIL OFL).

Proyecto de aficionados, sin relación con EA Sports ni FIFA.

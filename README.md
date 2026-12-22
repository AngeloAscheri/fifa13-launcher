# FIFA 13 Históricos

Con esto instalás el parche y lo mantenés actualizado. Abrís el launcher, se fija si hay algo nuevo, lo baja y abre el juego.

**[Descargar la última versión](../../releases/latest)**

Antes de empezar necesitás:
- El FIFA 13 instalado (versión 1.7).
- 14 GB libres. La primera vez baja unos 8 GB.
- La carpeta `llaves`, que te la paso yo por privado. No la compartas.

## Windows 11

1. Bajá `FIFA13-Launcher-Windows.zip` y extraelo (clic derecho, *Extraer todo*).
2. Poné la carpeta `llaves` adentro, al lado de `CONFIGURAR.bat`.
3. Con el FIFA cerrado, doble clic en `CONFIGURAR.bat` y esperá a que termine.
4. Listo. Te queda **FIFA 13 Historicos** en el escritorio, abrilo siempre desde ahí.

Si Windows te muestra un cartel azul, tocá *Más información* y *Ejecutar de todas formas*.

Si no encuentra el juego, abrí una terminal en esa carpeta y pasale la ruta: `.\CONFIGURAR.bat "D:\Juegos\FIFA 13\Game"`

## Linux

El FIFA 13 tiene que estar en Lutris.

1. Bajá `FIFA13-Launcher-Linux.tar.gz` y extraelo.
2. Poné la carpeta `llaves` adentro, al lado de `configurar.sh`.
3. Con el FIFA cerrado, abrí una terminal en esa carpeta y corré `bash configurar.sh`
4. Listo. Abrí el juego como siempre y el launcher aparece solo.

## Agregalo a Steam

Te lo recomiendo por los joysticks: Steam reconoce casi cualquiera (PlayStation, Xbox, Switch, genéricos) y te ahorrás configurarlos.

**En Windows:** en Steam andá a *Juegos > Agregar un juego que no es de Steam*, tocá *Examinar*, pegá esto y dale a *Abrir*:

`%LOCALAPPDATA%\fifa13-historicos\bin\fifa13-launcher.exe`

**En Linux:** en Lutris, clic derecho en FIFA 13 y *Crear acceso directo de Steam*. Reiniciá Steam.

Después abrilo siempre desde Steam. Si el joystick no responde, clic derecho en el juego, *Propiedades > Mando* y activá *Steam Input*.

## Botones

| Joystick | Teclado | |
|---|---|---|
| A | Enter | Actualizar o jugar |
| B | Esc | Jugar sin actualizar |
| Y | G | Gráficos: resolución, calidad, bordes, vsync |

## Si algo falla

Mandame los archivos `motor.log` y `launcher.log`. Están en `%LOCALAPPDATA%\fifa13-historicos` (Windows) o en `~/.local/share/fifa13-historicos` (Linux).

---
Acá está solo el launcher, no el juego ni el parche. Usa [restic](https://github.com/restic/restic), [SDL2](https://libsdl.org), [Python](https://python.org) y la letra Noto Sans. Proyecto de aficionados, sin relación con EA ni FIFA.

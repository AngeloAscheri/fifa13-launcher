# FIFA 13 Históricos

Instala el parche en tu FIFA 13 y lo mantiene actualizado.

Necesitás el FIFA 13 ya instalado (versión 1.7) y 19 GB libres.

## Windows

1. Bajá el **[instalador](../../releases/latest/download/FIFA13-Historicos-Instalador.exe)** y abrilo.
2. Tocá *Instalar*.

Listo. Baja unos 8 GB, así que la primera vez tarda. Cuando termina abre el juego.

Después entrá siempre desde **FIFA 13 Historicos**, en el escritorio. Si hay algo nuevo te avisa y lo baja.

Si Windows muestra un cartel azul, tocá *Más información* y *Ejecutar de todas formas*. Sale porque el instalador no está firmado.

## Linux

Con el FIFA 13 en Lutris, pegá esto en una terminal:

```
curl -fsSL https://raw.githubusercontent.com/AngeloAscheri/fifa13-launcher/main/instalar.sh | bash
```

Se abre el launcher, baja el parche y después abre el juego. La próxima vez entrá como siempre, o desde **FIFA 13 Históricos** en el menú.

## Joysticks: ponelo en Steam

Con Steam anda casi cualquier joystick sin configurar nada.

- **Windows:** en Steam, *Juegos > Agregar un juego que no es de Steam*, marcá **FIFA 13 Historicos** y agregalo.
- **Linux:** en Lutris, clic derecho en FIFA 13 y *Crear acceso directo de Steam*.

Y abrilo desde Steam.

## Botones del launcher

**A** o Enter: actualizar / jugar. **B** o Esc: jugar sin actualizar. **Y** o G: gráficos.

## Si algo falla

Mandame `motor.log` y `launcher.log`. En Windows están en `%LOCALAPPDATA%\fifa13-historicos` y en Linux en `~/.local/share/fifa13-historicos`.

Para sacarlo en Windows: *Configuración > Aplicaciones > FIFA 13 Históricos > Desinstalar*. El juego queda como estaba.

---
Acá no está el juego ni el parche, solo el instalador. Usa [restic](https://github.com/restic/restic), [SDL2](https://libsdl.org), [Python](https://python.org) y Noto Sans. Proyecto de aficionados, sin relación con EA ni FIFA.

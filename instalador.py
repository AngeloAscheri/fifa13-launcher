#!/usr/bin/env python3
"""Instalador de FIFA 13 Históricos (núcleo + packs).

Uso:
    instalador.py estado
    instalador.py nucleo-instalar   [--juego RUTA/Game] [--loader DIR]
    instalador.py nucleo-desinstalar [--juego RUTA/Game]
    instalador.py prueba-fase1 poner|quitar [--juego RUTA/Game]
    instalador.py archivo-poner <grupo> <ruta/interna> <archivo> [--juego RUTA/Game]
    instalador.py grupo-quitar <grupo> [--juego RUTA/Game]
    instalador.py todo-instalar <carpeta con nucleo/ y parche/> [--juego RUTA/Game] [--sin-lutris]
    instalador.py todo-desinstalar [--juego RUTA/Game] [--sin-lutris]
    instalador.py todo-actualizar <carpeta con nucleo/ y parche/ [y mandos7/]> [--juego RUTA/Game] [--a-fondo]
                  copia solo lo que cambió, saca lo que ya no está y repone el modo 7 mandos si estaba (lo usa el launcher)
    instalador.py carpeta-poner <grupo> <carpeta con estructura de Game/> [--juego RUTA/Game]
    instalador.py mandos7-poner <carpeta mandos7/> [--juego RUTA/Game]   modo 7 mandos (sin teclado ni mouse)
    instalador.py mandos7-quitar [--juego RUTA/Game]                       vuelve al modo normal

- Busca el juego en la config de Lutris (~/.local/share/lutris/games/fifa-13-*.yml).
- Todo lo que copia queda en Game/.fifa13-historicos.manifest. Si pisa algo, guarda el
  original en Game/.fifa13-historicos-backup/ y lo restaura al desinstalar.
- Ajusta WINEDLLOVERRIDES en la config de Lutris (con backup .bak-fifa13hist).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

try:                      # en Windows (Python incluido con el launcher) no están ni hacen falta: no hay Lutris ni reflink
    import fcntl
except ImportError:
    fcntl = None
try:
    import yaml
except ImportError:
    yaml = None

WINDOWS = os.name == "nt"

PROYECTO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROYECTO / "herramientas"))   # fifatools: solo para prueba-fase1

EXE_SOPORTADOS = {65995776: "FIFA 13 1.7", 38960392: "FIFA 13 1.8"}
LUTRIS_GAMES = [Path.home() / ".local/share/lutris/games", Path.home() / ".config/lutris/games",
                Path.home() / ".var/app/net.lutris.Lutris/data/lutris/games", Path.home() / ".var/app/net.lutris.Lutris/config/lutris/games"]
MANIFEST = ".fifa13-historicos.manifest"
BACKUP = ".fifa13-historicos-backup"
DLL_OVERRIDE = "winmm=n,b"
LOADER_DEFAULT = PROYECTO / "fuentes/extraido/pluginloader13/Game"
LOADER_ARCHIVOS = ["winmm.dll", "plugins/AssetLoader.asi", "plugins/TextLoader.asi"]
EXE_MANDOS7 = 65995776          # SieteMandos.asi tiene direcciones fijas de la 1.7
# pantallas de interfaz que reemplaza el modo 7 mandos: .bh del que hay que sacar su entrada -> archivo suelto
MANDOS7_BH = {"data0.bh": ["data/ui/game/globalclasses/classloader.big"],
              "data1.bh": ["data/ui/game/components/fifacontroller.big"]}


# ---------------------------------------------------------------- utilidades
def carpeta_de_config(cfg: Path) -> Path | None:
    """Carpeta Game (la que tiene fifa13.exe) a la que apunta una configuración de Lutris."""
    try:
        g = (yaml.safe_load(cfg.read_text()) or {}).get("game") or {}
        exe = Path(str(g.get("exe") or "")).expanduser()
        if not exe.is_absolute():
            exe = Path(str(g.get("prefix") or "")).expanduser() / exe
        for cand in (exe.parent, exe.parent.parent, exe.parent / "Game"):
            if cand.is_absolute() and (cand / "fifa13.exe").exists():
                return cand
    except (OSError, yaml.YAMLError, AttributeError):
        pass
    return None


def configs_lutris(juego: Path | None = None) -> list[Path]:
    """Configuraciones de Lutris que abren FIFA 13 (las de `juego`, si se indica)."""
    out = []
    if WINDOWS:
        return out
    if yaml is None:
        sys.exit("Falta PyYAML (python3-pyyaml).")
    for d in LUTRIS_GAMES:
        for cfg in sorted(d.glob("*.yml")):
            c = carpeta_de_config(cfg)
            if c and (juego is None or c.resolve() == juego.resolve()):
                out.append(cfg)
    return out


def juegos_en_disco() -> list[Path]:
    """Busca fifa13.exe soportados en la carpeta personal y en los discos montados (hasta 7 niveles)."""
    vistos: dict[Path, Path] = {}
    bases = [Path.home(), Path("/run/media"), Path("/var/mnt"), Path("/mnt")]
    if WINDOWS:
        bases = [Path(f"{c}:/") for c in "CDEFGHIJKLMNOPQRSTUVWXYZ" if Path(f"{c}:/").exists()]
    for base in bases:
        for raiz, dirs, archivos in os.walk(base, onerror=lambda e: None):
            if len(Path(raiz).relative_to(base).parts) >= 7:
                dirs[:] = []
            dirs[:] = [x for x in dirs if x not in ("proc", "dosdevices", "compatibilitytools.d", "node_modules", ".git", ".cache", "drive_c/windows",
                                                     "Windows", "ProgramData", "$Recycle.Bin", "System Volume Information", "WinSxS")
                       and not x.startswith(".Trash") and not os.path.islink(os.path.join(raiz, x))]
            if "fifa13.exe" in archivos and (Path(raiz) / "fifa13.exe").stat().st_size in EXE_SOPORTADOS:
                vistos.setdefault(Path(raiz).resolve(), Path(raiz))
    return list(vistos.values())


def juego_desde_lutris() -> Path | None:
    casos = {c.resolve(): c for c in (carpeta_de_config(x) for x in configs_lutris())}
    if not casos:
        print("Busco fifa13.exe en los discos (puede tardar un poco)..." if WINDOWS else "No está en Lutris: busco fifa13.exe en el disco (puede tardar un poco)...")
        casos = {c.resolve(): c for c in juegos_en_disco()}
    lista = list(casos.values())
    if len(lista) > 1:
        print("Hay más de un FIFA 13:")
        for n, c in enumerate(lista, 1):
            print(f"  {n}) {c}")
        if not sys.stdin.isatty():
            sys.exit("Indicá cuál con --juego.")
        try:
            return lista[int(input("¿En cuál? Número: ")) - 1]
        except (ValueError, IndexError):
            sys.exit("Número inválido.")
    return lista[0] if lista else None


def resolver_juego(arg: str | None) -> Path:
    g = Path(arg).expanduser() if arg else juego_desde_lutris()
    if not g or not (g / "fifa13.exe").exists():
        sys.exit("No encuentro la carpeta Game de FIFA 13 (pasala con --juego).")
    size = (g / "fifa13.exe").stat().st_size
    if size not in EXE_SOPORTADOS:
        sys.exit(f"fifa13.exe de {size} bytes: versión no soportada por el Plugin Loader.")
    return g


def juego_abierto() -> bool:
    if WINDOWS:
        try:
            r = subprocess.run(["tasklist", "/fi", "imagename eq fifa13.exe", "/nh"], capture_output=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            return False
        return b"fifa13.exe" in r.stdout.lower()
    for p in Path("/proc").glob("[0-9]*"):
        try:
            if (p / "comm").read_text().strip().lower().startswith("fifa13.exe"):
                return True
            arg0 = (p / "cmdline").read_bytes().split(b"\0")[0].lower()
            if arg0.endswith(b"fifa13.exe"):
                return True
        except OSError:
            pass
    return False


class Manifest:
    def __init__(self, juego: Path):
        self.juego = juego
        self.path = juego / MANIFEST
        self.enlaces: dict[int, Path] = {}
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {"archivos": {}}

    def guardar(self):
        if self.data["archivos"]:
            tmp = self.path.with_name(self.path.name + ".nuevo")
            tmp.write_text(json.dumps(self.data, indent=1, ensure_ascii=False))
            os.replace(tmp, self.path)
        elif self.path.exists():
            self.path.unlink()

    def copiar(self, rel: str, contenido: bytes, grupo: str):
        dst = self.juego / rel
        if dst.exists() and rel not in self.data["archivos"]:
            bk = self.juego / BACKUP / rel
            bk.parent.mkdir(parents=True, exist_ok=True)
            if not bk.exists():          # si ya está, es de una instalación cortada: esa es la original
                tmp = bk.with_name(bk.name + ".copiando")
                shutil.copy2(dst, tmp)
                os.replace(tmp, bk)
            respaldado = True
            self.data["archivos"][rel] = {"grupo": grupo, "respaldado": True}
            self.guardar()
        else:
            respaldado = self.data["archivos"].get(rel, {}).get("respaldado", False)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            dst.unlink()             # puede ser un enlace duro compartido: nunca escribir encima
        if isinstance(contenido, Path):
            self._copiar_archivo(contenido, dst)
        else:
            dst.write_bytes(contenido)
        self.data["archivos"][rel] = {"grupo": grupo, "respaldado": respaldado}

    def _copiar_archivo(self, src: Path, dst: Path):
        """Copia conservando los enlaces duros (las caras repetidas ocupan disco una sola vez)."""
        st = src.stat()
        primero = self.enlaces.get(st.st_ino) if st.st_nlink > 1 else None
        if primero:
            try:
                os.link(primero, dst)
                return
            except OSError:
                pass
        _clonar(src, dst)
        os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns))   # misma fecha que el origen: todo-actualizar compara rápido
        if st.st_nlink > 1:
            self.enlaces.setdefault(st.st_ino, dst)

    def quitar_grupo(self, grupo: str) -> int:
        n, carpetas = 0, set()
        for rel, info in list(self.data["archivos"].items()):
            if info["grupo"] != grupo:
                continue
            dst, bk = self.juego / rel, self.juego / BACKUP / rel
            if info["respaldado"]:
                if bk.exists():          # si no está, una desinstalación cortada ya repuso el original
                    os.replace(bk, dst)
            elif dst.exists():
                dst.unlink()
            carpetas.add(dst.parent)
            del self.data["archivos"][rel]
            n += 1
        for d in sorted(carpetas, key=lambda d: -len(d.parts)):      # una vez por carpeta: hay algunas con 20.000 archivos
            _borrar_dirs_vacios(d, self.juego)
        _borrar_dirs_vacios(self.juego / BACKUP, self.juego, incluir=True)
        return n


FICLONE = 0x40049409


def _clonar(src: Path, dst: Path):
    """En btrfs/xfs la copia es un reflink: instantánea y sin ocupar disco de más. Si no se puede, copia normal."""
    try:
        if fcntl is None:
            raise OSError
        with open(src, "rb") as f, open(dst, "wb") as g:
            fcntl.ioctl(g.fileno(), FICLONE, f.fileno())
        return
    except OSError:
        pass
    shutil.copyfile(src, dst)


def _igual(src: Path, dst: Path, a_fondo: bool = False) -> bool:
    """¿dst ya tiene el contenido de src? Por tamaño y fecha; si la fecha difiere, compara los bytes (y deja la fecha igualada).
    a_fondo: compara siempre los bytes (un disco que falla rompe el contenido sin tocar la fecha)."""
    try:
        a, b = src.stat(), dst.stat()
    except FileNotFoundError:
        return False
    if a.st_size != b.st_size:
        return False
    if a.st_mtime_ns == b.st_mtime_ns and not a_fondo:
        return True
    with open(src, "rb") as f, open(dst, "rb") as g:
        while True:
            x, y = f.read(1 << 20), g.read(1 << 20)
            if x != y:
                return False
            if not x:
                break
    os.utime(dst, ns=(b.st_atime_ns, a.st_mtime_ns))
    return True


def _borrar_dirs_vacios(d: Path, tope: Path, incluir: bool = False):
    d = d.resolve()
    tope = tope.resolve()
    if incluir and d.exists():
        for sub in sorted(d.rglob("*"), key=lambda p: len(p.parts), reverse=True):
            if sub.is_dir() and not any(sub.iterdir()):
                sub.rmdir()
        if not any(d.iterdir()):
            d.rmdir()
        return
    while d != tope and d.exists() and d.is_dir() and not any(d.iterdir()):
        d.rmdir()
        d = d.parent


def lutris_override(activar: bool, juego: Path):
    configs = configs_lutris(juego)
    if activar and not configs:
        print("\nAVISO: este juego no está en Lutris. Para que cargue el parche hay que abrirlo con  WINEDLLOVERRIDES=winmm=n,b\n"
              '  Steam -> Propiedades -> Opciones de lanzamiento:  WINEDLLOVERRIDES="winmm=n,b" %command%')
    for cfg in configs:
        data = yaml.safe_load(cfg.read_text()) or {}
        data["system"] = data.get("system") or {}
        env = data["system"]["env"] = data["system"].get("env") or {}
        actual = env.get("WINEDLLOVERRIDES", "")
        partes = [p for p in actual.split(";") if p and not p.startswith("winmm=")]
        if activar:
            partes.append(DLL_OVERRIDE)
        nuevo = ";".join(partes)
        if nuevo == actual:
            print(f"Lutris: {cfg.name} ya estaba bien")
            continue
        bak = cfg.with_suffix(cfg.suffix + ".bak-fifa13hist")
        if not bak.exists():
            shutil.copy2(cfg, bak)
        if nuevo:
            env["WINEDLLOVERRIDES"] = nuevo
        else:
            env.pop("WINEDLLOVERRIDES", None)
        cfg.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
        print(f"Lutris: {cfg.name} WINEDLLOVERRIDES={nuevo or '(sin valor)'}")


def leer_del_juego(juego: Path, interno: str) -> bytes:
    from fifatools import big
    r = big.find_in_game(juego, interno)
    if not r:
        sys.exit(f"No está en los .big: {interno}")
    with big.BigArchive(r[0]) as a:
        return a.read(r[1])


# ---------------------------------------------------------------- comandos
def cmd_estado(a):
    juego = resolver_juego(a.juego)
    print(f"Juego: {juego}  ({EXE_SOPORTADOS[(juego / 'fifa13.exe').stat().st_size]})")
    for cfg in configs_lutris(juego):
        env = ((yaml.safe_load(cfg.read_text()) or {}).get("system") or {}).get("env") or {}
        print(f"Lutris {cfg.name}: WINEDLLOVERRIDES={env.get('WINEDLLOVERRIDES', '(sin valor)')}")
    m = Manifest(juego)
    grupos: dict[str, int] = {}
    for info in m.data["archivos"].values():
        grupos[info["grupo"]] = grupos.get(info["grupo"], 0) + 1
    print("Instalado:", ", ".join(f"{g} ({n} archivos)" for g, n in grupos.items()) or "nada")


def cmd_nucleo_instalar(a):
    juego = resolver_juego(a.juego)
    loader = Path(a.loader) if a.loader else LOADER_DEFAULT
    m = Manifest(juego)
    for rel in LOADER_ARCHIVOS:
        m.copiar(rel, (loader / rel).read_bytes(), "nucleo")
        print(f"copiado {rel}")
    m.guardar()
    lutris_override(True, juego)


def cmd_nucleo_desinstalar(a):
    juego = resolver_juego(a.juego)
    m = Manifest(juego)
    print(f"quitados {m.quitar_grupo('nucleo')} archivos del núcleo")
    m.guardar()
    lutris_override(False, juego)


def cmd_prueba_fase1(a):
    """Liverpool titular = Barcelona titular (archivo SIN comprimir).
    Liverpool suplente = Real Madrid titular (archivo comprimido chunkzip, tal cual viene)."""
    from fifatools import chunkzip
    juego = resolver_juego(a.juego)
    m = Manifest(juego)
    if a.accion == "poner":
        barca = chunkzip.decompress(leer_del_juego(juego, "data/sceneassets/kit/kit_241_0_0.rx3"))
        madrid = leer_del_juego(juego, "data/sceneassets/kit/kit_243_0_0.rx3")
        m.copiar("data/sceneassets/kit/kit_9_0_0.rx3", barca, "prueba-fase1")
        m.copiar("data/sceneassets/kit/kit_9_1_0.rx3", madrid, "prueba-fase1")
        print("Prueba puesta: Liverpool titular -> Barcelona (sin comprimir), "
              "Liverpool suplente -> Real Madrid (comprimido)")
    else:
        print(f"quitados {m.quitar_grupo('prueba-fase1')} archivos de prueba")
    m.guardar()


def cmd_archivo_poner(a):
    juego = resolver_juego(a.juego)
    m = Manifest(juego)
    m.copiar(a.ruta.replace("\\", "/").lstrip("/"), Path(a.archivo).read_bytes(), a.grupo)
    m.guardar()
    print(f"[{a.grupo}] {a.ruta} <- {a.archivo}")


def bh_es_parte(nuevo: bytes, original: bytes) -> bool:
    """Cada entrada del .bh nuevo está igual (posición, tamaño, nombre) en el del juego: es el mismo .big con entradas de menos."""
    import struct
    if nuevo[:4] != b"ViV4" or original[:4] != b"ViV4":
        return False
    filas = lambda d: {d[16 + 20 * i:36 + 20 * i] for i in range(struct.unpack(">I", d[8:12])[0])}
    return filas(nuevo) <= filas(original)


def cmd_carpeta_poner(a):
    juego = resolver_juego(a.juego)
    m = Manifest(juego)
    base = Path(a.carpeta)
    for f in [*sorted(base.rglob("2dheads*.bh")), *base.glob("data3.bh")]:      # índices de FIFA 13 sin lo borrado (build.indice_fotos)
        rel = f.relative_to(base).as_posix()
        orig = juego / BACKUP / rel if m.data["archivos"].get(rel, {}).get("respaldado") else juego / rel
        if not orig.exists() or not bh_es_parte(f.read_bytes(), orig.read_bytes()):
            sys.exit(f"{rel}: los archivos de este juego no son los de FIFA 13 1.7 original (¿otro parche?): no se instala nada")
    n = 0
    for f in sorted(base.rglob("*")):
        if f.is_file():
            m.copiar(f.relative_to(base).as_posix(), f, a.grupo)
            n += 1
    m.guardar()
    print(f"[{a.grupo}] {n} archivos instalados desde {base}")


def cmd_grupo_quitar(a):
    juego = resolver_juego(a.juego)
    m = Manifest(juego)
    print(f"quitados {m.quitar_grupo(a.grupo)} archivos del grupo {a.grupo}")
    m.guardar()


def _hash64(ruta: str) -> int:
    h = 5381
    for c in ruta.lower().encode("latin-1"):
        h = (h * 33 + c) & 0xFFFFFFFFFFFFFFFF
    return h


def bh_sin(datos: bytes, nombres: list[str]) -> bytes:
    """El .bh ("ViV4") sin las entradas de esos archivos: así el juego usa el archivo suelto (como fifafs -delfrombh)."""
    import struct
    if datos[:4] != b"ViV4":
        sys.exit("un .bh no tiene el formato esperado: no se toca nada")
    n = struct.unpack(">I", datos[8:12])[0]
    fuera = {_hash64(x) for x in nombres}
    filas = [datos[16 + 20 * i:36 + 20 * i] for i in range(n)]
    quedan = [f for f in filas if struct.unpack(">Q", f[12:20])[0] not in fuera]
    if len(filas) - len(quedan) != len(nombres):
        sys.exit("el .bh del juego no tiene las entradas esperadas (¿otra versión?): no se toca nada")
    tam = 16 + 20 * len(quedan)
    return b"ViV4" + struct.pack("<I", tam) + struct.pack(">II", len(quedan), tam) + b"".join(quedan)


def cmd_mandos7_poner(a):
    """Modo 7 mandos: plugin SieteMandos.asi + 2 pantallas de interfaz sueltas + sus entradas fuera de data0/data1.bh."""
    juego = resolver_juego(a.juego)
    if (juego / "fifa13.exe").stat().st_size != EXE_MANDOS7:
        sys.exit("El modo 7 mandos solo está hecho para FIFA 13 1.7 (fifa13.exe de 65.995.776 bytes).")
    base = Path(a.carpeta)
    archivos = [f for f in sorted(base.rglob("*")) if f.is_file()]
    if not (base / "plugins/SieteMandos.asi").exists() or len(archivos) != 3:
        sys.exit(f"{base} está incompleta (faltan el plugin o las pantallas).")
    m = Manifest(juego)
    if not (juego / "winmm.dll").exists():
        print("AVISO: falta el Plugin Loader (winmm.dll): instalá primero el parche con ./instalar.sh")
    try:
        _mandos7_poner(m, juego, archivos, base)
    finally:
        m.guardar()
    print(f"Juego: {juego}\nModo 7 mandos activado: hasta 7 mandos por partido; el teclado y el mouse no andan en el juego.\n"
          "Para volver al modo normal: ./7-mandos-desactivar.sh")


def _mandos7_poner(m: Manifest, juego: Path, archivos: list[Path], base: Path):
    m.quitar_grupo("mandos7")             # si ya estaba, partir de los .bh originales
    for bh, nombres in MANDOS7_BH.items():
        m.copiar(bh, bh_sin((juego / bh).read_bytes(), nombres), "mandos7")
    for f in archivos:
        m.copiar(f.relative_to(base).as_posix(), f, "mandos7")


def cmd_mandos7_quitar(a):
    juego = resolver_juego(a.juego)
    m = Manifest(juego)
    n = m.quitar_grupo("mandos7")
    m.guardar()
    print(f"Modo 7 mandos desactivado ({n} archivos quitados; .bh originales repuestos)." if n else "El modo 7 mandos no estaba activado.")


def cmd_todo_instalar(a):
    """Núcleo + parche (si había una versión anterior del parche, la reemplaza)."""
    juego = resolver_juego(a.juego)
    base = Path(a.carpeta)
    nuevos = [f for f in sorted((base / "parche").rglob("*")) if f.is_file()]
    if not nuevos:
        sys.exit(f"{base} está vacía o incompleta.")
    m = Manifest(juego)
    if shutil.disk_usage(juego).free < 4 << 30:
        sys.exit("Hacen falta al menos 4 GB libres en el disco del juego.")
    viejos = 0
    try:                      # si se corta, lo copiado queda anotado: se puede reinstalar o quitar
        viejos = m.quitar_grupo("parche")
        for rel in LOADER_ARCHIVOS:
            m.copiar(rel, (base / "nucleo" / rel).read_bytes(), "nucleo")
        for n, f in enumerate(nuevos, 1):
            m.copiar(f.relative_to(base / "parche").as_posix(), f, "parche")
            if n % 2000 == 0:
                print(f"  {n * 100 // len(nuevos)} %", end="\r", flush=True)
    finally:
        m.guardar()
    print(f"Juego: {juego}")
    print(f"Instalado: núcleo + {len(nuevos)} archivos del parche" + (f" (reemplaza {viejos} anteriores)" if viejos else ""))
    if not a.sin_lutris:
        lutris_override(True, juego)


def cmd_todo_actualizar(a):
    """Lleva el juego a la versión de <carpeta> tocando solo lo que cambió. Repone el modo 7 mandos si estaba puesto.
    Imprime 'progreso N' (0-100) para el launcher."""
    juego = resolver_juego(a.juego)
    base = Path(a.carpeta)
    raiz = base / "parche"
    nuevos = {f.relative_to(raiz).as_posix(): f for f in sorted(raiz.rglob("*")) if f.is_file()}
    if not nuevos or not all((base / "nucleo" / r).is_file() for r in LOADER_ARCHIVOS):
        sys.exit(f"{base} está vacía o incompleta.")
    if shutil.disk_usage(juego).free < 1 << 30:
        sys.exit("Hace falta al menos 1 GB libre en el disco del juego.")
    m = Manifest(juego)
    archivos = m.data["archivos"]
    m7 = base / "mandos7"
    m7_archivos = [f for f in sorted(m7.rglob("*")) if f.is_file()] if m7.is_dir() else []
    con_m7 = any(i["grupo"] == "mandos7" for i in archivos.values())
    if con_m7 and len(m7_archivos) != 3:
        sys.exit(f"El modo 7 mandos está puesto pero {m7} está incompleta: no actualizo.")
    cambiados = sacados = 0
    try:
        if con_m7:
            m.quitar_grupo("mandos7")          # vuelve a los .bh originales; se repone al final con la versión nueva
        viejos = [r for r, i in archivos.items() if i["grupo"] == "parche" and r not in nuevos]
        for rel in viejos:                     # lo que la versión nueva ya no trae
            info = archivos.pop(rel)
            dst = juego / rel
            if dst.exists():
                dst.unlink()
            if info["respaldado"]:
                shutil.move(juego / BACKUP / rel, dst)
            _borrar_dirs_vacios(dst.parent, juego)
            sacados += 1
        # anotar antes lo que se va a agregar: si se corta, desinstalar sabe sacarlo
        for grupo, rels in (("nucleo", LOADER_ARCHIVOS), ("parche", nuevos)):
            for rel in rels:
                if rel not in archivos and not (juego / rel).exists():
                    archivos[rel] = {"grupo": grupo, "respaldado": False}
        m.guardar()
        for rel in LOADER_ARCHIVOS:
            src = base / "nucleo" / rel
            if not (archivos.get(rel, {}).get("grupo") == "nucleo" and _igual(src, juego / rel, a.a_fondo)):
                m.copiar(rel, src, "nucleo")
                cambiados += 1
        total, ultimo = len(nuevos), -1
        for n, (rel, src) in enumerate(nuevos.items(), 1):
            if not (archivos.get(rel, {}).get("grupo") == "parche" and _igual(src, juego / rel, a.a_fondo)):
                m.copiar(rel, src, "parche")
                cambiados += 1
            pct = n * 100 // total
            if pct != ultimo:
                print(f"progreso {pct}", flush=True)
                ultimo = pct
                m.guardar()              # si se corta la luz, se sabe qué quedó puesto
        if con_m7:
            _mandos7_poner(m, juego, m7_archivos, m7)
    finally:
        m.guardar()
    _borrar_dirs_vacios(juego / BACKUP, juego, incluir=True)
    print(f"Juego: {juego}")
    print(f"Actualizado: {cambiados} archivos nuevos o cambiados, {sacados} quitados, {total - cambiados} ya estaban"
          + (" (modo 7 mandos repuesto)" if con_m7 else ""))


def cmd_todo_desinstalar(a):
    juego = resolver_juego(a.juego)
    m = Manifest(juego)
    n = sum(m.quitar_grupo(g) for g in sorted({i["grupo"] for i in m.data["archivos"].values()}))
    m.guardar()
    print(f"Quitados {n} archivos. El juego quedó como antes del parche.")
    if not a.sin_lutris:
        lutris_override(False, juego)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nombre in ("estado", "nucleo-instalar", "nucleo-desinstalar", "prueba-fase1",
                   "archivo-poner", "grupo-quitar", "carpeta-poner", "todo-instalar", "todo-desinstalar",
                   "todo-actualizar", "mandos7-poner", "mandos7-quitar"):
        p = sub.add_parser(nombre)
        p.add_argument("--juego")
        if nombre in ("archivo-poner", "grupo-quitar", "carpeta-poner"):
            p.add_argument("grupo")
        if nombre in ("todo-instalar", "todo-desinstalar"):
            p.add_argument("--sin-lutris", action="store_true")
        if nombre in ("carpeta-poner", "todo-instalar", "todo-actualizar", "mandos7-poner"):
            p.add_argument("carpeta")
        if nombre == "todo-actualizar":
            p.add_argument("--a-fondo", action="store_true", help="comparar el contenido de cada archivo y reponer los dañados")
        if nombre == "archivo-poner":
            p.add_argument("ruta")
            p.add_argument("archivo")
        if nombre == "nucleo-instalar":
            p.add_argument("--loader")
        if nombre == "prueba-fase1":
            p.add_argument("accion", choices=["poner", "quitar"])
    a = ap.parse_args()
    if a.cmd != "estado" and juego_abierto():
        sys.exit("FIFA 13 está abierto: cerralo antes de instalar o quitar archivos.")
    {"estado": cmd_estado, "nucleo-instalar": cmd_nucleo_instalar,
     "nucleo-desinstalar": cmd_nucleo_desinstalar, "prueba-fase1": cmd_prueba_fase1,
     "archivo-poner": cmd_archivo_poner, "grupo-quitar": cmd_grupo_quitar,
     "carpeta-poner": cmd_carpeta_poner, "todo-instalar": cmd_todo_instalar,
     "todo-desinstalar": cmd_todo_desinstalar, "todo-actualizar": cmd_todo_actualizar,
     "mandos7-poner": cmd_mandos7_poner,
     "mandos7-quitar": cmd_mandos7_quitar}[a.cmd](a)


if __name__ == "__main__":
    main()

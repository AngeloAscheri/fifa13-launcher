#!/usr/bin/env python3
"""Motor del launcher de FIFA 13 Históricos: busca la última versión en Backblaze (restic) y la instala.

    motor.py comprobar      ¿hay versión nueva? (órdenes LOCAL/REMOTO/NOVEDAD/TAMANO + ALDIA|NUEVA|SINRED|ERROR)
    motor.py actualizar     baja lo que cambió e instala (PROGRESO n texto ... LISTO | ERROR texto)
    motor.py sembrar        primera vez: arma el espejo con los archivos del parche ya instalado (reflink), así
                            restic no vuelve a bajar los 8 GB
    motor.py ajustes:auto|fijo:ANCHO:ALTO:CALIDAD:MSAA:VSYNC:COMPLETA   escribe los gráficos en fifasetup.ini (lo llama el launcher)
    motor.py llaves            deja en config/ las llaves de solo lectura que vienen con el instalador (llaves.cif)
    motor.py buscar-juego [fifa13.exe]   Windows: encuentra el juego y lo anota (0 bien, 2 no está, 3 otra versión, 4 sin permiso)
    motor.py estado         muestra todo en texto, para una persona
    motor.py lutris poner|quitar   agrega/saca el launcher como "script antes de lanzar" de FIFA 13 en Lutris
                            (el acceso de Steam no se toca: sigue abriendo el mismo juego de Lutris)
    motor.py configurar-windows [carpeta Game]   instala el launcher en Windows (lo llama CONFIGURAR.bat)

Todo vive en ~/.local/share/fifa13-historicos/ (BASE; en Windows, %LOCALAPPDATA%/fifa13-historicos):
    bin/       restic, fifa13-launcher, motor.py, arranque.sh (se actualizan solos con cada versión)
    config/    b2.env y restic-clave (la llave de Backblaze y la contraseña del cifrado; nunca en el repo)
    espejo/    la última versión bajada: espejo/fifa13-historicos/{parche,nucleo,mandos7,scripts,launcher,VERSION}
    instalada  la versión que quedó puesta en el juego
    motor.log  registro
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

WINDOWS = os.name == "nt"
if WINDOWS:
    import msvcrt
else:
    import fcntl

BASE = Path(os.environ.get("FIFA13H_BASE") or (Path(os.environ["LOCALAPPDATA"]) / "fifa13-historicos" if WINDOWS
                                               else Path.home() / ".local/share/fifa13-historicos"))
PYTHON = [sys.executable, "-X", "utf8"]      # en Windows, sin esto, los textos con acentos salen en cp1252
BIN, CFG, ESPEJO = BASE / "bin", BASE / "config", BASE / "espejo"
RAIZ = ESPEJO / "fifa13-historicos"
HOST = "fifa13-historicos"
LOG = BASE / "motor.log"
VERSION_LAUNCHER = 5          # subirla con cada cambio del launcher: una versión del parche con uno más viejo no lo pisa
PARA_PERSONA = False          # configurar-windows: el avance en una línea de texto en vez de órdenes para el launcher


def log(msg: str):
    BASE.mkdir(parents=True, exist_ok=True)
    if LOG.exists() and LOG.stat().st_size > 2 << 20:
        LOG.replace(LOG.with_suffix(".log.1"))
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg.rstrip() + "\n")


def orden(*partes):
    """Una línea para el launcher (stdout)."""
    linea = " ".join(str(p) for p in partes)
    if PARA_PERSONA:
        print({"PROGRESO": "\r  " + " ".join(str(p) for p in partes[2:]) + "        ", "ERROR": "\n  " + linea}.get(partes[0], ""),
              end="", flush=True)
    else:
        print(linea, flush=True)
    log("> " + linea)


def entorno() -> dict:
    env = dict(os.environ)
    for linea in (CFG / "b2.env").read_text().splitlines():
        if "=" in linea and not linea.lstrip().startswith("#"):
            k, v = linea.split("=", 1)
            env[k.strip()] = v.strip()
    env["RESTIC_PASSWORD_FILE"] = str(CFG / "restic-clave")
    env["RESTIC_CACHE_DIR"] = str(BASE / "cache")
    env.pop("LD_PRELOAD", None)      # el overlay de Steam no tiene nada que hacer en restic ni en python
    return env


def restic() -> str:
    r = BIN / ("restic.exe" if WINDOWS else "restic")
    return str(r) if r.exists() else (shutil.which("restic") or "restic")


def correr(args: list[str], timeout: float | None = None) -> subprocess.CompletedProcess:
    log("$ " + " ".join(args))
    return subprocess.run(args, env=entorno(), capture_output=True, text=True, timeout=timeout)


def version_local() -> str:
    f = BASE / "instalada"
    return f.read_text().strip() if f.exists() else "?"


def sin_red(texto: str) -> bool:
    t = texto.lower()
    return any(s in t for s in ("dial tcp", "no such host", "network is unreachable", "connection refused", "timeout",
                                "i/o timeout", "temporary failure", "tls handshake", "connection reset"))


def error_restic(texto: str) -> str:
    """El último error de restic en una línea corta (con --json viene como JSON)."""
    linea = (texto.strip().splitlines() or ["restic falló"])[-1]
    try:
        linea = str(json.loads(linea).get("message", linea)).splitlines()[0]
    except (ValueError, AttributeError, IndexError):
        pass
    return linea[:120]


def ultima() -> dict:
    """La última instantánea publicada (o lanza RuntimeError/ConnectionError)."""
    try:
        r = correr([restic(), "snapshots", "--json", "--host", HOST, "--no-lock"], timeout=40)
    except subprocess.TimeoutExpired:
        raise ConnectionError("Backblaze no contestó")
    if r.returncode != 0:
        log(r.stderr)
        if sin_red(r.stderr):
            raise ConnectionError(r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "sin conexión")
        raise RuntimeError(error_restic(r.stderr))
    snaps = json.loads(r.stdout or "[]")
    if not snaps:
        raise RuntimeError("todavía no hay ninguna versión publicada")
    s = max(snaps, key=lambda x: x["time"])
    s["version"] = next((t for t in s.get("tags") or [] if t.startswith("v")), s["short_id"])
    return s


def ruta_en_snap(s: dict, rel: str) -> str:
    return "/" + Path(s["paths"][0]).name + "/" + rel


# ---------------------------------------------------------------- gráficos (fifasetup.ini de la carpeta Documentos)
# Valores del configurador original (fifaconfig.exe): calidad 0-3, MSAA 0/2/4, vsync 0 no, 1 sí, 2 la mitad de los Hz.
AJUSTES = {"RESOLUTIONWIDTH": 1280, "RESOLUTIONHEIGHT": 720, "RENDERINGQUALITY": 3, "MSAA_LEVEL": 0, "WAITFORVSYNC": 1, "FULLSCREEN": 1}


def documentos_windows() -> Path:
    import ctypes
    buf = ctypes.create_unicode_buffer(1024)
    ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf)      # Documentos, también si está en OneDrive
    return Path(buf.value)


def ruta_ini() -> Path | None:
    """fifasetup.ini del juego, sin recorrer el disco (se llama en cada arranque)."""
    if WINDOWS:
        f = documentos_windows() / "FIFA 13/fifasetup.ini"
        return f if f.exists() else None
    import yaml
    mod = modulo_instalador()
    elegido = Path((CFG / "juego").read_text().strip()) if (CFG / "juego").exists() else None
    casos = [(c, mod.carpeta_de_config(c)) for c in mod.configs_lutris(elegido)]
    if len(casos) > 1:                       # varios FIFA 13 en Lutris: el que tiene el parche
        casos = [x for x in casos if (x[1] / mod.MANIFEST).exists()] or casos
    prefijos = []
    for cfg, juego in casos:
        p = ((yaml.safe_load(cfg.read_text()) or {}).get("game") or {}).get("prefix")
        prefijos += [Path(p).expanduser()] if p else []
        prefijos += [x.parent for x in juego.parents if x.name == "drive_c"]
    if elegido and not casos:
        prefijos += [x.parent for x in elegido.parents if x.name == "drive_c"]
    inis = {f.resolve() for p in prefijos for d in ("drive_c", "pfx/drive_c") for f in p.glob(d + "/users/*/Documents/FIFA 13/fifasetup.ini")}
    return max(inis, key=lambda f: f.stat().st_mtime) if inis else None


def leer_ini(ini: Path) -> dict:
    v = dict(AJUSTES)
    for linea in ini.read_text(encoding="latin-1").splitlines():
        k, _, x = linea.partition("=")
        if k.strip() in v and x.strip().isdigit():
            v[k.strip()] = int(x)
    return v


def orden_ajustes():
    """Una línea AJUSTES con lo que hay hoy. Si algo falla, el launcher no muestra los gráficos y sigue."""
    try:
        ini = ruta_ini()
        if ini:
            orden("AJUSTES", "auto" if (CFG / "resolucion-auto").exists() else "fijo", *leer_ini(ini).values())
    except (Exception, SystemExit) as e:  # noqa: BLE001
        log(f"ajustes: {e!r}")


def cmd_ajustes(texto: str):
    modo, *nums = texto.split(":")
    v = dict(zip(AJUSTES, (int(x) for x in nums), strict=True))
    if (modo not in ("auto", "fijo") or not 640 <= v["RESOLUTIONWIDTH"] <= 7680 or not 480 <= v["RESOLUTIONHEIGHT"] <= 4320
            or v["RENDERINGQUALITY"] not in range(4) or v["MSAA_LEVEL"] not in (0, 2, 4) or v["WAITFORVSYNC"] not in range(3)
            or v["FULLSCREEN"] not in (0, 1)):
        raise ValueError(f"ajustes inválidos: {texto}")
    ini = ruta_ini()
    if not ini:
        raise RuntimeError("no encuentro fifasetup.ini")
    crudo = ini.read_bytes().decode("latin-1")
    fin = "\r\n" if "\r\n" in crudo else "\n"
    faltan, salida = dict(v), []
    for linea in crudo.splitlines():
        k = linea.partition("=")[0].strip()
        salida.append(f"{k} = {faltan.pop(k)}" if k in faltan else linea)      # lo demás (controles, voz...) queda igual
    salida += [f"{k} = {x}" for k, x in faltan.items()]
    bak = ini.with_name(ini.name + ".antes-launcher")
    if not bak.exists():
        shutil.copy2(ini, bak)
    tmp = ini.with_name(ini.name + ".nuevo")
    tmp.write_bytes((fin.join(salida) + fin).encode("latin-1"))
    os.replace(tmp, ini)
    marca = CFG / "resolucion-auto"
    if modo == "auto":
        marca.touch()
    else:
        marca.unlink(missing_ok=True)
    log(f"gráficos: {modo} {v} en {ini}")


def cmd_comprobar():
    limpiar_viejos()
    orden_ajustes()
    orden("LOCAL", version_local())
    try:
        s = ultima()
    except ConnectionError as e:
        log(f"sin red: {e}")
        orden("SINRED")
        return
    except Exception as e:  # noqa: BLE001
        orden("ERROR", str(e))
        return
    orden("REMOTO", s["version"])
    if s["version"] == version_local():
        orden("ALDIA")
        return
    try:
        r = correr([restic(), "dump", "--no-lock", s["id"], ruta_en_snap(s, "NOVEDADES.txt")], timeout=30)
        if r.returncode == 0:
            for linea in r.stdout.splitlines()[:8]:
                if linea.strip():
                    orden("NOVEDAD", linea.strip())
    except subprocess.TimeoutExpired:
        pass
    try:
        r = correr([restic(), "restore", "--no-lock", s["id"], "--target", str(ESPEJO), "--dry-run", "--json",
                    "--overwrite", "if-changed", "--delete"], timeout=60)
        for linea in r.stdout.splitlines():
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            if d.get("message_type") == "summary":
                orden("TAMANO", max(0, d.get("total_bytes", 0) - d.get("bytes_skipped", 0)))
    except subprocess.TimeoutExpired:
        pass
    orden("NUEVA")


def restaurar(s: dict) -> list[str]:
    # --no-lock: las llaves de solo lectura (las de los amigos) no pueden escribir el bloqueo en Backblaze
    args = [restic(), "restore", "--no-lock", s["id"], "--target", str(ESPEJO), "--overwrite", "if-changed", "--delete", "--json"]
    return args + ["--exclude-xattr", "*"] if WINDOWS else args      # los de SELinux no existen en NTFS


def separar_enlazados(s: dict):
    """Windows: restic escribe encima de los archivos con enlaces duros y cambia también a los demás (en Linux los separa solo).
    Antes de bajar, se borran del espejo los enlazados que van a cambiar: restic los crea de nuevo."""
    if not WINDOWS or not RAIZ.exists():
        return
    r = correr([*restaurar(s), "--dry-run", "-vv"], timeout=600)
    if r.returncode != 0:
        log(r.stderr)
        raise RuntimeError("no se pudo comparar con lo instalado")
    n = 0
    for linea in r.stdout.splitlines():
        try:
            d = json.loads(linea)
        except ValueError:
            continue
        if d.get("message_type") == "verbose_status" and d.get("action") == "updated":
            f = ESPEJO / d["item"].replace("\\", "/").lstrip("/")
            if f.is_file() and f.stat().st_nlink > 1:
                f.unlink()
                n += 1
    log(f"enlazados que cambian: {n}")


def aqui_instalado() -> bool:
    return Path(__file__).resolve().parent == BIN.resolve()


def es_mas_viejo(origen: Path) -> bool:
    """¿El launcher que trae esa versión del parche es anterior a este?"""
    m = re.search(r"^VERSION_LAUNCHER = (\d+)", (origen / "motor.py").read_text(encoding="utf-8"), re.M)
    return int(m[1] if m else 0) < VERSION_LAUNCHER


def poner_launcher(origen: Path):
    """Copia el launcher a bin/ (también estando abierto): solo los archivos que cambiaron."""
    BIN.mkdir(parents=True, exist_ok=True)
    if aqui_instalado() and es_mas_viejo(origen):
        log("el launcher instalado es más nuevo que el de esta versión: queda el instalado")
        return
    for f in sorted(origen.rglob("*")):
        rel = f.relative_to(origen)
        if not f.is_file() or rel.parts[0] == "llaves":
            continue
        dst = BIN / rel
        if dst.exists() and dst.stat().st_size == f.stat().st_size and dst.read_bytes() == f.read_bytes():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(dst.name + ".nuevo")
        shutil.copy2(f, tmp)
        try:
            os.replace(tmp, dst)             # reemplazo atómico: el que está corriendo sigue con el viejo
        except PermissionError:              # Windows no deja pisar un .exe o .dll en uso, pero sí cambiarle el nombre
            os.replace(dst, dst.with_name(f"{dst.name}.{time.time_ns()}.viejo"))
            os.replace(tmp, dst)


def limpiar_viejos():
    for f in BIN.rglob("*.viejo") if WINDOWS else ():
        try:
            f.unlink()
        except OSError:
            pass


# ---------------------------------------------------------------- llaves del instalador
# llaves.cif trae las llaves de solo lectura y su código: cualquiera que tenga el instalador puede bajar el parche (decisión del
# usuario, 2026-12-22). Va enmascarado solo para que no quede escrito tal cual; no es un secreto.
def normalizar_codigo(c: str) -> bytes:
    c = "".join(x for x in c.upper() if x.isalnum())
    return c.translate(str.maketrans("OIL", "011")).encode()


def derivar(codigo: str, sal: bytes, largo: int) -> bytes:
    import hashlib
    return hashlib.scrypt(normalizar_codigo(codigo), salt=sal, n=1 << 16, r=8, p=1, maxmem=128 << 20, dklen=32 + largo)


def descifrar_llaves(cif: dict, codigo: str) -> dict | None:
    import hmac
    datos = bytes.fromhex(cif["datos"])
    k = derivar(codigo, bytes.fromhex(cif["sal"]), len(datos))
    if not hmac.compare_digest(hmac.digest(k[:32], datos, "sha256").hex(), cif["mac"]):
        return None
    return json.loads(bytes(a ^ b for a, b in zip(datos, k[32:])))


def cmd_llaves() -> int:
    cif = json.loads((Path(__file__).resolve().parent / "llaves.cif").read_text())
    llaves = descifrar_llaves(cif, cif["codigo"])
    if not llaves:
        print("El instalador está incompleto: bajalo de nuevo.")
        return 1
    CFG.mkdir(parents=True, exist_ok=True)
    for f in ("b2.env", "restic-clave"):
        fd = os.open(CFG / f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", newline="\n") as h:
            h.write(llaves[f])
    return 0


# ---------------------------------------------------------------- encontrar el juego (instalador de Windows)
def se_puede_escribir(d: Path) -> bool:
    try:
        for sub in (d, d / "data"):
            if sub.is_dir():
                t = sub / f".prueba-{os.getpid()}"
                t.touch()
                t.unlink()
        with open(d / "data0.bh", "r+b") if (d / "data0.bh").exists() else open(os.devnull):
            pass
        return True
    except OSError:
        return False


def dar_permiso(d: Path):
    """El juego en Archivos de programa: permiso de escritura para este usuario (Windows lo pregunta una vez)."""
    quien = f"{os.environ.get('USERDOMAIN', '.')}\\{os.environ['USERNAME']}"
    orden_ = "Start-Process -Verb RunAs -Wait -WindowStyle Hidden icacls.exe -ArgumentList $env:L_ARGS"
    env = dict(os.environ, L_ARGS=f'"{d}" /grant "{quien}:(OI)(CI)M" /T /C /Q')
    subprocess.run(["powershell", "-NoProfile", "-Command", orden_], env=env, capture_output=True, timeout=300,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def cmd_buscar_juego(exe: str | None) -> int:
    mod = modulo_instalador()
    if exe:
        d = Path(exe)
        d = d if d.is_dir() else d.parent
        casos = [x for x in (d, d / "Game") if (x / "fifa13.exe").exists()]
    else:
        casos = [Path(x) for x in ("C:/Juegos/FIFA 13 Historicos/Game",) if (Path(x) / "fifa13.exe").exists()] or mod.juegos_en_disco()
    if not casos:
        return 2
    sirven = [c for c in casos if (c / "fifa13.exe").stat().st_size in mod.EXE_SOPORTADOS]
    if not sirven:
        return 3
    # con varios: el que ya tiene el parche; si no, la 1.7; si no, la ruta más corta
    juego = min(sirven, key=lambda c: (not (c / mod.MANIFEST).exists(), (c / "fifa13.exe").stat().st_size != mod.EXE_MANDOS7, len(str(c))))
    CFG.mkdir(parents=True, exist_ok=True)
    (CFG / "juego").write_text(f"{juego}\n", encoding="utf-8")
    if (juego / "fifapc.ico").exists():
        shutil.copyfile(juego / "fifapc.ico", BIN / "fifa13.ico")        # para los accesos directos
    print(juego)
    if not se_puede_escribir(juego):
        dar_permiso(juego)
        if not se_puede_escribir(juego):
            return 4
    return 0


def cmd_desinstalar() -> int:
    """Saca el parche del juego (lo llama Desinstalar.exe)."""
    if not (CFG / "juego").exists():
        return 0
    mod, juego = instalador()
    if mod.juego_abierto():
        return 1
    r = subprocess.run([*PYTHON, mod.__file__, "todo-desinstalar", "--juego", str(juego)], capture_output=True, text=True, env=dict(os.environ))
    log(r.stdout + r.stderr)
    return r.returncode


def primera_vez():
    """Antes de la primera bajada: el juego cerrado, lugar en el disco y aprovechar el parche que ya esté puesto."""
    if RAIZ.exists():
        return
    mod, juego = instalador()
    if mod.juego_abierto():
        raise RuntimeError("cerrá FIFA 13 y probá de nuevo")
    BASE.mkdir(parents=True, exist_ok=True)
    con_parche = (juego / mod.MANIFEST).exists()
    if WINDOWS and not con_parche:
        mismo = os.stat(BASE).st_dev == os.stat(juego).st_dev
        for d, gb in ((BASE, 19 if mismo else 10), (juego, 19 if mismo else 10)):
            if shutil.disk_usage(d).free < gb << 30:
                raise RuntimeError(f"hacen falta {gb} GB libres en el disco {d.anchor or d}")
    if con_parche:
        orden("PROGRESO", 0, "Revisando lo que ya está instalado...")
        cmd_sembrar()


def cmd_actualizar():
    BASE.mkdir(parents=True, exist_ok=True)
    cerrojo = open(BASE / ".cerrojo", "w")
    try:
        if WINDOWS:
            msvcrt.locking(cerrojo.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(cerrojo, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        orden("ERROR", "ya hay otra actualización en marcha")
        return 1
    try:
        orden("PROGRESO", 0, "Buscando la última versión...")
        s = ultima()
        orden("REMOTO", s["version"])
        primera_vez()
        # 1) bajar al espejo solo lo que cambió (restic compara y reusa lo que ya está)
        separar_enlazados(s)
        args = restaurar(s)
        log("$ " + " ".join(args))
        p = subprocess.Popen(args, env=entorno(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        ultimo = -1
        for linea in p.stdout:
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            if d.get("message_type") == "status":
                pct = int(d.get("percent_done", 0) * 70)
                total = d.get("total_bytes", 0)
                hecho = d.get("bytes_restored", 0) + d.get("bytes_skipped", 0)
                if pct != ultimo:
                    orden("PROGRESO", pct, f"Descargando... {hecho >> 20} de {total >> 20} MB")
                    ultimo = pct
            elif d.get("message_type") == "summary":
                log(f"restore: {json.dumps(d)}")
        err = p.stderr.read()
        if p.wait() != 0:
            log(err)
            if sin_red(err):
                raise ConnectionError("se cortó internet")
            raise RuntimeError("no se pudo bajar: " + error_restic(err))
        v = (RAIZ / "VERSION").read_text().strip()
        if "v" + v != s["version"]:
            raise RuntimeError(f"el espejo dice {v} y la versión es {s['version']}")
        # 2) instalar en el juego (solo lo que cambió; repone el modo 7 mandos si estaba)
        orden("PROGRESO", 70, "Instalando en el juego...")
        nuevo = RAIZ / ("launcher-windows" if WINDOWS else "launcher")
        propio = Path(__file__).resolve().parent / "instalador.py"
        inst = propio if propio.exists() and es_mas_viejo(nuevo) else RAIZ / "scripts/instalador.py"
        args = [*PYTHON, str(inst), "todo-actualizar", str(RAIZ)]
        juego = CFG / "juego"
        if juego.exists() and juego.read_text().strip():
            args += ["--juego", juego.read_text().strip()]
        log("$ " + " ".join(args))
        p = subprocess.Popen(args, env=entorno(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        salida = []
        for linea in p.stdout:
            if linea.startswith("progreso "):
                orden("PROGRESO", 70 + int(linea.split()[1]) * 28 // 100, "Instalando en el juego...")
            else:
                salida.append(linea.rstrip())
                log(linea)
        if p.wait() != 0:
            raise RuntimeError("no se pudo instalar: " + (salida[-1] if salida else "instalador.py falló")[:150])
        # 3) el launcher, el motor y restic se actualizan a sí mismos
        orden("PROGRESO", 99, "Terminando...")
        if nuevo.is_dir():
            poner_launcher(nuevo)
        (BASE / "instalada").write_text(s["version"] + "\n")
        orden("PROGRESO", 100, "Listo")
        orden("LISTO")
        return 0
    except ConnectionError as e:
        orden("ERROR", f"sin conexión ({e})"[:200])
    except Exception as e:  # noqa: BLE001
        log(f"falló: {e!r}")
        orden("ERROR", str(e)[:200])
    return 1


def modulo_instalador():
    """El instalador.py que vino con el launcher (bin/) o, si no, el del espejo."""
    import importlib.util
    inst = Path(__file__).resolve().parent / "instalador.py"
    if not inst.exists():
        inst = RAIZ / "scripts/instalador.py"
    spec = importlib.util.spec_from_file_location("instalador", inst)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def instalador():
    mod = modulo_instalador()
    juego_arg = (CFG / "juego").read_text().strip() if (CFG / "juego").exists() else None
    return mod, mod.resolver_juego(juego_arg)


def cmd_lutris(accion: str):
    import yaml
    mod, juego = instalador()
    cfgs = mod.configs_lutris(juego)
    if not cfgs:
        sys.exit("FIFA 13 no está en Lutris: no hay dónde poner el launcher.")
    if accion == "poner" and (juego / "winmm.dll").exists():
        mod.lutris_override(True, juego)       # winmm=n,b: sin esto Wine no carga los complementos del parche
    script = str(BIN / "arranque.sh")
    for cfg in cfgs:
        data = yaml.safe_load(cfg.read_text()) or {}
        sistema = data["system"] = data.get("system") or {}
        antes = (sistema.get("prelaunch_command"), sistema.get("prelaunch_wait"))
        if accion == "poner":
            if antes[0] and antes[0] != script:
                sys.exit(f"{cfg.name} ya tiene otro script antes de lanzar ({antes[0]}): no lo piso.")
            sistema["prelaunch_command"], sistema["prelaunch_wait"] = script, True
        else:
            if antes[0] != script:
                print(f"{cfg.name}: el launcher no estaba puesto")
                continue
            sistema.pop("prelaunch_command", None)
            sistema.pop("prelaunch_wait", None)
        if (sistema.get("prelaunch_command"), sistema.get("prelaunch_wait")) == antes:
            print(f"{cfg.name}: ya estaba bien")
            continue
        bak = cfg.with_suffix(cfg.suffix + ".bak-launcher")
        if not bak.exists():
            shutil.copy2(cfg, bak)
        cfg.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
        print(f"{cfg.name}: launcher {'puesto' if accion == 'poner' else 'quitado'} ({cfg})")


def cmd_sembrar():
    """Espejo inicial con los archivos ya instalados en el juego (reflink si el disco lo permite)."""
    mod, juego = instalador()
    if not (juego / mod.MANIFEST).exists():
        print("el juego todavía no tiene el parche: se baja entero")
        return
    m = json.loads((juego / mod.MANIFEST).read_text())["archivos"]
    n, enlaces = 0, {}
    for rel, info in m.items():
        carpeta = {"parche": "parche", "nucleo": "nucleo"}.get(info["grupo"])
        if not carpeta:
            continue
        src, dst = juego / rel, RAIZ / carpeta / rel
        if dst.exists() or not src.is_file():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        st = src.stat()
        if st.st_nlink > 1 and st.st_ino in enlaces:      # caras repetidas: enlace duro, ocupan una sola vez
            os.link(enlaces[st.st_ino], dst)
        else:
            mod._clonar(src, dst)
            os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns))
            enlaces[st.st_ino] = dst
        n += 1
        if PARA_PERSONA and n % 500 == 0:
            print(f"\r  {n} archivos", end="", flush=True)
    print(f"espejo sembrado con {n} archivos del juego ({juego})")


def acceso_directo(juego: Path):
    """Acceso en el escritorio con el ícono del juego."""
    env = dict(os.environ, L_EXE=str(BIN / "fifa13-launcher.exe"), L_DIR=str(BIN), L_ICO=str(juego / "fifa13.exe") + ",0")
    ps = ("$w=New-Object -ComObject WScript.Shell;$a=$w.CreateShortcut((Join-Path $w.SpecialFolders('Desktop') 'FIFA 13 Historicos.lnk'));"
          "$a.TargetPath=$env:L_EXE;$a.WorkingDirectory=$env:L_DIR;$a.IconLocation=$env:L_ICO;$a.Save()")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env, capture_output=True, text=True, errors="replace", timeout=60)
        if r.returncode == 0:
            return True
        log(r.stderr)
    except (OSError, subprocess.TimeoutExpired) as e:
        log(f"acceso directo: {e!r}")
    return False


def cmd_configurar_windows(juego_arg: str | None) -> int:
    global PARA_PERSONA
    PARA_PERSONA = True
    aqui = Path(__file__).resolve().parent
    print("1/5 Copiando el launcher...")
    if aqui != BIN.resolve():
        poner_launcher(aqui)
    CFG.mkdir(parents=True, exist_ok=True)
    for f in ("b2.env", "restic-clave"):
        if (aqui / "llaves" / f).is_file():
            shutil.copyfile(aqui / "llaves" / f, CFG / f)
        if not (CFG / f).is_file():
            print(f"Falta la llave {f}: copiala en {CFG} y volvé a correr esto.")
            return 1
    print("2/5 Buscando el juego...")
    if juego_arg:
        (CFG / "juego").write_text(juego_arg + "\n")
    elif not (CFG / "juego").exists() and Path("C:/Juegos/FIFA 13 Historicos/Game/fifa13.exe").exists():
        (CFG / "juego").write_text("C:\\Juegos\\FIFA 13 Historicos\\Game\n")
    mod, juego = instalador()
    (CFG / "juego").write_text(f"{juego}\n")
    print(f"  {juego}")
    if mod.juego_abierto():
        print("FIFA 13 está abierto: cerralo y volvé a correr esto.")
        return 1
    if not RAIZ.exists() and shutil.disk_usage(BASE).free < 14 << 30:
        print(f"Hacen falta 14 GB libres en el disco de {BASE} (ahí queda una copia del parche, para bajar solo lo que cambia).")
        return 1
    print("3/5 Copiando lo que ya está instalado, para no bajarlo de nuevo (tarda unos minutos)...")
    if (juego / mod.MANIFEST).exists():
        cmd_sembrar()
    else:
        print("  el juego no tiene el parche: se baja entero")
    print("4/5 Bajando e instalando la última versión...")
    if cmd_actualizar():
        return 1
    print(f"\n  instalada: {version_local()}")
    print("5/5 Acceso directo en el escritorio...")
    if not acceso_directo(juego):
        print(f"  no se pudo crear: abrí {BIN / 'fifa13-launcher.exe'}")
    print("\nListo. Abrí el juego con 'FIFA 13 Historicos' del escritorio: busca actualizaciones y después abre el juego.")
    return 0


def cmd_estado():
    print(f"Carpeta: {BASE}")
    print(f"Instalada: {version_local()}")
    try:
        s = ultima()
        print(f"Última publicada: {s['version']} ({s['time'][:16].replace('T', ' ')})")
    except Exception as e:  # noqa: BLE001
        print(f"No se pudo consultar Backblaze: {e}")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    log(f"--- {cmd}")
    try:
        if cmd == "comprobar":
            cmd_comprobar()
        elif cmd == "actualizar":
            sys.exit(cmd_actualizar())
        elif cmd.startswith("ajustes:"):
            cmd_ajustes(cmd[8:])
        elif cmd == "sembrar":
            cmd_sembrar()
        elif cmd == "llaves":
            sys.exit(cmd_llaves())
        elif cmd == "desinstalar" and WINDOWS:
            sys.exit(cmd_desinstalar())
        elif cmd == "buscar-juego" and WINDOWS:
            sys.exit(cmd_buscar_juego(sys.argv[2] if len(sys.argv) > 2 else None))
        elif cmd == "estado":
            cmd_estado()
        elif cmd == "configurar-windows" and WINDOWS:
            sys.exit(cmd_configurar_windows(sys.argv[2] if len(sys.argv) > 2 else None))
        elif cmd == "lutris" and len(sys.argv) > 2 and sys.argv[2] in ("poner", "quitar"):
            cmd_lutris(sys.argv[2])
        else:
            print(__doc__)
    except Exception as e:  # noqa: BLE001  el launcher nunca se queda esperando
        log(f"falló: {e!r}")
        orden("ERROR", str(e)[:200])


if __name__ == "__main__":
    main()

"""Actualizar el MCP desde GitHub sin consola: lo usa la herramienta `actualizar_mcp` y el instalador (`python actualizar.py --marcar`).

Solo libreria estandar. La direccion es fija (rama main del repositorio del equipo): nada de lo que llegue en una conversacion puede cambiarla.
No toca perfiles, cache, el entorno virtual ni config.toml del PC. El codigo nuevo se usa al reiniciar Claude Desktop.
"""
from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

import salud

REPO = "juancarmona721/schaller-diseno-mcp"
URL_VERSION = f"https://api.github.com/repos/{REPO}/commits/main"
URL_ZIP = f"https://github.com/{REPO}/archive/refs/heads/main.zip"
MARCA = "version_instalada.txt"                 # la version de una instalacion sin git
CARPETAS_DEL_PC = {".git", ".venv", "perfiles", "cache", "debug", "logs", "operaciones"}
ARCHIVOS_DEL_PC = {"config.toml", "estado_conexion.json", MARCA}


def _bajar(url: str, timeout_s: float) -> bytes:
    pedido = urllib.request.Request(url, headers={"User-Agent": "schaller-mcp", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(pedido, timeout=timeout_s) as r:
        return r.read()


def version_publicada(timeout_s: float = 4.0) -> str:
    return str(json.loads(_bajar(URL_VERSION, timeout_s))["sha"])[:7]


def version_local(aqui: Path) -> str | None:
    """Commit instalado, o None si no se sabe."""
    if (aqui / ".git").exists():
        v = salud.version_mcp(aqui)
        return v[:7] if v and "." not in v else None
    try:
        return (aqui / MARCA).read_text(encoding="utf-8").strip()[:7] or None
    except OSError:
        return None


def _rama(aqui: Path) -> str | None:
    try:
        cabeza = (aqui / ".git" / "HEAD").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return cabeza.rsplit("/", 1)[-1] if cabeza.startswith("ref:") else None


def estado(aqui: Path, timeout_s: float = 4.0) -> dict:
    local = version_local(aqui)
    try:
        nueva = version_publicada(timeout_s)
    except Exception as e:                       # sin internet, GitHub caido o repositorio privado
        return {"ok": False, "error": "sin_acceso_a_github", "instalada": local, "detalle": f"No pude consultar la version publicada: {type(e).__name__}."}
    return {"ok": True, "instalada": local, "publicada": nueva, "al_dia": local == nueva}


def _copiar_zip(datos: bytes, aqui: Path) -> tuple[int, str | None]:
    """Copia el zip de GitHub sobre la instalacion. Primero comprueba que este completo y que todo el Python compile: si no, no toca nada."""
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        nuevos = {}
        for info in z.infolist():
            partes = Path(info.filename).parts[1:]               # quita la carpeta raiz "repo-main/"
            if info.is_dir() or not partes or ".." in partes or partes[0] in CARPETAS_DEL_PC or partes[-1] in ARCHIVOS_DEL_PC:
                continue
            nuevos[Path(*partes)] = z.read(info)
        commit = z.comment.decode("ascii", "ignore").strip()[:7] or None
    if Path("server.py") not in nuevos or not any(p.parts[0] == "sondas" for p in nuevos):
        raise ValueError("la descarga esta incompleta")
    for ruta, contenido in nuevos.items():
        if ruta.suffix == ".py":
            compile(contenido, str(ruta), "exec")
    cambiados = 0
    for ruta, contenido in nuevos.items():
        destino = aqui / ruta
        if destino.is_file() and destino.read_bytes() == contenido:
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(contenido)
        cambiados += 1
    if not (aqui / "config.toml").is_file():
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            for info in z.infolist():
                if Path(info.filename).parts[1:] == ("config.toml",):
                    (aqui / "config.toml").write_bytes(z.read(info))
    return cambiados, commit


def actualizar(aqui: Path) -> dict:
    antes = estado(aqui, timeout_s=10.0)
    if not antes.get("ok"):
        return antes
    if antes["al_dia"]:
        return {**antes, "actualizado": False, "detalle": "Ya tienes la ultima version."}
    requisitos = aqui / "requirements.txt"
    previos = requisitos.read_bytes() if requisitos.is_file() else b""
    try:
        if (aqui / ".git").exists():
            if _rama(aqui) != "main" or not shutil.which("git"):
                return {"ok": False, "error": "no_se_puede_aqui", "detalle": "Esta copia es de desarrollo (otra rama) o no hay git: usa el instalador."}
            r = subprocess.run(["git", "-C", str(aqui), "pull", "--ff-only"], capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
            if r.returncode:
                return {"ok": False, "error": "git_pull_fallo", "detalle": "git pull no pudo (hay cambios locales en esta carpeta). Usa el instalador."}
        else:
            _, commit = _copiar_zip(_bajar(URL_ZIP, 90.0), aqui)
            (aqui / MARCA).write_text(commit or antes["publicada"], encoding="utf-8")
    except Exception as e:
        return {"ok": False, "error": "actualizacion_fallo", "detalle": f"No se actualizo: {type(e).__name__}: {e}"}
    aviso = None
    if requisitos.is_file() and requisitos.read_bytes() != previos:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", str(requisitos)],
                           capture_output=True, timeout=600, stdin=subprocess.DEVNULL)
        if r.returncode:
            aviso = "No pude instalar las dependencias nuevas: corre el instalador."
    return {"ok": True, "actualizado": True, "de": antes["instalada"], "a": version_local(aqui),
            "siguiente_paso": "Cerrar Claude Desktop del todo (bandeja > Salir) y volver a abrirlo.", **({"aviso": aviso} if aviso else {})}


if __name__ == "__main__":
    if "--marcar" in sys.argv:                   # lo llama el instalador justo despues de bajar el zip
        aqui = Path(__file__).resolve().parent
        try:
            (aqui / MARCA).write_text(version_publicada(10.0), encoding="utf-8")
        except Exception:
            pass

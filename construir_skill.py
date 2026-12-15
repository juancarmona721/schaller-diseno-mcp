"""Empaqueta skill/diseno-schaller en skill/diseno-schaller.zip, listo para subir en Claude (Configuracion > Capacidades > Skills).

Uso: python construir_skill.py
"""
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent / "skill"
NOMBRE = "diseno-schaller"


def construir(destino: Path | None = None) -> Path:
    destino = destino or RAIZ / f"{NOMBRE}.zip"
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted((RAIZ / NOMBRE).rglob("*")):
            if f.is_file():
                z.writestr(f.relative_to(RAIZ).as_posix(), f.read_text(encoding="utf-8"))      # texto con saltos LF: el zip sale igual en cualquier PC
    return destino


if __name__ == "__main__":
    print(construir())

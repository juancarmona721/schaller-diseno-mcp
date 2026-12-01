"""Indice de la biblioteca de bloques: busqueda por nombre en milisegundos, sin consultar AutoCAD.

El indice se genera UNA vez leyendo la biblioteca abierta (sonda_simbolos 'indexar') y se guarda en dos sitios:
- local  (~/.schaller-diseno/indice_biblioteca.json): el que genera este PC; manda.
- compartido (indice_compartido/biblioteca.json en el repo): viaja con la instalacion para que un PC recien instalado ya busque.
"""
import difflib
import json
import re
import unicodedata
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RUTA_COMPARTIDO = AQUI / "indice_compartido" / "biblioteca.json"


def _sin_tildes(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn")


def tokens(texto: str) -> list[str]:
    """Palabras en minusculas, sin tildes; letras y numeros pegados se separan ('ci160crds' -> 'ci','160','crds')."""
    t = _sin_tildes(texto).casefold()
    return [p for p in re.findall(r"[a-z]+|\d+", t)]


def marca_de(nombre: str) -> str:
    return nombre.rsplit("_", 1)[-1].strip() if "_" in nombre else ""


def preparar(datos: dict) -> dict:
    """Agrega a cada ficha sus tokens y el tamano real en metros (definicion x unidad de la biblioteca)."""
    u = datos.get("unidad_m")
    for b in datos.get("bloques", []):
        b["_tokens"] = tokens(b["nombre"]) + [t for x in b.get("textos", []) for t in tokens(x)]
        b["_nombre_tokens"] = set(tokens(b["nombre"]))
        td = b.get("tam_colocado") or b.get("tam_definicion")      # la pieza colocada incluye lo que dibuja el bloque (rotulos): es lo que se mide al insertar
        b["tam_m"] = [round(v * u, 4) for v in td] if (td and u) else None
        b["marca"] = marca_de(b["nombre"])
    return datos


def guardar(datos: dict, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    limpio = {k: v for k, v in datos.items() if k not in ("bloques", "nombres", "origen_indice", "sin_cambios", "ok")}
    limpio["bloques"] = [{k: v for k, v in b.items() if not k.startswith("_") and k not in ("tam_m", "marca")} for b in datos["bloques"]]
    ruta.write_text(json.dumps(limpio, ensure_ascii=False, indent=1), encoding="utf-8")


def fusionar(actual: dict | None, leido: dict) -> dict:
    """Indice actual + lo leido de la biblioteca: quita los bloques que ya no estan, suma los nuevos, conserva el resto sin releerlo."""
    vigentes = {n.casefold() for n in leido.get("nombres", [])}
    conservados = [b for b in (actual or {}).get("bloques", []) if b["nombre"].casefold() in vigentes] if vigentes else []
    nuevos = [b for b in leido.get("bloques", []) if b["nombre"].casefold() not in {c["nombre"].casefold() for c in conservados}]
    todos = sorted(conservados + nuevos, key=lambda b: b["nombre"].casefold())
    return {"unidad_m": leido.get("unidad_m") or (actual or {}).get("unidad_m"), "firma": leido.get("firma"), "total": len(todos), "bloques": todos}


def nombres(indice: dict | None) -> list[str]:
    return [b["nombre"] for b in (indice or {}).get("bloques", [])]


def cargar(ruta_local: Path) -> dict | None:
    """El indice local si existe; si no, el compartido del repo; None si no hay ninguno."""
    for r in (ruta_local, RUTA_COMPARTIDO):
        try:
            d = json.loads(Path(r).read_text(encoding="utf-8"))
            if d.get("bloques"):
                d["origen_indice"] = "local" if Path(r) == Path(ruta_local) else "compartido"
                return preparar(d)
        except (OSError, ValueError):
            continue
    return None


def _puntaje(q: str, tokens_bloque: list[str], tokens_nombre: set[str]) -> float:
    """Cuanto casa UNA palabra de la consulta con el bloque (0 = no casa)."""
    if q in tokens_nombre:
        return 4.0
    if q in tokens_bloque:
        return 3.0
    if q.isdigit():
        return 0.0                                          # un numero (78, 160) solo cuenta si es exacto
    if len(q) >= 3:
        if any(t.startswith(q) for t in tokens_nombre):
            return 3.0
        if any(t.startswith(q) for t in tokens_bloque):
            return 2.0
        if any(len(t) >= 3 and q.startswith(t) for t in tokens_nombre):
            return 1.5                                      # 'cctevo' contiene a 'ccte'... y 'umasis' a 'umasi'
        cerca = difflib.get_close_matches(q, [t for t in tokens_nombre if len(t) >= 3], n=1, cutoff=0.78)
        if cerca:
            return 1.0
    return 0.0


def buscar(indice: dict, texto: str, n: int = 5) -> list[dict]:
    """Los n bloques que mejor casan con el texto. Todas las palabras de la consulta deben casar con algo; si ninguno cumple, las
    mejores coincidencias parciales (marcadas parcial=True)."""
    qs = tokens(texto)
    if not qs:
        return []
    exactos, parciales = [], []
    for b in indice.get("bloques", []):
        ps = [_puntaje(q, b["_tokens"], b["_nombre_tokens"]) for q in qs]
        if not any(ps):
            continue
        total = sum(ps) - 0.01 * len(b["nombre"])          # a igualdad, el nombre mas corto (el mas general) gana
        (exactos if all(ps) else parciales).append((total, b, all(ps)))
    elegidos = exactos or parciales
    elegidos.sort(key=lambda x: -x[0])
    return [{"nombre": b["nombre"], "marca": b["marca"], "capa_biblioteca": b.get("capa"), "tam_m": b["tam_m"],
             "con_ficha": b.get("con_ficha"), "textos": b.get("textos", []), "parcial": not completo}
            for _, b, completo in elegidos[:n]]

"""Indice de la biblioteca: busqueda por nombre aproximado, carga local/compartida y herramientas buscar_bloque / indexar_biblioteca."""
import json

import pytest

import indice_biblioteca as ib
import server

NOMBRES = ["Mira R_Davide Groppi", "Mira R DG_Davide Groppi", "Mira_Davide Groppi", "CCTEvo Downlight_78_Targetti",
           "CCTEvo Architectural_78_Targetti", "CCTEvo Architectural_58_Targetti", "Cathode_Davide Groppi", "Umasi S_40_Davide Groppi",
           "Umasi_40_Davide Groppi", "Simbiosis_Davide Groppi", "Louis XIV_Davide Groppi", "Ci200QS Pared_KEF", "Magia_Davide Groppi"]


def _datos():
    return {"unidad_m": 0.001, "total": len(NOMBRES),
            "bloques": [{"nombre": n, "con_ficha": True, "tam_definicion": [1500.0, 1500.0], "textos": [], "capa": "0"} for n in NOMBRES]}


@pytest.fixture
def indice():
    return ib.preparar(_datos())


@pytest.mark.parametrize("texto,esperado", [
    ("mira r", "Mira R_Davide Groppi"), ("CCTE 78", "CCTEvo"), ("cathode", "Cathode_Davide Groppi"), ("Umasi S", "Umasi S_40_Davide Groppi"),
    ("louis xiv", "Louis XIV_Davide Groppi"), ("simbiosi", "Simbiosis_Davide Groppi"), ("ci200qs", "Ci200QS Pared_KEF"), ("MAGIA", "Magia_Davide Groppi"),
])
def test_busqueda_tolerante(indice, texto, esperado):
    r = ib.buscar(indice, texto, 3)
    assert r and esperado in r[0]["nombre"] and not r[0]["parcial"]


def test_un_numero_solo_casa_exacto(indice):
    assert all("_78_" in b["nombre"] for b in ib.buscar(indice, "ccte 78", 5))
    assert ib.buscar(indice, "ccte 99", 5)[0]["parcial"]          # 'ccte' casa, el 99 no: queda como parcial, no como acierto


def test_sin_coincidencias_y_tamano_en_metros(indice):
    assert ib.buscar(indice, "zzzz", 3) == [] and ib.buscar(indice, "", 3) == []
    assert ib.buscar(indice, "magia", 1)[0]["tam_m"] == [1.5, 1.5]


def test_cargar_prefiere_local_y_cae_al_compartido(tmp_path, monkeypatch):
    comp = tmp_path / "comp.json"
    ib.guardar(ib.preparar(_datos()), comp)
    monkeypatch.setattr(ib, "RUTA_COMPARTIDO", comp)
    assert ib.cargar(tmp_path / "no.json")["origen_indice"] == "compartido"
    local = tmp_path / "local.json"
    d = _datos()
    d["bloques"] = d["bloques"][:2]
    ib.guardar(ib.preparar(d), local)
    r = ib.cargar(local)
    assert r["origen_indice"] == "local" and len(r["bloques"]) == 2
    assert "_tokens" not in json.loads(local.read_text(encoding="utf-8"))["bloques"][0]      # lo derivado no se guarda


def test_el_indice_compartido_del_repo_halla_los_productos_pedidos():
    idx = ib.cargar(ib.RUTA_COMPARTIDO.parent / "no_existe.json")
    assert idx and idx["origen_indice"] == "compartido"
    for q in ("mira r", "ccte 78", "cathode", "umasi s", "louis xiv", "magia"):
        assert ib.buscar(idx, q, 1) and not ib.buscar(idx, q, 1)[0]["parcial"], q


def test_herramienta_buscar_bloque(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "RUTA_INDICE", tmp_path / "local.json")
    monkeypatch.setattr(ib, "RUTA_COMPARTIDO", tmp_path / "no_hay.json")
    assert server.buscar_bloque("magia")["error"] == "sin_indice"
    ib.guardar(ib.preparar(_datos()), tmp_path / "local.json")
    r = server.buscar_bloque("cathode")
    assert r["ok"] and r["bloques"][0]["nombre"] == "Cathode_Davide Groppi" and r["indice"] == "local"
    assert "aviso" in server.buscar_bloque("zzzz")


def test_indexar_biblioteca_guarda_el_indice(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "RUTA_INDICE", tmp_path / "local.json")
    monkeypatch.setattr(server.acad, "importar_simbolos", lambda args, **k: {"ok": True, **_datos()} if args.get("indexar") else {"ok": False})
    r = server.indexar_biblioteca()
    assert r["ok"] and r["bloques"] == len(NOMBRES) and (tmp_path / "local.json").exists()


def test_la_guia_manda_a_buscar_el_bloque():
    import guia_diseno
    assert "buscar_bloque" in guia_diseno.FLUJO

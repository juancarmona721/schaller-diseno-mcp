"""Caso real (plano sin capa 'muro'): las recetas de pared no hallaban muros en un recinto; contorno invadia la pared; faltaba leer lo que el usuario selecciona."""
import math

import pytest

import motor_ubicacion as mu
import server

CUARTO = [(0, 0, 6, 0), (6, 0, 6, 4), (6, 4, 0, 4), (0, 4, 0, 0)]
CINTA = "durastrip_ip20"


def test_distancia_de_una_luminaria_a_los_muros_y_lo_que_se_salta():
    piezas = [{"bloque": "Spot", "x": 0.25, "y": 2}, {"bloque": "Spot", "x": 3, "y": 2}, {"bloque": "Durastrip IP20", "x": 0.05, "y": 2},
              {"bloque": "Spot", "x": 0.1, "y": 2, "largo_m": 2}, {"bloque": "Ci200QS Pared", "x": 0.0, "y": 2}]
    r = mu.cerca_de_muros(piezas, CUARTO)
    assert r == [{"pieza": "Spot", "punto": [0.25, 2], "distancia_m": 0.25}]
    assert mu.cerca_de_muros(piezas, CUARTO, u=0.001) and not mu.cerca_de_muros(piezas, [])           # sin muros no opina


def test_contorno_no_rodea_el_lado_pegado_al_muro():
    cama = {"nombre": "cama", "x0": 2.0, "y0": 1.0, "x1": 4.0, "y1": 3.9}                              # cabecera contra el muro norte (y = 4)
    plan, avisos = mu.planear("contorno", cama, {"producto": "cctevo58", "separacion": 0.5}, muros=CUARTO)
    assert max(c["y"] for c in plan) < 3.9 + 0.01 and any("Lado N sin piezas" in a for a in avisos)
    ys = sorted({c["y"] for c in plan})
    assert ys[0] == pytest.approx(0.5) and len(plan) == len({(c["x"], c["y"]) for c in plan})
    assert any(c["x"] == pytest.approx(1.5) and c["y"] == pytest.approx(3.9) for c in plan)           # la columna llega hasta su extremo
    plan, _ = mu.planear("contorno", cama, {"producto": "cctevo58", "separacion": 0.5, "lados": ["S", "E"]}, muros=CUARTO)
    assert {c["x"] for c in plan if c["y"] > 1.0} == {4.5}


def test_contorno_sin_muros_conocidos_rodea_todo_como_antes():
    plan, avisos = mu.planear("contorno", {"nombre": "i", "x0": 0, "y0": 0, "x1": 1, "y1": 3}, {"producto": "cctevo58"})
    assert {c["y"] for c in plan} >= {-0.35, 3.35} and not [a for a in avisos if "sin piezas" in a]


class Cad:
    def __init__(self, zona, muros_de_capas):
        self.zona, self.muros, self.llamadas = zona, muros_de_capas, []

    def diseno(self, args, **kw):
        self.llamadas.append(args)
        if args["op"] == "contexto_varios":
            return {"ok": True, "plano": "P", "hosts": [{"nombre": p["nombre"], "error": "anfitrion_no_encontrado", "detalle": "x"} for p in args["anfitriones"]],
                    "muros": [], "existentes": []}
        if args["op"] == "muros":
            return {"ok": True, "muros": [list(s) for s in self.muros]}
        return {"ok": True, "insertados": len(args.get("colocaciones", []))}


@pytest.fixture
def plano_sin_capa_muro(monkeypatch):
    zona = {"n": 1, "nombre": "Recinto 1", "bbox": [0, 0, 6, 4], "contorno": [[0, 0], [6, 0], [6, 4], [0, 4]], "medidas": {}}
    c = Cad(zona, CUARTO)
    monkeypatch.setattr(server.acad, "diseno", c.diseno)
    monkeypatch.setattr(server, "_zonas_del_plano", lambda *a, **k: {"ok": True, "zonas": [zona], "medidas_plano": {"muros": {"capas_usadas": ["0", "X-PLANO 2"]}}})
    return c


def test_tira_pared_en_un_recinto_usa_su_contorno_como_muros(plano_sin_capa_muro):
    r = server.ubicar_varios([{"receta": "tira_pared", "anfitrion": "recinto 1", "opciones": {"producto": CINTA, "direccion": "O"}}])
    d = r["items"][0]
    assert d["estado"] == "ok" and d["a_colocar"] == 1, d
    assert any("4.00 m" in a for a in d["avisos"])                       # la pared oeste del cuarto, completa


def test_se_piden_los_muros_de_las_capas_que_eligio_el_escaner(plano_sin_capa_muro):
    server.ubicar_varios([{"receta": "pared_frente", "anfitrion": "recinto 1", "opciones": {"producto": "ci200qs", "direccion": "N"}}])
    pedido = next(a for a in plano_sin_capa_muro.llamadas if a["op"] == "muros")
    assert pedido["capas"] == ["0", "X-PLANO 2"] and pedido["cajas"]


def test_las_luces_pegadas_al_muro_se_avisan(plano_sin_capa_muro):
    r = server.ubicar_varios([{"receta": "en_puntos", "opciones": {"producto": "cctevo58", "puntos": [[0.25, 2.0], [3.0, 2.0]]}}], ejecutar=False)
    assert [c["distancia_m"] for c in r["cerca_de_muros"]] == [0.25] and "0,60" in r["aviso_muros"]
    assert r["choques"] == []


def test_leer_seleccion_trae_lo_marcado(monkeypatch):
    visto = []
    monkeypatch.setattr(server.acad, "diseno", lambda a, **k: visto.append(a) or {"ok": True, "seleccion": [{"tipo": "Line", "centro": [1.0, 2.0]}], "ultimo_punto": [4244.1, 1465.7]})
    r = server.leer_seleccion()
    assert visto == [{"op": "seleccion"}] and r["ultimo_punto"] == [4244.1, 1465.7]
    assert "leer_seleccion" in server.mcp._tool_manager._tools

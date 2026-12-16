"""Lo que antes obligaba al asistente a tomar capturas: la isla sin bloque, la pared completa, el largo de una cinta y comprobar lo colocado. Y la skill."""
import math
import re
import zipfile

import pytest

import construir_skill
import guia_diseno
import motor_ubicacion as mu
import server

# Piezas reales de la isla de la cocina del plano de prueba (sin bloque) y dos muebles de la pared.
ISLA = [(368.09, 182.36, 368.71, 183.56), (368.09, 181.16, 368.71, 182.36), (368.71, 182.36, 369.06, 183.56), (368.71, 181.16, 369.06, 182.36),
        (368.09, 184.16, 368.09, 185.36), (368.09, 185.36, 369.06, 185.36), (369.06, 184.16, 369.06, 185.36), (368.09, 183.56, 369.06, 184.16)]
PARED = [(366.61, 182.81, 367.21, 184.01), (366.61, 181.61, 367.21, 182.81)]
CUARTO = [(0, 0, 6, 0), (6, 0, 6, 4), (6, 4, 0, 4), (0, 4, 0, 0)]
CAMA = {"nombre": "cama", "x0": 3.9, "y0": 1.0, "x1": 5.9, "y1": 2.8}              # cabecera al este, pegada al muro
CINTA = "durastrip_ip20"


def test_las_piezas_sueltas_de_la_isla_forman_un_solo_mueble():
    cajas = ISLA + PARED
    grupos = sorted(mu.agrupar_cajas(cajas, 0.02), key=len)
    assert [len(g) for g in grupos] == [2, 8]
    g = [cajas[i] for i in grupos[1]]
    assert (min(c[0] for c in g), min(c[1] for c in g), max(c[2] for c in g), max(c[3] for c in g)) == (368.09, 181.16, 369.06, 185.36)


def test_contorno_rodea_la_isla_sin_tocarla_con_piezas_en_las_esquinas():
    h = {"nombre": "isla", "x0": 0, "y0": 0, "x1": 0.97, "y1": 4.2}
    plan, avisos = mu.planear("contorno", h, {"producto": "cctevo58", "separacion": 0.35})
    pts = {(c["x"], c["y"]) for c in plan}
    assert {(-0.35, -0.35), (1.32, -0.35), (-0.35, 4.55), (1.32, 4.55)} <= pts and len(pts) == len(plan)       # esquinas, sin repetidas
    assert all(not (0 < x < 0.97 and 0 < y < 4.2) for x, y in pts) and "alrededor" in avisos[0]


def test_contorno_con_cantidades_y_corredores_distintos():
    """Orden real: 4 a cada lado en los verticales y 3 en los horizontales, en el eje de cada corredor."""
    h = {"nombre": "isla", "x0": 0, "y0": 0, "x1": 1, "y1": 3}
    plan, _ = mu.planear("contorno", h, {"producto": "cctevo58", "verticales": 4, "horizontales": 3, "separaciones": {"O": 0.43, "E": 0.46, "S": 0.56, "N": 1.23}})
    assert len(plan) == 10
    assert sum(c["x"] == -0.43 for c in plan) == 4 and sum(c["x"] == 1.46 for c in plan) == 4
    assert sum(c["y"] == -0.56 for c in plan) == 3 and sum(c["y"] == 4.23 for c in plan) == 3


def test_tira_pared_cubre_toda_la_pared_de_enfrente_de_la_cama():
    plan, avisos = mu.planear("tira_pared", CAMA, {"producto": CINTA}, muros=CUARTO)                         # cabecera deducida: este -> pared oeste
    (c,) = plan
    assert c["largo_m"] == pytest.approx(4.0) and (c["x"], c["y"]) == (0.05, 2.0) and c["rot"] == pytest.approx(math.pi / 2, abs=1e-4) and c["ancla"] == "bbox"
    (c,), _ = mu.planear("tira_pared", CAMA, {"producto": CINTA, "direccion": "N", "margen": 0.5}, muros=CUARTO)
    assert c["largo_m"] == pytest.approx(5.0) and (c["x"], c["y"]) == (3.0, 3.95) and c["rot"] == 0.0


def test_tira_pared_no_adivina_si_la_pared_no_esta_cerrada():
    with pytest.raises(mu.ErrorUbicacion, match="no se su largo"):
        mu.planear("tira_pared", CAMA, {"producto": CINTA, "direccion": "O"}, muros=[CUARTO[3]])
    with pytest.raises(mu.ErrorUbicacion):
        mu.planear("tira_pared", CAMA, {"producto": CINTA, "direccion": "O"}, muros=[])


def test_en_puntos_acepta_largo_y_da_una_sola_tira():
    (c,), _ = mu.planear("en_puntos", CAMA, {"producto": CINTA, "puntos": [[1, 2]], "largo": 6.15, "rotacion_grados": 90})
    assert c["largo_m"] == 6.15 and c["ancla"] == "bbox"


def test_pared_frente_acepta_una_luminaria_sin_frente():
    plan, avisos = mu.planear("pared_frente", CAMA, {"producto": "cctevo58", "direccion": "O", "n": 2, "separacion": 0.25}, muros=CUARTO)
    assert len(plan) == 2 and "sin girar" in avisos[0]


# ------------------------------------------------------------------------------------------------ servidor
def _diseno(llamadas):
    isla = {"nombre": "mueble@368.57,183.26", "x0": 368.09, "y0": 181.16, "x1": 369.06, "y1": 185.36, "exento": True}
    grande = {"nombre": "mueble@368.00,183.00", "x0": 360, "y0": 175, "x1": 376, "y1": 191, "exento": False}

    def diseno(args, **kw):
        llamadas.append(args)
        if args["op"] == "contexto_varios":
            return {"ok": True, "plano": "P", "muros": [], "existentes": [], "hosts": [{"nombre": p["nombre"], "error": "anfitrion_no_encontrado", "detalle": "x"} for p in args["anfitriones"]]}
        if args["op"] == "muebles_sueltos":
            return {"ok": True, "muebles": [grande, isla]}
        if args["op"] == "anfitriones":
            return {"ok": True, "total": 0, "anfitriones": []}
        return {"ok": True, "insertados": len(args["colocaciones"]), "medido": [[c["bloque"], 0.2, 0.2] for c in args["colocaciones"]]}
    return diseno


def test_la_isla_se_encuentra_y_sirve_de_anfitrion(monkeypatch):
    ll = []
    monkeypatch.setattr(server.acad, "diseno", _diseno(ll))
    r = server.listar_anfitriones(cerca_de=[368.6, 182.9], radio=5)
    isla = next(m for m in r["muebles_sueltos"] if m["exento"])
    r = server.ubicar_varios([{"receta": "centro", "anfitrion": isla["nombre"], "opciones": {"producto": "moon60"}}, {"receta": "centro", "anfitrion": "mueble@1,1", "opciones": {"producto": "moon60"}}],
                             ejecutar=True)
    assert r["items"][0]["piezas"][0][1:3] == [368.575, 183.26] and r["items"][1]["estado"] == "omitido"
    assert r["insercion"]["medido"]                                              # con esto se comprueba sin capturas


def test_una_opcion_que_la_receta_no_usa_se_avisa(monkeypatch):
    monkeypatch.setattr(server.acad, "diseno", _diseno([]))
    r = server.ubicar_varios([{"receta": "centro", "anfitrion": "mueble@368.57,183.26", "opciones": {"producto": "moon60", "largo_m": 3}}])
    assert any("largo_m" in a and "NO usa" in a for a in r["items"][0]["avisos"])
    assert set(mu.OPCIONES_DE_RECETA) == set(mu.RECETAS)


# ------------------------------------------------------------------------------------------------ criterios y skill
def test_los_criterios_prohiben_capturas_y_dicen_que_usar_en_su_lugar():
    e = guia_diseno.ESENCIAL
    assert "no tomes capturas" in e and "medido" in e and "muebles_sueltos" in e and len(e) < 3500
    assert [int(n) for n in re.findall(r"^(\d+)\. ", e, re.M)] == sorted(range(1, 15))


def test_la_skill_es_valida_nombra_cosas_que_existen_y_no_copia_los_criterios(tmp_path):
    t = (construir_skill.RAIZ / construir_skill.NOMBRE / "SKILL.md").read_text(encoding="utf-8")
    cab = t.split("---")[1]
    assert "name: diseno-schaller" in cab and len(re.search(r"description: (.+)", cab).group(1)) <= 1024
    herramientas = set(server.mcp._tool_manager._tools)
    conocidas = herramientas | set(mu.RECETAS) | {"medido", "choques", "margen", "criterios_de_diseno", "cerca_de", "operacion_id", "reemplazar=True", "ejecutar=True", "cerca_de_muros", "como_trabajar", "version_nueva"}
    assert {x for x in re.findall(r"`([^`]+)`", t)} <= conocidas
    assert "Nicole" not in t and "200 mm" not in t                               # los criterios viven en un solo sitio (el MCP): asi no se desactualizan
    z = construir_skill.construir(tmp_path / "s.zip")
    assert zipfile.ZipFile(z).namelist() == ["diseno-schaller/SKILL.md"]


def test_el_zip_versionado_de_la_skill_esta_al_dia():
    with zipfile.ZipFile(construir_skill.RAIZ / "diseno-schaller.zip") as z:
        assert z.read("diseno-schaller/SKILL.md").decode("utf-8") == (construir_skill.RAIZ / construir_skill.NOMBRE / "SKILL.md").read_text(encoding="utf-8")

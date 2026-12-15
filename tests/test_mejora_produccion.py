"""Mejoras salidas de las pruebas reales (dic 2026): criterios siempre a la vista, fila con margen, puntos sin anfitrion, grupos que comparten anfitrion, choques."""
import asyncio
import math

import pytest

import guia_diseno
import motor_ubicacion as mu
import operaciones as op
import server

SALA = {"nombre": "sala", "x0": 0, "y0": 0, "x1": 6.0, "y1": 4.0, "w": 6.0, "h": 4.0}


@pytest.fixture(autouse=True)
def _catalogo_aislado(monkeypatch, tmp_path):
    monkeypatch.setattr(mu, "PRODUCTOS", dict(mu.PRODUCTOS))
    monkeypatch.setattr(mu, "TAM_M", dict(mu.TAM_M))
    monkeypatch.setattr(server, "RUTA_INDICE", tmp_path / "sin_indice_local.json")      # usa el compartido del repo


class Cad:
    """AutoCAD falso: recuerda lo insertado, como el dibujo real, para probar varias llamadas seguidas."""
    def __init__(self, hosts=None):
        self.hosts, self.existentes, self.llamadas = hosts or {}, [], []

    def diseno(self, args, **kw):
        self.llamadas.append(args)
        if args["op"] == "contexto_varios":
            hs = [{"nombre": p["nombre"], "host": self.hosts[p["nombre"]]} if p["nombre"] in self.hosts
                  else {"nombre": p["nombre"], "error": "falta_anfitrion", "detalle": "x"} for p in args["anfitriones"]]
            return {"ok": True, "plano": "P.dwg", "hosts": hs, "muros": [], "existentes": [dict(e) for e in self.existentes]}
        if args["ejecutar"]:
            fuera = {r["handle"] for r in args.get("reemplazos") or []}
            self.existentes = [e for e in self.existentes if e["handle"] not in fuera]
            for c in args["colocaciones"]:
                self.existentes.append({"bloque": c["bloque"], "x": c["x"], "y": c["y"], "item_id": c["item_id"], "handle": f"H{len(self.llamadas)}_{len(self.existentes)}"})
        return {"ok": True, "insertados": len(args["colocaciones"])}


@pytest.fixture
def cad(monkeypatch):
    c = Cad({"sala": SALA})
    monkeypatch.setattr(server.acad, "diseno", c.diseno)
    return c


def puntos(producto, pts, **kw):
    return {"receta": "en_puntos", "opciones": {"producto": producto, "puntos": pts}, **kw}


# ---------------------------------------------------------------- criterios a la vista
def test_los_criterios_llegan_sin_que_nadie_cargue_la_guia(monkeypatch):
    monkeypatch.setattr(server.acad, "estado", lambda timeout_s=10: {"ok": True, "dibujo_activo": "P.dwg"})
    r = server.estado_autocad()
    assert r["dibujo_activo"] == "P.dwg" and r["criterios_de_diseno"] == guia_diseno.ESENCIAL
    assert server.mcp.instructions.startswith("ESENCIAL")                 # algunos clientes recortan las instrucciones: lo importante va primero
    d = {t.name: t.description for t in asyncio.run(server.mcp.list_tools())}
    assert "cortinero" in d["ubicar_varios"] and "margen" in d["ubicar_varios"] and "PRIMERO" in d["estado_autocad"]


def test_la_guia_no_se_contradice_sobre_el_ensayo():
    todo = guia_diseno.ESENCIAL + guia_diseno.FLUJO
    assert 'pide un solo "inserta"' not in todo and "haz el ensayo (sin insertar)" not in todo
    assert "sin pedir ensayo" in guia_diseno.ESENCIAL and len(guia_diseno.ESENCIAL) < 3000
    assert "Nicole" not in todo


def test_sin_hoja_no_se_ofrecen_las_herramientas_del_excel_y_con_hoja_vuelven():
    class Falso:
        class _tool_manager:
            _tools = {n: 1 for n in (*server.HERRAMIENTAS_DE_LA_HOJA, "ubicar_varios")}
    assert server._ocultar_herramientas_sin_hoja(Falso, {"productos": {"ruta_hoja": "x.xlsx"}}) == []
    assert set(server._ocultar_herramientas_sin_hoja(Falso, {"productos": {}})) == set(server.HERRAMIENTAS_DE_LA_HOJA)
    assert list(Falso._tool_manager._tools) == ["ubicar_varios"]


# ---------------------------------------------------------------- linea con margen
def test_linea_con_margen_deja_los_extremos_a_esa_distancia_y_sobre_un_eje():
    plan, avisos = mu.planear("linea", SALA, {"producto": "ci200qr", "n": 4, "margen": 1.0})
    assert [c["x"] for c in plan] == pytest.approx([1.0, 2.333, 3.667, 5.0]) and {c["y"] for c in plan} == {2.0}
    assert "1 m de cada extremo" in avisos[0]
    plan, _ = mu.planear("linea", SALA, {"producto": "ci200qr", "n": 2, "margen": 0.6, "eje": "vertical"})
    assert [c["y"] for c in plan] == pytest.approx([0.6, 3.4]) and {c["x"] for c in plan} == {3.0}


def test_linea_sin_margen_no_cambia_y_con_margen_imposible_lo_dice():
    plan, avisos = mu.planear("linea", SALA, {"producto": "ci200qr", "n": 2})
    assert [c["x"] for c in plan] == pytest.approx([2.0, 4.0]) and avisos == []
    for malo in ({"margen": 3.5}, {"n": 12, "margen": 2.9}, {"eje": "diagonal"}):
        with pytest.raises(mu.ErrorUbicacion):
            mu.planear("linea", SALA, {"producto": "ci200qr", **malo})


def test_linea_con_margen_en_un_dibujo_en_milimetros():
    h = {"nombre": "s", "x0": 0, "y0": 0, "x1": 6000, "y1": 4000}
    plan, _ = mu.planear_en_unidades("linea", h, {"producto": "ci200qr", "n": 2, "margen": 1.0}, [], 0.001)
    assert [c["x"] for c in plan] == pytest.approx([1000, 5000])


# ---------------------------------------------------------------- puntos sin anfitrion
def test_puntos_sin_anfitrion_se_colocan_en_su_capa_y_repetir_no_duplica(cad):
    r = server.ubicar_varios([puntos("Magia", [[2, 2]]), puntos("cctevo58", [[0.5, 1], [0.5, 2], [0.5, 3]])], ejecutar=True)
    assert r["ok"] and r["a_colocar"] == 4 and not r["omitidos"]
    cols = cad.llamadas[1]["colocaciones"]
    assert {c["capa"] for c in cols} == {"SCH_ILUMINACION"} and cols[0]["tam_m"] > 0.5          # con su tamano real: la escala se mide, no se supone
    r2 = server.ubicar_varios([puntos("Magia", [[2, 2]]), puntos("cctevo58", [[0.5, 1], [0.5, 2], [0.5, 3]])], ejecutar=True)
    assert r2["a_colocar"] == 0 and len(cad.existentes) == 4


def test_otra_tanda_de_puntos_en_otro_sitio_no_se_confunde_con_la_primera(cad):
    server.ubicar_varios([puntos("cctevo58", [[1, 1], [2, 1]])], ejecutar=True)
    r = server.ubicar_varios([puntos("cctevo58", [[1, 3], [2, 3]])], ejecutar=True)
    assert r["a_colocar"] == 2 and len(cad.existentes) == 4 and not r["items"][0]["cambiadas"]


def test_una_pareja_cercana_en_puntos_no_se_descarta(cad):
    assert server.ubicar_varios([puntos("Colibri 18", [[1, 1], [1.25, 1]])])["a_colocar"] == 2


def test_cambiar_el_producto_de_un_punto_exige_reemplazar(cad):
    server.ubicar_varios([puntos("cctevo58", [[1, 1]])], ejecutar=True)
    assert server.ubicar_varios([puntos("moon60", [[1, 1]])], ejecutar=True)["a_colocar"] == 0
    server.ubicar_varios([puntos("moon60", [[1, 1]])], ejecutar=True, reemplazar=True)
    assert [e["bloque"] for e in cad.existentes] == ["Moon_60_Davide Groppi"]


def test_puntos_invalidos_se_omiten_sin_frenar(cad):
    r = server.ubicar_varios([{"receta": "en_puntos", "opciones": {"producto": "cctevo58"}}, puntos("cctevo58", [[1, 1]])])
    assert r["a_colocar"] == 1 and r["items"][0]["error"] == "puntos_invalidos"


def test_insertar_bloques_sin_escala_usa_el_camino_que_mide(cad, monkeypatch):
    monkeypatch.setattr(server, "_escribir", lambda a: pytest.fail("no debe insertar a escala 1"))
    r = server.insertar_bloques([{"bloque": "Magia_Davide Groppi", "x": 1, "y": 2}, {"bloque": "Magia_Davide Groppi", "x": 3, "y": 2, "rotacion_grados": 90}], ejecutar=True)
    cols = cad.llamadas[1]["colocaciones"]
    assert r["ok"] and len(cols) == 2 and all(c["tam_m"] and c["capa"] == "SCH_ILUMINACION" for c in cols)
    assert cols[1]["rot"] == pytest.approx(math.pi / 2, abs=1e-4)


# ---------------------------------------------------------------- varios grupos en el mismo anfitrion
def test_dos_productos_en_el_mismo_anfitrion_no_se_pisan(cad):
    a, b = puntos("moon60", [[1, 1], [5, 1]], anfitrion="sala"), puntos("cctevo58", [[1, 3], [5, 3]], anfitrion="sala")
    assert server.ubicar_varios([a, b], ejecutar=True)["a_colocar"] == 4                        # en la misma llamada
    assert len({e["item_id"] for e in cad.existentes}) == 4
    assert server.ubicar_varios([a, b], ejecutar=True)["a_colocar"] == 0                        # repetir no duplica
    r = server.ubicar_varios([puntos("simbiosis", [[3, 2]], anfitrion="sala")], ejecutar=True)   # y en otra llamada
    assert r["a_colocar"] == 1 and len(cad.existentes) == 5


def test_mover_un_grupo_no_borra_el_otro_del_mismo_anfitrion(cad):
    """Caso real: mover las Colibri con reemplazar=True cuando las Moon comparten anfitrion."""
    server.ubicar_varios([puntos("moon60", [[1, 1], [5, 1]], anfitrion="sala"), puntos("cctevo58", [[1, 3], [5, 3]], anfitrion="sala")], ejecutar=True)
    server.ubicar_varios([puntos("cctevo58", [[1, 2], [5, 2]], anfitrion="sala")], ejecutar=True, reemplazar=True)
    assert sorted((e["bloque"][:4], e["y"]) for e in cad.existentes) == [("CCTE", 2), ("CCTE", 2), ("Moon", 1), ("Moon", 1)]


def test_dos_filas_del_mismo_producto_en_una_llamada(cad):
    fila = {"receta": "linea", "anfitrion": "sala"}
    r = server.ubicar_varios([{**fila, "opciones": {"producto": "cctevo58", "n": 2, "margen": 1, "offset": o}} for o in (-1, 1)], ejecutar=True)
    assert r["a_colocar"] == 4


# ---------------------------------------------------------------- choques
def test_avisa_si_dos_piezas_se_montan_y_calla_si_no(cad):
    r = server.ubicar_varios([puntos("Moon 120", [[2, 2]]), puntos("cctevo58", [[2.2, 2], [5, 2]])], ejecutar=True)
    assert len(r["choques"]) == 1 and "aviso_choques" in r
    r = server.ubicar_varios([puntos("simbiosis", [[2, 2.3]])])                                   # contra lo que ya estaba en el dibujo
    assert r["choques"]
    r = server.ubicar_varios([puntos("cctevo58", [[5, 3.5]])])
    assert r["choques"] == [] and r["choques_revisados"] == 1                                  # vacia = revisado y bien (no que falte la revision)


def test_una_tira_larga_choca_solo_a_lo_largo_de_su_eje():
    med = {"tira": (1.8, 0.02), "foco": (0.2, 0.2)}.get
    tira = {"bloque": "tira", "x": 0, "y": 0, "rot": math.pi / 2, "largo_m": 3.0}
    assert mu.choques([tira, {"bloque": "foco", "x": 0, "y": 1.4, "rot": 0}], med)
    assert not mu.choques([tira, {"bloque": "foco", "x": 1.0, "y": 0, "rot": 0}], med)
    assert not mu.choques([tira, {"bloque": "sin medida", "x": 0, "y": 0, "rot": 0}], med)


# ---------------------------------------------------------------- detalles
def test_el_cortinero_lleva_su_nombre_pequeno_hacia_el_cuarto():
    v = {"nombre": "w", "x0": 0, "y0": 0, "x1": 3, "y1": 0.4}
    (c,), _ = mu.planear("cortinero", v, {"lado": "S", "producto": "durastrip_ip20"})
    assert c["etiqueta"]["texto"] == "Durastrip IP20 75W" and c["etiqueta"]["altura"] == 0.035 and c["etiqueta"]["y"] < c["y"]
    (c,), _ = mu.planear("cortinero", v, {"lado": "S", "producto": "durastrip_ip20", "etiquetar": False})
    assert "etiqueta" not in c


def test_el_nombre_exacto_no_se_anuncia_como_ambiguo(cad):
    assert "avisos_productos" not in server.ubicar_varios([puntos("Moon_120_Davide Groppi", [[1, 1]])])


def test_identidad_de_piezas_antiguas_sigue_valiendo():
    plan = op.asignar_ids([{"producto": "a", "bloque": "A", "x": 0, "y": 0}], "d", "h", "centro")
    previo = [{"bloque": "B", "x": 0, "y": 0, "item_id": plan[0]["item_id"], "handle": "1"}]
    nuevas, _, cambiadas = op.sin_duplicados_logico(plan, previo, reemplazar=True)
    assert len(nuevas) == 1 and nuevas[0]["item_id"] == plan[0]["item_id"] and cambiadas[0]["handle"] == "1"

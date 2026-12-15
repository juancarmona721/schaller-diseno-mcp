"""Cortinero sobre ventanas: la cinta se adapta al ancho de cada ventana, a 20 cm, del lado del cuarto. Y la guia con los criterios del equipo."""
import math

import pytest

import guia_diseno
import motor_ubicacion as mu

VENT_H = {"nombre": "Window 26[3]", "x0": 367.217, "y0": 186.857, "x1": 370.284, "y1": 187.257}     # ancho 3.067, grosor 0.4 (medida real del plano de prueba)
VENT_V = {"nombre": "Window 26[5]", "x0": 386.565, "y0": 179.022, "x1": 386.965, "y1": 182.828}     # ancho 3.806, vertical
CINTA = "durastrip_ip68"                                                                            # cualquier cinta del catalogo (el producto lo elige quien llama)


def test_cortinero_se_adapta_al_ancho_de_cada_ventana():
    for v, lado, ancho in ((VENT_H, "N", 3.067), (VENT_V, "E", 3.806), ({**VENT_H, "x1": VENT_H["x0"] + 1.206}, "N", 1.206)):
        plan, _ = mu.planear("cortinero", v, {"lado": lado, "producto": CINTA})
        assert len(plan) == 1 and plan[0]["largo_m"] == pytest.approx(ancho, abs=1e-3)       # nada fijo: sale del ancho de la ventana


def test_cortinero_a_20_cm_de_la_cara_del_lado_del_cuarto():
    cx = (VENT_H["x0"] + VENT_H["x1"]) / 2
    n, _ = mu.planear("cortinero", VENT_H, {"lado": "N", "producto": CINTA})
    s, _ = mu.planear("cortinero", VENT_H, {"lado": "S", "producto": CINTA})
    assert n[0]["y"] == pytest.approx(VENT_H["y1"] + 0.20) and s[0]["y"] == pytest.approx(VENT_H["y0"] - 0.20)
    assert n[0]["x"] == pytest.approx(cx, abs=1e-3) and n[0]["rot"] == 0.0 and n[0]["ancla"] == "bbox"
    e, _ = mu.planear("cortinero", VENT_V, {"lado": "E", "producto": CINTA})
    o, _ = mu.planear("cortinero", VENT_V, {"lado": "O", "producto": CINTA})
    assert e[0]["x"] == pytest.approx(VENT_V["x1"] + 0.20) and o[0]["x"] == pytest.approx(VENT_V["x0"] - 0.20)
    assert e[0]["rot"] == pytest.approx(math.pi / 2, abs=1e-3)
    p, _ = mu.planear("cortinero", VENT_H, {"lado": "N", "producto": CINTA, "separacion": 0.15})     # el rango 15-20 cm se puede ajustar
    assert p[0]["y"] == pytest.approx(VENT_H["y1"] + 0.15)


def test_cortinero_exige_producto_y_lado_valido():
    with pytest.raises(mu.ErrorUbicacion):
        mu.planear("cortinero", VENT_H, {"lado": "N"})                       # sin producto
    with pytest.raises(mu.ErrorUbicacion):
        mu.planear("cortinero", VENT_H, {"lado": "E", "producto": CINTA})    # ventana horizontal: solo N o S
    with pytest.raises(mu.ErrorUbicacion):
        mu.planear("cortinero", VENT_H, {"producto": CINTA})                 # sin lado (el servidor lo deduce de las zonas)


def test_cortinero_con_un_producto_registrado_desde_la_biblioteca(monkeypatch):
    monkeypatch.setattr(mu, "PRODUCTOS", dict(mu.PRODUCTOS))          # lo que se registre aqui no sale de esta prueba
    monkeypatch.setattr(mu, "TAM_M", dict(mu.TAM_M))
    k = mu.registrar_producto("durastrip_ip20_45w", "Durastrip IP20_45W_Targetti", "SCH_ILUMINACION", 1.798)
    plan, _ = mu.planear("cortinero", VENT_H, {"lado": "N", "producto": k})
    assert plan[0]["bloque"] == "Durastrip IP20_45W_Targetti" and plan[0]["tam_m"] == 1.798


def test_cortinero_en_unidades_del_dibujo_en_mm():
    v = {"nombre": "w", "x0": 0, "y0": 0, "x1": 2000.0, "y1": 200.0}                          # dibujo en mm real: ventana de 2 m
    plan, _ = mu.planear_en_unidades("cortinero", v, {"lado": "N", "producto": CINTA}, [], 0.001)
    assert plan[0]["largo_m"] == pytest.approx(2.0) and plan[0]["y"] == pytest.approx(200.0 + 200.0)     # 20 cm = 200 unidades


def test_lado_interior_por_contorno_y_por_cercania():
    cuarto = {"bbox": [366.0, 187.3, 372.0, 191.0], "contorno": [[366.0, 187.3], [372.0, 187.3], [372.0, 191.0], [366.0, 191.0]]}
    assert mu.lado_interior(VENT_H, [cuarto], 1.0)[0] == "N"
    assert mu.lado_interior(VENT_H, [{"bbox": None, "centro": [368.7, 189.5]}], 1.0)[0] == "N"       # sin contorno: centro en metros
    with pytest.raises(mu.ErrorUbicacion):
        mu.lado_interior(VENT_H, [], 1.0)                                                          # sin zonas no adivina
    with pytest.raises(mu.ErrorUbicacion):
        mu.lado_interior(VENT_H, [{"bbox": [368.0, 185.0, 369.0, 189.0]}], 1.0)                   # empate: no adivina


def test_pareja_con_la_receta_cuadricula_existente():
    sala = {"nombre": "z", "x0": 0, "y0": 0, "x1": 4.0, "y1": 2.0}
    plan, _ = mu.planear("cuadricula", sala, {"producto": CINTA, "filas": 1, "columnas": 2, "separacion_x": 0.4})
    assert len(plan) == 2 and plan[0]["y"] == plan[1]["y"] and abs(plan[1]["x"] - plan[0]["x"]) == pytest.approx(0.4)
    plan, _ = mu.planear("cuadricula", sala, {"producto": CINTA, "filas": 2, "columnas": 1, "separacion_y": 0.6})
    assert plan[0]["x"] == plan[1]["x"] and abs(plan[1]["y"] - plan[0]["y"]) == pytest.approx(0.6)


def test_la_guia_trae_los_criterios_sin_sesgos_ni_listas_por_producto():
    t = guia_diseno.FLUJO
    for frase in ("MISMO EJE", "CRITERIOS DE DISENO DEL EQUIPO", "07U302410IN", "07U302410XO", "07U302405IN", "07U302415IN", "cabecero de la cama",
                  "hasta ~200 mm pequena", "mas de 300 mm grande: 60 cm", "cortinero"):
        assert frase in t, frase
    ini = t.index("CRITERIOS DE DISENO DEL EQUIPO")
    seccion = t[ini:t.index("ANTES DE EMPEZAR")]
    for prohibido in ("Nicole", "Mira R", "CCT 58", "CCT 78", "Nulla"):               # ni quien dio la regla ni ejemplos de productos (sesgan al modelo)
        assert prohibido not in seccion, prohibido

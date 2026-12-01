"""Indice de la biblioteca: lectura incremental, reconocimiento por contenido (no por nombre de archivo) y productos del indice en ubicar_varios."""
import sys
from pathlib import Path

import pytest

import indice_biblioteca as ib
import motor_ubicacion as mu
import server

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sondas"))
import sonda_simbolos as ss  # noqa: E402


# ---------------------------------------------------------------------------------------------------------- dobles de AutoCAD
class _Blocks:
    def __init__(self, nombres, entidades=None):
        self.nombres, self.entidades = list(nombres), entidades or {}

    def Item(self, n):
        if n not in self.nombres:
            raise KeyError(n)
        return self.entidades.get(n, [])

    def __iter__(self):
        for n in self.nombres:
            yield type("B", (), {"Name": n, "IsLayout": False, "IsXRef": False})()


class _Ref:
    ObjectName = "AcDbBlockReference"

    def __init__(self, nombre, capa="0", escala=1.0, caja=((0, 0), (100, 50)), handle="1A", pos=(5, 6)):
        self.EffectiveName, self.Layer, self.XScaleFactor = nombre, capa, escala
        self._caja, self.Handle, self.InsertionPoint = caja, handle, pos

    def GetBoundingBox(self):
        return self._caja

    def GetAttributes(self):
        return [type("A", (), {"TextString": "Davide Groppi"})()]


class _Doc:
    def __init__(self, nombre, bloques, modelo=(), insunits=4):
        self.Name, self.Blocks, self.ModelSpace, self._u = nombre, _Blocks(bloques), list(modelo), insunits

    def GetVariable(self, v):
        return self._u


NOMBRES = [f"Producto{i}_Marca" for i in range(60)]


def _biblioteca(nombre="cualquier cosa.dwg", nombres=NOMBRES):
    return _Doc(nombre, nombres, [_Ref(n, "SCH", 0.5, ((0, 0), (200, 100)), f"H{i}", (i, 2 * i)) for i, n in enumerate(nombres)])


# ---------------------------------------------------------------------------------------------------------- lectura y firma
def test_indexar_lee_handle_posicion_y_no_abre_definiciones():
    d = _biblioteca()
    r = ss.indexar(d)
    b = next(x for x in r["bloques"] if x["nombre"] == "Producto3_Marca")
    assert b["handle"] == "H3" and b["posicion"] == [3.0, 6.0] and b["escala_tipica"] == 0.5 and b["capa"] == "SCH"
    assert b["tam_colocado"] == [200.0, 100.0] and b["tam_definicion"] == [400.0, 200.0]      # la definicion = pieza colocada / escala
    assert r["unidad_m"] == 0.001 and len(r["nombres"]) == 60 and r["firma"] == ss.firma_nombres(NOMBRES)


def test_indexar_incremental_solo_lee_lo_nuevo_y_no_recorre_si_nada_cambio():
    d = _biblioteca(nombres=NOMBRES + ["Nuevo_Marca"])
    r = ss.indexar(d, conocidos=NOMBRES)
    assert [x["nombre"] for x in r["bloques"]] == ["Nuevo_Marca"] and not r.get("sin_cambios")
    sin_modelo = _Doc("x.dwg", NOMBRES)
    sin_modelo.ModelSpace = None                          # si intentara recorrer el modelo, fallaria
    r2 = ss.indexar(sin_modelo, conocidos=NOMBRES)
    assert r2["sin_cambios"] is True and r2["bloques"] == []


def test_fusionar_conserva_suma_y_quita():
    actual = {"unidad_m": 0.001, "bloques": [{"nombre": "A"}, {"nombre": "B"}]}
    leido = {"unidad_m": 0.001, "firma": "f", "nombres": ["B", "C"], "bloques": [{"nombre": "C"}]}
    f = ib.fusionar(actual, leido)
    assert [b["nombre"] for b in f["bloques"]] == ["B", "C"] and f["firma"] == "f"


def test_tam_m_usa_la_pieza_colocada():
    d = ib.preparar({"unidad_m": 0.001, "bloques": [{"nombre": "X_M", "tam_definicion": [100, 50], "tam_colocado": [300, 200], "textos": []}]})
    assert d["bloques"][0]["tam_m"] == [0.3, 0.2]


# ---------------------------------------------------------------------------------------------------------- reconocer la biblioteca por contenido
def test_detecta_la_biblioteca_aunque_se_llame_distinto():
    plano = _Doc("casa.dwg", ["Otro"])
    otra = _Doc("hoja.dwg", ["Z1", "Z2"])
    lib = _biblioteca("Mi Libreria Final (copia 3).dwg")
    doc, err = ss.detectar_biblioteca([plano, otra, lib], NOMBRES, excluir=plano)
    assert doc is lib and err is None


def test_sin_biblioteca_abierta_dice_cual_es_el_problema():
    doc, err = ss.detectar_biblioteca([_Doc("casa.dwg", ["Otro"])], NOMBRES)
    assert doc is None and "biblioteca" in err


# ---------------------------------------------------------------------------------------------------------- productos del indice
@pytest.fixture
def indice_en_disco(tmp_path, monkeypatch):
    datos = {"unidad_m": 0.001, "bloques": [
        {"nombre": "Magia_Davide Groppi", "con_ficha": True, "tam_colocado": [1500.0, 970.0], "textos": [], "capa": "0"},
        {"nombre": "Ci200QS Pared_KEF", "con_ficha": True, "tam_colocado": [583.0, 100.0], "textos": [], "capa": "0"},
        {"nombre": "Mira R_Davide Groppi", "con_ficha": True, "tam_colocado": [90.0, 90.0], "textos": [], "capa": "0"}]}
    ib.guardar(ib.preparar(datos), tmp_path / "local.json")
    monkeypatch.setattr(server, "RUTA_INDICE", tmp_path / "local.json")
    monkeypatch.setattr(mu, "PRODUCTOS", dict(mu.PRODUCTOS))
    monkeypatch.setattr(mu, "TAM_M", dict(mu.TAM_M))


def test_un_producto_fuera_del_catalogo_se_resuelve_con_el_indice(indice_en_disco):
    items = [{"receta": "centro", "anfitrion": "isla", "opciones": {"producto": "magia"}}]
    items, hallados, avisos = server._resolver_productos_del_indice(items)
    clave = items[0]["opciones"]["producto"]
    assert hallados == {"magia": "Magia_Davide Groppi"} and clave in mu.PRODUCTOS and not avisos
    assert mu.PRODUCTOS[clave]["bloque"] == "Magia_Davide Groppi" and mu.PRODUCTOS[clave]["capa"] == "SCH_ILUMINACION"
    assert mu.TAM_M[clave] == 1.5                                    # tamano real en m: de ahi sale la escala 0.001 al medirlo
    c = mu.colocacion(clave, 1.0, 2.0)
    assert c["bloque"] == "Magia_Davide Groppi" and c["tam_m"] == 1.5


def test_los_bloques_de_audio_van_a_su_capa_y_los_del_catalogo_no_se_tocan(indice_en_disco):
    items = [{"receta": "centro", "anfitrion": "a", "opciones": {"producto": "Ci200QS pared"}},
             {"receta": "centro", "anfitrion": "b", "opciones": {"producto": "cctevo58"}}]
    items, hallados, _ = server._resolver_productos_del_indice(items)
    assert mu.PRODUCTOS[items[0]["opciones"]["producto"]]["capa"] == "SCH_AUDIO" and items[1]["opciones"]["producto"] == "cctevo58"
    assert list(hallados) == ["Ci200QS pared"]


def test_si_no_casa_avisa_y_deja_el_valor(indice_en_disco):
    items = [{"receta": "centro", "anfitrion": "a", "opciones": {"producto": "zzzz"}}]
    items, hallados, avisos = server._resolver_productos_del_indice(items)
    assert items[0]["opciones"]["producto"] == "zzzz" and hallados == {} and "buscar_bloque" in avisos[0]


def test_indexar_biblioteca_incremental_por_la_herramienta(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "RUTA_INDICE", tmp_path / "local.json")
    monkeypatch.setattr(ib, "RUTA_COMPARTIDO", tmp_path / "no_hay.json")
    llamadas = []

    def falso(args, **k):
        llamadas.append(args)
        if args.get("conocidos") is not None:
            return {"ok": True, "sin_cambios": True, "nombres": NOMBRES, "firma": "f", "total": len(NOMBRES), "bloques": []}
        return {"ok": True, **ss.indexar(_biblioteca())}
    monkeypatch.setattr(server.acad, "importar_simbolos", falso)
    r1 = server.indexar_biblioteca()
    assert r1["ok"] and r1["bloques"] == 60 and r1["nuevos"] == 60 and llamadas[0]["conocidos"] is None
    r2 = server.indexar_biblioteca()
    assert r2["sin_cambios"] is True and llamadas[1]["nombres_indice"] and len(llamadas[1]["conocidos"]) == 60


def test_sin_indice_ni_nombre_nunca_se_indexa_el_dibujo_activo(monkeypatch, capsys):
    """El documento activo puede ser el plano: solo vale una biblioteca Schaller reconocida por su nombre."""
    import json
    plano = _Doc("casa.dwg", ["Otro"])
    lib = _biblioteca("bloques schaller_corregido.dwg")

    class App:
        Documents = [plano, lib]
        ActiveDocument = plano

    class Win:
        @staticmethod
        def GetActiveObject(_):
            return App

    class Py:
        @staticmethod
        def CoInitialize():
            pass

    monkeypatch.setitem(sys.modules, "pythoncom", Py)
    monkeypatch.setitem(sys.modules, "win32com", type("W", (), {"client": Win}))
    monkeypatch.setitem(sys.modules, "win32com.client", Win)
    monkeypatch.setattr(sys, "argv", ["x", json.dumps({"indexar": True})])
    r = ss.main()
    assert r["ok"] and r["biblioteca_usada"] == "bloques schaller_corregido.dwg"
    App.Documents = [plano, _Doc("otro.dwg", ["Z"])]
    r2 = ss.main()
    assert r2["ok"] is False and r2["error"] == "origen_no_valido"

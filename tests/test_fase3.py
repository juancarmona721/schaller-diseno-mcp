import math

import pytest

import sonda_escribir as pe
import server

MK = lambda x, y, z=0.0: (x, y, z)  # noqa: E731  (punto simple en vez de VARIANT COM)


# ---------- AutoCAD de mentira que registra todo lo que se le escribe ----------
class Coleccion:
    def __init__(self, nombres=()):
        self.nombres = set(nombres)
        self.agregados = []

    def Item(self, n):
        if n not in self.nombres:
            raise KeyError(n)
        return n

    def Add(self, *a):
        self.agregados.append(a)
        nombre = a[-1]
        self.nombres.add(nombre)
        return Bloque()


class Bloque:
    def __init__(self):
        self.hecho = []

    def AddCircle(self, c, r):
        self.hecho.append(("circulo", r))

    def AddText(self, t, p, h):
        self.hecho.append(("texto", t, h))


class Ref:
    Handle = "ABC"
    Layer = None


class Modelo:
    def __init__(self, n):
        self.n, self.insertados = n, []

    @property
    def Count(self):
        return self.n

    def InsertBlock(self, p, nombre, ex, ey, ez, rot):
        r = Ref()
        self.insertados.append((p, nombre, rot, r))
        return r


class Doc:
    def __init__(self, objetos=0, bloques=(), capas=()):
        self.ModelSpace, self.Blocks, self.Layers = Modelo(objetos), Coleccion(bloques), Coleccion(capas)


def op(doc, **kw):
    return pe.ejecutar_op(doc, {"max_objetos": 300, **kw}, mk=MK)


# ---------- proteccion: ensayo, dibujo grande, insertar ----------
def lote(doc, puntos=((0, 0, 0),), capa="DL-TEST-X", **kw):
    return op(doc, op="insertar_varios", grupos=[{"nombre": "58a", "capa": capa, "puntos": [list(p) for p in puntos]}], **kw)


def test_se_niega_en_dibujo_grande_sin_confirmacion():
    d = Doc(objetos=12046, bloques=["58a"])
    r = lote(d, ejecutar=True)
    assert r["ok"] is False and r["error"] == "dibujo_grande_requiere_confirmacion"
    assert d.ModelSpace.insertados == [] and d.Layers.agregados == []


def test_insertar_requiere_que_el_bloque_exista():
    d = Doc()
    r = lote(d, ejecutar=True)
    assert r["error"] == "bloque_no_existe" and r["faltan"] == ["58a"] and d.ModelSpace.insertados == []


def test_ensayo_insertar_no_escribe():
    d = Doc(bloques=["58a"])
    r = lote(d, ejecutar=False)
    assert r["ok"] and r["ejecutado"] is False and r["grupos"][0]["capa_existia"] is False
    assert d.ModelSpace.insertados == [] and d.Layers.agregados == []


def test_insertar_ejecutar_crea_capa_pone_rotacion_y_capa():
    d = Doc(bloques=["58a"])
    r = lote(d, puntos=[(1, 2, 90), (3.5, 4, 90)], capa="DL-TEST-ILUMINACION", ejecutar=True)
    assert r["total_insertados"] == 2 and r["grupos"][0]["handles"] == ["ABC", "ABC"]
    assert d.Layers.agregados and "DL-TEST-ILUMINACION" in d.Layers.nombres
    (p, nombre, rot, ref) = d.ModelSpace.insertados[0]
    assert p == (1.0, 2.0, 0) and nombre == "58a" and math.isclose(rot, math.pi / 2) and ref.Layer == "DL-TEST-ILUMINACION"


def test_insertar_no_recrea_capa_existente():
    d = Doc(bloques=["58a"], capas=["DL-TEST-ILUMINACION"])
    lote(d, capa="DL-TEST-ILUMINACION", ejecutar=True)
    assert d.Layers.agregados == []


def test_operacion_desconocida():
    assert op(Doc(), op="borrar_todo")["error"] == "operacion_desconocida"

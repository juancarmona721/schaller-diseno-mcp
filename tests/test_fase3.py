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


# ---------- proteccion: ensayo, dibujo grande, no pisar ----------
def test_ensayo_crear_bloque_no_escribe_nada():
    d = Doc()
    r = op(d, op="crear_bloque", nombres=["58a"], tamano=100, ejecutar=False)
    assert r["ok"] and r["ejecutado"] is False and r["bloques"] == {"58a": "se_crearia"}
    assert d.Blocks.agregados == []


def test_crear_bloque_ejecutar_crea_circulo_y_texto():
    d = Doc()
    r = op(d, op="crear_bloque", nombres=["58a"], tamano=100, ejecutar=True)
    assert r["bloques"] == {"58a": "creado"} and "58a" in d.Blocks.nombres


def test_crear_bloque_existente_no_se_toca():
    d = Doc(bloques=["58a"])
    r = op(d, op="crear_bloque", nombres=["58a", "ohm"], tamano=50, ejecutar=True)
    assert r["bloques"]["58a"].startswith("ya_existia") and r["bloques"]["ohm"] == "creado"
    assert len(d.Blocks.agregados) == 1  # solo se agrego 'ohm'


def test_se_niega_en_dibujo_grande_sin_confirmacion():
    d = Doc(objetos=12046)
    for o in ({"op": "crear_bloque", "nombres": ["x"], "tamano": 1}, {"op": "insertar", "nombre": "x", "capa": "C", "puntos": [[0, 0]]}):
        r = op(d, ejecutar=True, **o)
        assert r["ok"] is False and r["error"] == "dibujo_grande_requiere_confirmacion"
    assert d.Blocks.agregados == [] and d.ModelSpace.insertados == [] and d.Layers.agregados == []


def test_insertar_requiere_que_el_bloque_exista():
    r = op(Doc(), op="insertar", nombre="58a", capa="DL-TEST-X", puntos=[[0, 0]], ejecutar=True)
    assert r["error"] == "bloque_no_existe"


def test_ensayo_insertar_no_escribe():
    d = Doc(bloques=["58a"])
    r = op(d, op="insertar", nombre="58a", capa="DL-TEST-X", puntos=[[1, 2]], ejecutar=False)
    assert r["ok"] and r["ejecutado"] is False and r["capa_existia"] is False
    assert d.ModelSpace.insertados == [] and d.Layers.agregados == []


def test_insertar_ejecutar_crea_capa_pone_rotacion_y_capa():
    d = Doc(bloques=["58a"])
    r = op(d, op="insertar", nombre="58a", capa="DL-TEST-ILUMINACION", puntos=[[1, 2], [3.5, 4]], rotacion_grados=90, ejecutar=True)
    assert r["cantidad"] == 2 and r["handles"] == ["ABC", "ABC"]
    assert d.Layers.agregados and "DL-TEST-ILUMINACION" in d.Layers.nombres
    (p, nombre, rot, ref) = d.ModelSpace.insertados[0]
    assert p == (1.0, 2.0, 0) and nombre == "58a" and math.isclose(rot, math.pi / 2) and ref.Layer == "DL-TEST-ILUMINACION"


def test_insertar_no_recrea_capa_existente():
    d = Doc(bloques=["58a"], capas=["DL-TEST-ILUMINACION"])
    op(d, op="insertar", nombre="58a", capa="DL-TEST-ILUMINACION", puntos=[[0, 0]], ejecutar=True)
    assert d.Layers.agregados == []


def test_operacion_desconocida():
    assert op(Doc(), op="borrar_todo")["error"] == "operacion_desconocida"

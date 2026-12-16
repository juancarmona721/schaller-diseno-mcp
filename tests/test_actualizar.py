"""Actualizar sin consola: no pisa lo del PC, no deja una instalacion a medias y avisa cuando hay version nueva."""
import io
import json
import zipfile

import pytest

import actualizar
import server


def _zip(archivos: dict, commit: str = "abc1234def") -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for nombre, texto in archivos.items():
            z.writestr(f"repo-main/{nombre}", texto)
        z.comment = commit.encode()
    return b.getvalue()


NUEVO = {"server.py": "x = 2\n", "sondas/s.py": "y = 1\n", "config.toml": "nuevo", "perfiles/p.json": "ajeno", "requirements.txt": "a\n"}


@pytest.fixture
def instalacion(tmp_path, monkeypatch):
    (tmp_path / "server.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "config.toml").write_text("mio", encoding="utf-8")
    (tmp_path / "requirements.txt").write_bytes(b"a\n")
    (tmp_path / actualizar.MARCA).write_text("0000000", encoding="utf-8")
    descargas = {"version": json.dumps({"sha": "abc1234def"}).encode(), "zip": _zip(NUEVO)}
    monkeypatch.setattr(actualizar, "_bajar", lambda url, t: descargas["zip" if url.endswith(".zip") else "version"])
    return tmp_path, descargas


def test_actualiza_una_instalacion_sin_git_sin_pisar_lo_del_pc(instalacion):
    aqui, _ = instalacion
    r = actualizar.actualizar(aqui)
    assert r["actualizado"] and (r["de"], r["a"]) == ("0000000", "abc1234") and "Claude Desktop" in r["siguiente_paso"]
    assert (aqui / "server.py").read_text() == "x = 2\n" and (aqui / "config.toml").read_text() == "mio" and not (aqui / "perfiles").exists()
    assert actualizar.actualizar(aqui)["actualizado"] is False


@pytest.mark.parametrize("malo", [{"server.py": "def (:\n", "sondas/s.py": ""}, {"server.py": "x = 2\n"}])
def test_una_descarga_rota_o_incompleta_no_toca_nada(instalacion, malo):
    aqui, descargas = instalacion
    descargas["zip"] = _zip(malo)
    r = actualizar.actualizar(aqui)
    assert r["ok"] is False and (aqui / "server.py").read_text() == "x = 1\n" and actualizar.version_local(aqui) == "0000000"


def test_una_copia_de_desarrollo_no_se_toca(instalacion):
    aqui, _ = instalacion
    (aqui / ".git").mkdir()
    (aqui / ".git" / "HEAD").write_text("ref: refs/heads/mejora\n")
    assert actualizar.actualizar(aqui)["error"] == "no_se_puede_aqui" and (aqui / "server.py").read_text() == "x = 1\n"


def test_sin_internet_lo_dice(instalacion, monkeypatch):
    def falla(url, t):
        raise OSError("sin red")
    monkeypatch.setattr(actualizar, "_bajar", falla)
    assert actualizar.actualizar(instalacion[0])["error"] == "sin_acceso_a_github"


def test_la_herramienta_solo_consulta_si_no_se_pide_ejecutar(monkeypatch):
    visto = []
    monkeypatch.setattr(actualizar, "estado", lambda aqui: visto.append("estado") or {"ok": True, "al_dia": False})
    monkeypatch.setattr(actualizar, "actualizar", lambda aqui: visto.append("actualizar") or {"ok": True})
    server.actualizar_mcp()
    assert visto == ["estado"]
    server.actualizar_mcp(ejecutar=True)
    assert visto == ["estado", "actualizar"]


def test_estado_autocad_avisa_de_la_version_nueva_y_da_como_trabajar(monkeypatch):
    monkeypatch.setattr(server.acad, "estado", lambda **k: {"ok": True})
    monkeypatch.setattr(server, "_version_nueva", lambda: "abc1234")
    r = server.estado_autocad()
    assert "actualiza el MCP" in r["version_nueva"] and "Nota para mejorar" in r["como_trabajar"] and r["criterios_de_diseno"]
    monkeypatch.setattr(server, "_version_nueva", lambda: None)
    assert "version_nueva" not in server.estado_autocad()

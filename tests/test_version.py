"""Versión visible: número + fecha y commit de la construcción del instalador."""

from gimnasio import __version__, version


def test_sin_archivo_de_compilacion_muestra_solo_el_numero(tmp_path, monkeypatch):
    monkeypatch.setattr(version, "carpeta_paquete", lambda: tmp_path)
    assert version.version_visible() == __version__


def test_con_archivo_de_compilacion_muestra_fecha_y_commit(tmp_path, monkeypatch):
    # construir.bat (PowerShell 5) lo escribe con BOM; el workflow sin BOM.
    (tmp_path / "compilacion.txt").write_text("﻿02/12/2026 · 2f3e216\n", encoding="utf-8")
    monkeypatch.setattr(version, "carpeta_paquete", lambda: tmp_path)
    assert version.version_visible() == f"{__version__} (02/12/2026 · 2f3e216)"


def test_archivo_vacio_no_rompe(tmp_path, monkeypatch):
    (tmp_path / "compilacion.txt").write_text("\n", encoding="utf-8")
    monkeypatch.setattr(version, "carpeta_paquete", lambda: tmp_path)
    assert version.version_visible() == __version__


def test_la_version_del_instalador_coincide_con_la_del_programa():
    from pathlib import Path
    iss = (Path(__file__).resolve().parents[1] / "empaquetado" / "enforma.iss").read_text(encoding="utf-8-sig")
    assert f'#define Version "{__version__}"' in iss

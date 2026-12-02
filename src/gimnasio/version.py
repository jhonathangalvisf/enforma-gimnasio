"""Versión visible del programa, con la fecha en que se construyó el instalador.

El empaquetado (workflow de Windows y `construir.bat`) escribe
`gimnasio/compilacion.txt` con la fecha y el commit, p. ej. `02/12/2026 · 2f3e216`.
En desarrollo ese archivo no existe y solo se muestra el número de versión.
"""

from __future__ import annotations

from gimnasio import __version__
from gimnasio.rutas import carpeta_paquete

ARCHIVO_COMPILACION = "compilacion.txt"


def datos_compilacion() -> str:
    """Fecha y commit de la construcción, o "" si no se sabe."""
    try:
        texto = (carpeta_paquete() / ARCHIVO_COMPILACION).read_text(encoding="utf-8-sig")
    except OSError:
        return ""
    return texto.strip().splitlines()[0][:60] if texto.strip() else ""


def version_visible() -> str:
    """Ejemplo: "1.1.0 (02/12/2026 · 2f3e216)"; en desarrollo, "1.1.0"."""
    compilacion = datos_compilacion()
    return f"{__version__} ({compilacion})" if compilacion else __version__

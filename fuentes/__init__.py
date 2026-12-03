"""Carga automática de conectores: cada archivo de esta carpeta que defina
FUENTE (y cuyo nombre no empiece por "_") se usa solo. No hay que tocar nada más."""
from __future__ import annotations

import importlib
import pkgutil
from pathlib import Path

from .base import Fuente


def cargar_fuentes() -> list[Fuente]:
    fuentes = []
    carpeta = Path(__file__).parent
    for modulo in sorted(pkgutil.iter_modules([str(carpeta)]), key=lambda m: m.name):
        if modulo.name.startswith("_") or modulo.name == "base":
            continue
        mod = importlib.import_module(f"{__name__}.{modulo.name}")
        fuente = getattr(mod, "FUENTE", None)
        if isinstance(fuente, Fuente):
            fuentes.append(fuente)
    return fuentes

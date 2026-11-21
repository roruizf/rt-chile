"""rt-chile como paquete Python: datos y scripts de la skill (DS 15/2024, Art. 4.1.10 OGUC).

Solo biblioteca estándar; Python 3.8 o superior. Instalado, los datos y scripts viven en rt_chile/data y
rt_chile/scripts; usado desde el repo, en skills/rt-chile/. Los scripts se cargan por ruta, sin tocar sys.path.
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

__version__ = "1.1.0"

_AQUI = Path(__file__).resolve().parent
_SKILL_REPO = _AQUI.parents[1] / "skills" / "rt-chile"


def _base(nombre: str) -> Path:
    empaquetado = _AQUI / nombre
    return empaquetado if empaquetado.is_dir() else _SKILL_REPO / nombre


DATA_DIR = _base("data")
SCRIPTS_DIR = _base("scripts")
_MODULOS: dict = {}


def _script(nombre: str) -> ModuleType:
    if nombre not in _MODULOS:
        privado = "rt_chile._script_" + nombre
        spec = importlib.util.spec_from_file_location(privado, SCRIPTS_DIR / (nombre + ".py"))
        if spec is None or spec.loader is None:
            raise ImportError("no se pudo cargar el script " + nombre)
        modulo = importlib.util.module_from_spec(spec)
        sys.modules[privado] = modulo
        spec.loader.exec_module(modulo)
        _MODULOS[nombre] = modulo
    return _MODULOS[nombre]


def leer_csv(nombre: str) -> list:
    """Filas de DATA_DIR/<nombre> como diccionarios (csv.DictReader, UTF-8)."""
    with (DATA_DIR / nombre).open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


def zona(comuna: str, altitud: float | None = None, lon_oeste: float | None = None) -> dict:
    """Zona térmica, provincia, infiltración, PDA y clima de una comuna (delegado en scripts/zona.py)."""
    return _script("zona").zona(comuna, altitud, lon_oeste)


def ventanas() -> ModuleType:
    """Módulo scripts/ventanas.py (Tablas 3 y 5)."""
    return _script("ventanas")


def u_check() -> ModuleType:
    """Módulo scripts/u_check.py (Tabla 1)."""
    return _script("u_check")


__all__ = ["__version__", "DATA_DIR", "SCRIPTS_DIR", "leer_csv", "zona", "ventanas", "u_check"]

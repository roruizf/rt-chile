"""Los scripts distribuidos siguen siendo Python 3.8 y solo biblioteca estándar.

Revisa un subconjunto verificable desde el 3.12 de desarrollo: (1) que cada script se analice con la gramática 3.8
(`ast.parse(..., feature_version=(3, 8))`), (2) que importe solo módulos de `sys.stdlib_module_names` del intérprete
en curso **menos** los de primer nivel agregados en 3.9–3.11 (`POST_38`), scripts hermanos o `yaml` (opcional), (3) que
declare `from __future__ import annotations` y (4) que no use `str.removeprefix`/`removesuffix` (3.9+). No detecta
todas las APIs posteriores a 3.8; es una red, no una prueba de compatibilidad completa.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
ARCHIVOS = sorted(SCRIPTS.glob("*.py"))
HERMANOS = {p.stem for p in ARCHIVOS}
POST_38 = {"zoneinfo", "graphlib", "tomllib"}
PERMITIDOS = (set(sys.stdlib_module_names) - POST_38) | HERMANOS | {"yaml"}


def _imports(tree: ast.AST) -> set[str]:
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            assert n.level == 0, "import relativo"
            out.add(n.module.split(".")[0])
    return out


def test_hay_scripts():
    assert {"u_check", "ventanas", "zona", "pda"} <= HERMANOS


@pytest.mark.parametrize("ruta", ARCHIVOS, ids=lambda p: p.name)
def test_script_es_python38_y_stdlib(ruta):
    src = ruta.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(ruta), feature_version=(3, 8))
    fuera = _imports(tree) - PERMITIDOS
    assert not fuera, f"{ruta.name} importa fuera de stdlib 3.8/hermanos/yaml: {sorted(fuera)}"
    assert "from __future__ import annotations" in src, ruta.name
    attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert not attrs & {"removeprefix", "removesuffix"}, ruta.name


def test_denylist_detecta_modulos_posteriores():
    tree = ast.parse("import zoneinfo\nfrom graphlib import TopologicalSorter\nimport tomllib\n", feature_version=(3, 8))
    assert _imports(tree) - PERMITIDOS == POST_38

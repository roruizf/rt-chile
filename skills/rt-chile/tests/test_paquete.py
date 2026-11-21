"""Empaquetado rt-chile 1.1.0: API del paquete y contenido del wheel. No toca contenido normativo."""
from __future__ import annotations

import ast
import importlib.util
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
INIT = ROOT / "src" / "rt_chile" / "__init__.py"


def _cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _zona_skill(comuna):
    return _cargar("zona_skill_paquete", ROOT / "skills" / "rt-chile" / "scripts" / "zona.py").zona(comuna)


def test_init_es_sintaxis_python38():
    ast.parse(INIT.read_text(encoding="utf-8"), feature_version=(3, 8))


def test_api_desde_el_repo_sin_tocar_sys_path():
    antes = list(sys.path)
    rt = _cargar("rt_chile_fuente", INIT)
    assert rt.__version__ == "1.1.0"
    assert rt.DATA_DIR == ROOT / "skills" / "rt-chile" / "data"
    assert rt.zona("Castro") == _zona_skill("Castro")
    assert rt.leer_csv("ds15_t01_u_rt_residencial.csv")[0]["zona"] == "A"
    assert sys.path == antes


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv no disponible")
def test_wheel_contenido(tmp_path):
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(tmp_path), str(ROOT)], check=True, capture_output=True)
    (wheel,) = tmp_path.glob("rt_chile-1.1.0-*.whl")
    nombres = zipfile.ZipFile(wheel).namelist()
    assert "rt_chile/__init__.py" in nombres
    assert "rt_chile/data/zonas_comunas.csv" in nombres
    assert "rt_chile/scripts/zona.py" in nombres
    assert not [n for n in nombres if "__pycache__" in n or n.endswith(".pyc") or "/tests/" in n]


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv no disponible")
def test_wheel_instalado_en_venv_nuevo(tmp_path):
    dist = tmp_path / "dist"
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(dist), str(ROOT)], check=True, capture_output=True)
    (wheel,) = dist.glob("rt_chile-1.1.0-*.whl")
    venv = tmp_path / "venv"
    subprocess.run(["uv", "venv", "--python", "3.12", str(venv)], check=True, capture_output=True)
    python = venv / "bin" / "python"
    subprocess.run(["uv", "pip", "install", "--python", str(python), str(wheel)], check=True, capture_output=True)
    salida = subprocess.run(
        [str(python), "-c", "import json, rt_chile; print(json.dumps(rt_chile.zona('Castro')))"],
        check=True, capture_output=True, text=True, cwd=tmp_path,
    ).stdout
    assert json.loads(salida) == _zona_skill("Castro")

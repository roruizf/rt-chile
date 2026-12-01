"""Empaquetado rt-chile 1.2.0: API del paquete y contenido del wheel. No toca contenido normativo."""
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
    assert rt.__version__ == "1.2.0"
    assert rt.DATA_DIR == ROOT / "skills" / "rt-chile" / "data"
    assert rt.zona("Castro") == _zona_skill("Castro")
    assert rt.leer_csv("ds15_t01_u_rt_residencial.csv")[0]["zona"] == "A"
    assert sys.path == antes


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv no disponible")
def test_wheel_contenido(tmp_path):
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(tmp_path), str(ROOT)], check=True, capture_output=True)
    (wheel,) = tmp_path.glob("rt_chile-1.2.0-*.whl")
    nombres = zipfile.ZipFile(wheel).namelist()
    assert "rt_chile/__init__.py" in nombres
    assert "rt_chile/data/zonas_comunas.csv" in nombres
    assert "rt_chile/scripts/zona.py" in nombres
    assert not [n for n in nombres if "__pycache__" in n or n.endswith(".pyc") or "/tests/" in n]


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv no disponible")
def test_wheel_instalado_en_venv_nuevo(tmp_path):
    dist = tmp_path / "dist"
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(dist), str(ROOT)], check=True, capture_output=True)
    (wheel,) = dist.glob("rt_chile-1.2.0-*.whl")
    venv = tmp_path / "venv"
    subprocess.run(["uv", "venv", "--python", "3.12", str(venv)], check=True, capture_output=True)
    python = venv / "bin" / "python"
    subprocess.run(["uv", "pip", "install", "--python", str(python), str(wheel)], check=True, capture_output=True)
    salida = subprocess.run(
        [str(python), "-c", "import json, rt_chile; print(json.dumps(rt_chile.zona('Castro')))"],
        check=True, capture_output=True, text=True, cwd=tmp_path,
    ).stdout
    assert json.loads(salida) == _zona_skill("Castro")


NUEVOS_SCRIPTS = ("condensacion.py", "soluciones.py", "esquemas.py")
NUEVOS_CSV = ("pda_otras_exigencias.csv", "ventanas_techumbre_ds15.csv", "res1802_condiciones.csv")


def test_accesores_nuevos_sin_tocar_sys_path():
    antes = list(sys.path)
    rt = _cargar("rt_chile_fuente_accesores", INIT)
    for nombre in ("condensacion", "soluciones", "esquemas"):
        assert hasattr(getattr(rt, nombre)(), "__file__")
        assert sys.path == antes, nombre
    assert {"condensacion", "soluciones", "esquemas", "informe"} <= set(rt.__all__)
    assert "sys.path" in rt.informe.__doc__  # documentado: informe.py sí agrega su carpeta


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv no disponible")
def test_wheel_trae_scripts_y_csv_nuevos_sin_oraculo(tmp_path):
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(tmp_path), str(ROOT)], check=True, capture_output=True)
    (wheel,) = tmp_path.glob("rt_chile-1.2.0-*.whl")
    nombres = zipfile.ZipFile(wheel).namelist()
    for s in NUEVOS_SCRIPTS:
        assert f"rt_chile/scripts/{s}" in nombres, s
    for c in NUEVOS_CSV:
        assert f"rt_chile/data/{c}" in nombres, c
    assert not [n for n in nombres if "oraculo" in n or "recalcular_lo" in n]


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv no disponible")
def test_condensacion_desde_venv_nuevo(tmp_path):
    dist = tmp_path / "dist"
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(dist), str(ROOT)], check=True, capture_output=True)
    (wheel,) = dist.glob("rt_chile-1.2.0-*.whl")
    venv = tmp_path / "venv"
    subprocess.run(["uv", "venv", "--python", "3.12", str(venv)], check=True, capture_output=True)
    python = venv / "bin" / "python"
    subprocess.run(["uv", "pip", "install", "--python", str(python), str(wheel)], check=True, capture_output=True)
    codigo = ("import json, rt_chile; m = {'elemento': 'muro', 'secciones': [{'fraccion': 1, 'capas': ["
              "{'nombre': 'OSB', 'e_m': 0.0111, 'lambda': 0.1, 'mu': 371}, {'nombre': 'EPS', 'e_m': 0.078, 'lambda': 0.0413, 'mu': 35},"
              "{'nombre': 'OSB', 'e_m': 0.0111, 'lambda': 0.1, 'mu': 371}]}]};"
              "r = rt_chile.condensacion().calcular(m, comuna='Dalcahue');"
              "print(json.dumps([rt_chile.__version__, r['secciones']['A']['superficial']['theta_si']]))")
    salida = subprocess.run([str(python), "-c", codigo], check=True, capture_output=True, text=True, cwd=tmp_path).stdout
    version, theta_si = json.loads(salida)
    assert version == "1.2.0" and abs(theta_si - 18.116468) < 1e-4

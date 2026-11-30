import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_install_copy_and_run(tmp_path):
    env = {**os.environ, "HOME": str(tmp_path)}
    subprocess.run(["bash", str(ROOT / "install.sh")], check=True, env=env, capture_output=True)
    for d in (tmp_path / ".claude/skills/rt-chile", tmp_path / ".agents/skills/rt-chile"):
        assert (d / "SKILL.md").exists() and (d / "data/zonas_comunas.csv").exists()
        assert not (d / "tests").exists()
    out = subprocess.run([sys.executable, str(tmp_path / ".agents/skills/rt-chile/scripts/zona.py"), "Temuco"],
                         check=True, capture_output=True, text=True).stdout
    assert json.loads(out)["zona"] in "ABCDEFGHI"
    subprocess.run(["bash", str(ROOT / "install.sh"), "--uninstall"], check=True, env=env, capture_output=True)
    assert not (tmp_path / ".claude/skills/rt-chile").exists()


MSG = "--project necesita un directorio existente"


def _run(*args, home):
    env = {**os.environ, "HOME": str(home)}
    return subprocess.run(["bash", str(ROOT / "install.sh"), *args], env=env, capture_output=True, text=True)


def test_install_project_copia_sin_tests(tmp_path):
    home, proj = tmp_path / "home", tmp_path / "proj"
    home.mkdir(); proj.mkdir()
    r = _run("--project", str(proj), home=home)
    assert r.returncode == 0, r.stderr
    for d in (proj / ".claude/skills/rt-chile", proj / ".agents/skills/rt-chile"):
        assert (d / "SKILL.md").exists() and (d / "data/zonas_comunas.csv").exists()
        assert not (d / "tests").exists() and not (d / "__pycache__").exists()
    assert not (home / ".claude").exists() and not (home / ".agents").exists()
    r2 = _run("--project", str(proj), home=home)
    assert r2.returncode == 0 and "se reemplaza" in r2.stdout


def test_install_project_sin_ruta(tmp_path):
    r = _run("--project", home=tmp_path)
    assert r.returncode == 2 and MSG in r.stderr
    assert list(tmp_path.iterdir()) == []


def test_install_project_ruta_inexistente(tmp_path):
    falta = tmp_path / "no-existe"
    r = _run("--project", str(falta), home=tmp_path)
    assert r.returncode == 2 and MSG in r.stderr
    assert not falta.exists() and list(tmp_path.iterdir()) == []


def test_install_project_ruta_que_es_archivo(tmp_path):
    f = tmp_path / "archivo"
    f.write_text("x")
    r = _run("--project", str(f), home=tmp_path)
    assert r.returncode == 2 and MSG in r.stderr
    assert sorted(p.name for p in tmp_path.iterdir()) == ["archivo"]


def test_install_help_documenta_project(tmp_path):
    r = _run("--help", home=tmp_path)
    assert r.returncode == 0 and "--project <ruta>" in r.stdout

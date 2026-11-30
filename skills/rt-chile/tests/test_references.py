"""Consistencia entre references/ y el manifiesto."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
REFS = ROOT / "skills" / "rt-chile" / "references"


def _nch():
    src = yaml.safe_load((ROOT / "sources" / "manifest.yaml").read_text(encoding="utf-8"))["sources"]
    return [s for s in src if s["license"] == "inn-copyright"]


def test_normas_nch_covers_all_manifest_nch():
    text = (REFS / "normas-nch.md").read_text(encoding="utf-8")
    rows = set(re.findall(r"^\| (\d{3,4}(?:/\d)?) \|", text, re.M))
    for s in _nch():
        code = s["id"].removeprefix("nch").replace("-", "/")
        assert code in rows, f"{code} falta en normas-nch.md"


def test_normas_nch_cited_flag_matches_section():
    text = (REFS / "normas-nch.md").read_text(encoding="utf-8")
    cited_part, _, not_cited_part = text.partition("## Relacionadas que el DS 15 **no** cita")
    for s in _nch():
        code = s["id"].removeprefix("nch").replace("-", "/")
        part = cited_part if s["cited_by_ds15"] else not_cited_part
        assert re.search(rf"^\| {re.escape(code)} \|", part, re.M), code


def test_references_carry_copyright_notice():
    for md in REFS.glob("*.md"):
        if "nch" in md.stem.lower():
            assert "no contiene texto de normas NCh" in md.read_text(encoding="utf-8"), md.name


def _manifest_ids():
    src = yaml.safe_load((ROOT / "sources" / "manifest.yaml").read_text(encoding="utf-8"))["sources"]
    return {s["id"] for s in src}


def test_references_declare_verification_date():
    for md in REFS.glob("*.md"):
        assert re.search(r"Verificado:\s*\*{0,2}\d{4}-\d{2}-\d{2}", md.read_text(encoding="utf-8")), md.name


def test_cited_source_ids_exist_in_manifest():
    """Toda ID de fuente citada entre backticks (p.ej. `ds15-2024`) debe existir en el manifiesto."""
    ids = _manifest_ids()
    shaped = re.compile(r"`((?:ds|res|dex|oguc|ley|loscat|mrt|ditec|minvu|manual|pda|ppa|ppda|fsev|vit|umbral|nch)[a-z0-9]*-[a-z0-9-]+)`")
    for md in REFS.glob("*.md"):
        for ref in shaped.findall(md.read_text(encoding="utf-8")):
            if ref.endswith(".md"):
                continue
            assert ref in ids, f"{md.name}: `{ref}` no está en el manifiesto"


def test_v11_recepcion_cita_4110_y_5_2_6():
    text = (REFS / "roles-firmas-expediente.md").read_text(encoding="utf-8")
    recepcion = text.split("**Recepción definitiva", 1)[1]
    assert "4.1.10 num. 1.C/2.C (DS 15), presentado según 5.2.6 N° 7" in " ".join(recepcion.split())


def test_recorrido_e_informe_cita_mrt_v1_04_y_su_estructura():
    text = (REFS / "recorrido-e-informe.md").read_text(encoding="utf-8")
    assert "`mrt-v1-04`" in text and "`mrt-v1-03`" not in text
    for tabla in ("Tabla 50", "Tabla 51", "Tabla 52"):
        assert tabla in text, tabla
    for seccion in ("## 1.", "## 2.", "## 3.", "## 4."):
        assert seccion in text, seccion
    estructura = text.split("## 3.", 1)[1].split("## 4.", 1)[0]
    orden = ["Portada", "Descripción del proyecto", "Metodología", "A. Transmitancia", "A.5", "por cada unidad habitacional",
             "B. Condensación", "C. Infiltraciones", "D. Ventilación"]
    pos = [estructura.index(t) for t in orden]
    assert pos == sorted(pos)
    assert "My Drive" not in text and "/mnt/g" not in text


def test_manifiesto_mrt_y_planilla_verified_con_copia_privada():
    src = {s["id"]: s for s in yaml.safe_load((ROOT / "sources" / "manifest.yaml").read_text(encoding="utf-8"))["sources"]}
    for i in ("mrt-v1-04", "minvu-analisis-higrotermico-2026-07-13"):
        s = src[i]
        assert s["status"] == "verified" and s["license"] == "minvu-pub", i
        assert s["local"].startswith("sources/private/") and len(s["sha256"]) == 64, i
        assert s.get("verified"), i
    assert src["minvu-analisis-higrotermico-2026-07-13"]["local"].endswith(".xlsm")
    assert "Tabla 52" in src["mrt-v1-04"]["notes_verify"]
    raw = (ROOT / "sources" / "manifest.yaml").read_text(encoding="utf-8")
    assert "My Drive" not in raw and "/mnt/g" not in raw

#!/usr/bin/python3
"""Recalcula copias de la planilla MINVU «Análisis higrotérmico» con LibreOffice (UNO). Herramienta de desarrollo.

Corre con el Python del sistema (/usr/bin/python3, que trae `uno`), nunca con .venv. Lo invoca
scripts/oraculo_higrotermico.py con un plan JSON:
  {"casos": [{"id": ..., "copia": "<.xlsm de trabajo>", "salida": "<resultados/caso.json>",
              "escribir": [[hoja, celda, valor], ...],          # primera pasada
              "copiar": [[hoja_dst, celda_dst, hoja_src, celda_src], ...],   # tras el primer cálculo
              "leer": {"clave": [hoja, celda], ...}}]}
Por caso: abre la copia (macros desactivadas), escribe, calculateAll(), copia valores calculados (p. ej. el nombre
largo de un material de usuario hacia la hoja Configuración), calculateAll() otra vez, lee y guarda el JSON. Nunca abre
la fuente de sources/private/ ni Drive: solo copias en oraculo-higrotermico/trabajo/.
Un solo soffice: si `pgrep -x soffice.bin` encuentra uno, se detiene; el proceso propio se cierra al terminar.

Uso: /usr/bin/python3 scripts/recalcular_lo_higrotermico.py <plan.json>
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import uno  # noqa: E402  (solo en el Python del sistema)
from com.sun.star.beans import PropertyValue  # noqa: E402

PIPE = "rtchile_oraculo_higrotermico"


def _prop(nombre, valor):
    p = PropertyValue()
    p.Name, p.Value = nombre, valor
    return p


def _soffice_corriendo():
    return subprocess.run(["pgrep", "-x", "soffice.bin"], stdout=subprocess.DEVNULL).returncode == 0


def _conectar(perfil):
    proc = subprocess.Popen(["nice", "-n", "10", "soffice", "--headless", "--invisible", "--norestore", "--nologo",
                             "--nodefault", f"-env:UserInstallation={Path(perfil).resolve().as_uri()}",
                             f"--accept=pipe,name={PIPE};urp;StarOffice.ComponentContext"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
    for _ in range(120):
        try:
            ctx = resolver.resolve(f"uno:pipe,name={PIPE};urp;StarOffice.ComponentContext")
            return proc, ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
        except Exception:  # noqa: BLE001 - soffice todavía arrancando
            time.sleep(0.5)
    proc.terminate()
    raise SystemExit("no se pudo conectar con soffice")


def _celda(doc, hoja, celda):
    return doc.Sheets.getByName(hoja).getCellRangeByName(celda)


def _escribir(c, valor):
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        c.setValue(float(valor))
    elif valor is None:
        c.setString("")
    else:
        c.setString(str(valor))


def _leer(c):
    if c.getError():
        return {"error": c.getError(), "texto": c.getString()}
    tipo = c.getType().value  # EMPTY, VALUE, TEXT, FORMULA
    if tipo == "TEXT" or (tipo == "FORMULA" and c.FormulaResultType2 == 2):  # FormulaResult.STRING
        return c.getString()
    if tipo == "EMPTY":
        return None
    return c.getValue()


def main(plan_path):
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    if _soffice_corriendo():
        raise SystemExit("ya hay un soffice.bin corriendo: un proceso pesado a la vez (cierre el otro y reintente)")
    perfil = Path(plan["casos"][0]["copia"]).parent / "lo-perfil"
    proc, desktop = _conectar(perfil)
    try:
        for caso in plan["casos"]:
            url = Path(caso["copia"]).resolve().as_uri()
            doc = desktop.loadComponentFromURL(url, "_blank", 0, (_prop("Hidden", True), _prop("MacroExecutionMode", 0)))
            try:
                for hoja, celda, valor in caso.get("escribir", []):
                    _escribir(_celda(doc, hoja, celda), valor)
                doc.calculateAll()
                for hd, cd, hs, cs in caso.get("copiar", []):
                    _escribir(_celda(doc, hd, cd), _leer(_celda(doc, hs, cs)))
                doc.calculateAll()
                out = {k: _leer(_celda(doc, h, c)) for k, (h, c) in caso["leer"].items()}
            finally:
                doc.close(True)
            Path(caso["salida"]).parent.mkdir(parents=True, exist_ok=True)
            Path(caso["salida"]).write_text(json.dumps({"id": caso["id"], "valores": out}, ensure_ascii=False, indent=1),
                                            encoding="utf-8")
            print(f"recalculado: {caso['id']}")
    finally:
        try:
            desktop.terminate()
        except Exception:  # noqa: BLE001 - la conexión se cierra al terminar soffice
            pass
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=30)
    if _soffice_corriendo():
        print("aviso: quedó un soffice.bin corriendo", file=sys.stderr)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    os.environ.setdefault("SAL_USE_VCLPLUGIN", "svp")
    main(sys.argv[1])

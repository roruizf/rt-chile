"""Esquemas SVG para el informe: sección de capas de un complejo y diagrama de Glaser (presiones de vapor).

SVG determinista (coordenadas con 2 decimales, sin fechas ni ids aleatorios, sin <script> ni enlaces externos, texto
escapado). El interior queda a la izquierda y el exterior a la derecha, en los dos esquemas.

Uso:
  python esquemas.py entrada.json > esquema.svg
  {"tipo": "seccion", "elemento": {...como u_check...}, "titulo": "Muro"}
  {"tipo": "glaser", "elemento": {...con mu o sd_m...}, "comuna": "Dalcahue" | "clima": {...}, "seccion": "A"}
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

AQUI = Path(__file__).resolve().parent
ANCHO, ALTO = 640.0, 360.0
MIN_PX = 6.0  # ancho visible para capas de espesor 0 o dadas por R (cámaras)


def _condensacion():
    spec = importlib.util.spec_from_file_location("_rt_esq_condensacion", AQUI / "condensacion.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _f(x: float) -> str:
    return f"{x:.2f}"


def _t(s) -> str:
    return escape(str(s), {'"': "&quot;"})


def _num(x: float, dec: int = 3) -> str:
    s = f"{x:.{dec}f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def _abrir(alto: float, titulo: str) -> list[str]:
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{_f(ANCHO)}" height="{_f(alto)}" '
           f'viewBox="0.00 0.00 {_f(ANCHO)} {_f(alto)}" font-family="sans-serif" font-size="11">',
           f'<rect x="0.00" y="0.00" width="{_f(ANCHO)}" height="{_f(alto)}" fill="#ffffff"/>']
    if titulo:
        out.append(f'<text x="{_f(ANCHO / 2)}" y="18.00" text-anchor="middle" font-size="13">{_t(titulo)}</text>')
    return out


def seccion_svg(elemento: dict, titulo: str = "") -> str:
    """Un <rect> por capa, de interior (izquierda) a exterior, con ancho proporcional al espesor."""
    secciones = elemento["secciones"]
    fila_h, margen_x, top = 110.0, 70.0, 40.0
    alto = top + fila_h * len(secciones) + 30.0
    out = _abrir(alto, titulo or str(elemento.get("elemento", "")))
    colores = ["#d9d2c3", "#f2e394", "#c7dde9", "#e3c1b4", "#cfe3c3", "#e6d0e8", "#f0d9a8"]
    util = ANCHO - 2 * margen_x
    for k, s in enumerate(secciones):
        capas = s["capas"]
        y0 = top + k * fila_h
        espesores = [float(c.get("e_m", 0) or 0) for c in capas]
        finas = sum(1 for e, c in zip(espesores, capas) if e <= 0 or "R" in c)
        total = sum(e for e, c in zip(espesores, capas) if e > 0 and "R" not in c)
        disponible = util - MIN_PX * finas
        x = margen_x
        if len(secciones) > 1:
            out.append(f'<text x="{_f(margen_x)}" y="{_f(y0 - 4)}">{_t("Sección " + chr(65 + k))} '
                       f'(fracción {_t(_num(float(s.get("fraccion", 1))))})</text>')
        out.append(f'<text x="{_f(margen_x - 8)}" y="{_f(y0 + 40)}" text-anchor="end">Rsi</text>')
        for i, (c, e) in enumerate(zip(capas, espesores)):
            ancho = MIN_PX if (e <= 0 or "R" in c or total <= 0) else disponible * e / total
            out.append(f'<rect x="{_f(x)}" y="{_f(y0)}" width="{_f(ancho)}" height="70.00" '
                       f'fill="{colores[i % len(colores)]}" stroke="#333333" stroke-width="1.00"/>')
            rotulo = [str(c.get("nombre", f"capa {i + 1}"))]
            rotulo.append(f"{_num(e * 1000, 1)} mm" if e > 0 else ("R " + _num(float(c["R"])) if "R" in c else "0 mm"))
            if "lambda" in c:
                rotulo.append(f"λ {_num(float(c['lambda']), 4)}")
            cx = x + ancho / 2
            for j, linea in enumerate(rotulo):
                out.append(f'<text x="{_f(cx)}" y="{_f(y0 + 84 + 11 * j)}" text-anchor="middle" font-size="9">'
                           f'{_t(linea)}</text>')
            x += ancho
        out.append(f'<text x="{_f(x + 8)}" y="{_f(y0 + 40)}">Rse</text>')
    out.append(f'<text x="{_f(margen_x)}" y="{_f(alto - 8)}" font-size="9">interior</text>')
    out.append(f'<text x="{_f(ANCHO - margen_x)}" y="{_f(alto - 8)}" text-anchor="end" font-size="9">exterior</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def glaser_svg(resultado: dict, seccion: str = "A") -> str:
    """Presión de saturación y de vapor por interfaz (interior a la izquierda), con marcas donde pv >= psat."""
    sec = (resultado.get("secciones") or {}).get(seccion)
    titulo = f"Glaser {resultado.get('elemento', '')}, sección {seccion}"
    out = _abrir(ALTO, titulo)
    inter = (sec or {}).get("intersticial")
    if not sec or not inter or inter.get("exceptuado") or not inter.get("interfaces"):
        motivo = ("exceptuado (Res. Ex. 1802 num. 1.3)" if inter and inter.get("exceptuado")
                  else "falta dato" if sec else "sección sin cálculo")
        out.append(f'<text x="{_f(ANCHO / 2)}" y="{_f(ALTO / 2)}" text-anchor="middle">'
                   f'{_t("sin cálculo intersticial: " + motivo)}</text>')
        out.append("</svg>")
        return "\n".join(out) + "\n"
    # puntos de interior a exterior: superficie interior (última interfaz) ... superficie exterior
    pts = list(reversed(inter["interfaces"]))
    clima = resultado["clima"]
    rsi, rse = _condensacion()._rs(resultado["elemento"])
    te, ti = clima["t_ext_c"], resultado["interior"]["t_c"]
    theta_se = te + rse * (ti - te) / sec["Rt"]
    psat_se = _condensacion().psat(theta_se)
    serie = [(p["psat"], p["pv"], p["condensa"], p["capa"]) for p in pts] + [(psat_se, clima["pv_ext"], False, "exterior")]
    x0, x1, y0, y1 = 70.0, ANCHO - 30.0, 40.0, ALTO - 50.0
    pmax = max(max(a, b) for a, b, _, _ in serie) * 1.05
    paso = (x1 - x0) / (len(serie) - 1)
    xs = [x0 + paso * i for i in range(len(serie))]

    def y(p: float) -> float:
        return y1 - (y1 - y0) * p / pmax

    out.append(f'<line x1="{_f(x0)}" y1="{_f(y1)}" x2="{_f(x1)}" y2="{_f(y1)}" stroke="#333333" stroke-width="1.00"/>')
    out.append(f'<line x1="{_f(x0)}" y1="{_f(y0)}" x2="{_f(x0)}" y2="{_f(y1)}" stroke="#333333" stroke-width="1.00"/>')
    out.append(f'<text x="{_f(x0 - 6)}" y="{_f(y0)}" text-anchor="end" font-size="9">{_t(_num(pmax, 0))} Pa</text>')
    out.append(f'<text x="{_f(x0 - 6)}" y="{_f(y1)}" text-anchor="end" font-size="9">0</text>')
    for xi in xs:
        out.append(f'<line x1="{_f(xi)}" y1="{_f(y0)}" x2="{_f(xi)}" y2="{_f(y1)}" stroke="#cccccc" stroke-width="0.50"/>')
    psat_pts = " ".join(f"{_f(xi)},{_f(y(a))}" for xi, (a, _, _, _) in zip(xs, serie))
    pv_pts = " ".join(f"{_f(xi)},{_f(y(b))}" for xi, (_, b, _, _) in zip(xs, serie))
    out.append(f'<polyline class="psat" points="{psat_pts}" fill="none" stroke="#c0392b" stroke-width="2.00"/>')
    out.append(f'<polyline class="pv" points="{pv_pts}" fill="none" stroke="#2471a3" stroke-width="2.00"/>')
    for xi, (a, b, cond, _) in zip(xs, serie):
        if cond:
            out.append(f'<circle class="riesgo" cx="{_f(xi)}" cy="{_f(y(b))}" r="5.00" fill="none" stroke="#c0392b" '
                       f'stroke-width="2.00"/>')
    out.append(f'<text x="{_f(x1)}" y="{_f(y0 - 6)}" text-anchor="end" font-size="10" fill="#c0392b">psat</text>')
    out.append(f'<text x="{_f(x1)}" y="{_f(y0 + 8)}" text-anchor="end" font-size="10" fill="#2471a3">pv</text>')
    out.append(f'<text x="{_f(x0)}" y="{_f(ALTO - 30)}" font-size="9">interior</text>')
    out.append(f'<text x="{_f(x1)}" y="{_f(ALTO - 30)}" text-anchor="end" font-size="9">exterior</text>')
    riesgo = "con riesgo de condensación intersticial" if inter.get("riesgo") else "sin riesgo de condensación intersticial"
    out.append(f'<text x="{_f(ANCHO / 2)}" y="{_f(ALTO - 10)}" text-anchor="middle" font-size="10">{_t(riesgo)}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    e = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if e.get("tipo") == "seccion":
        sys.stdout.write(seccion_svg(e["elemento"], e.get("titulo", "")))
    elif e.get("tipo") == "glaser":
        r = _condensacion().calcular(e["elemento"], e.get("comuna"), e.get("zona"), e.get("clima"),
                                     e.get("uso", "residencial"), bool(e.get("moho")))
        sys.stdout.write(glaser_svg(r, e.get("seccion", "A")))
    else:
        raise SystemExit('tipo debe ser "seccion" o "glaser"')

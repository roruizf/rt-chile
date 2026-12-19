"""Transmitancia U de un complejo multicapa y comparación con la exigencia del Art. 4.1.10 (DS 15/2024).

Método propio (no reproduce la NCh 853): resistencias en serie con las resistencias superficiales del Anexo 2 de la
Res. Ex. 1802 y, para capas heterogéneas, promedio de los límites superior e inferior con control del error relativo
≤ 20 % (Res. Ex. 1802, num. 3). Las conductividades λ las entrega el usuario (ficha técnica o ensayo) o se toman de
la Tabla G.1 de la NCh 853 con "material"; las cámaras de aire, de la Tabla 8 o el Anexo D (ver abajo). Herramienta
de apoyo, no reemplaza la Memoria de Cálculo.

Uso:
  python u_check.py complejo.json
  python u_check.py --sobrecimiento sobrecimiento.json   # A.6: ver sobrecimiento()
  {"elemento": "muro" | "techumbre" | "piso_ventilado" | "puerta", "zona": "F", "uso": "residencial" | "educacion" | "salud" | "hotel",
   "secciones": [                                  # una sección = solución homogénea; varias = heterogénea
      {"fraccion": 0.85, "capas": [{"nombre": "yeso", "e_m": 0.015, "lambda": 0.26},
                                   {"nombre": "lana", "e_m": 0.08, "lambda": 0.04},
                                   {"nombre": "cámara", "R": 0.17}]},
      {"fraccion": 0.15, "capas": [...misma cantidad de capas, en el mismo orden...]}]}
Una capa con "e_m": 0 vale R = 0 (no exige λ); sirve para alinear secciones. Con "zona" y una capa marcada
"aislante": true se agrega la vía R100 (Tabla 2 o 11): R100 del aislante = suma de R de las capas aislantes × 100.

Condiciones de la NCh 853:2021 (fuente `nch853`, leída el 2026-12-18) que el cálculo aplica:
- 5.7.2.1: el método simplificado no vale si el límite superior supera 1,5 veces el inferior (equivale al error de
  20 % de la Res. Ex. 1802) ni si un **metal puentea una capa aislante** (p. ej. perfiles de acero galvanizado entre la
  lana). Marque esas capas con "metal": true (también se detecta λ >= 10 W/mK, criterio propio); el resultado queda
  "calculo_valido": false y hay que acreditar por el método detallado, ensayo, LOSCAT o R100.
- 5.7.2.1 y Anexo F.3: las fijaciones metálicas que atraviesan el aislante exigen una corrección que este cálculo no
  hace: declare "fijaciones_metalicas": true y se avisa.
- 5.9.2 (Tabla 8, `data/nch853_2021_resistencias.csv`): una capa {"camara_aire": true, "e_m": 0.025} sin "R" toma
  la resistencia de cámara no ventilada entre superficies de alta emisividad, interpolada según el espesor y el
  sentido del flujo (muro y puerta: horizontal; techumbre: ascendente; piso ventilado: descendente; o "flujo").
  Con una cara de baja emisividad (foil) declare "R" (Anexo D de la norma).
- 5.9.3: con "aberturas_camara_mm2" (por metro de largo en cámaras verticales, por m² en horizontales) y las capas
  exteriores marcadas "exterior_ventilado": hasta 500 la cámara es no ventilada, desde 1 500 muy ventilada, y entre
  ambos el Rt se interpola entre los dos cálculos.
- 5.10.2 (Tabla 9): techumbre con cielo aislante plano y cubierta inclinada sobre entretecho ventilado naturalmente:
  "entretecho_ventilado": "tejas_sin_fieltro" | "lamina_o_tejas_con_fieltro" | "lamina_con_baja_emisividad" |
  "placas_y_fieltro". Las capas son las del cielo; el entretecho y la cubierta se suman como una capa homogénea y se
  mantiene la Rse.
- 5.10.3: elemento hacia un espacio no calefaccionado (garaje, bodega, despensa):
  "espacio_no_calefaccionado": {"area_interior_m2": Ai, "volumen_m3": V, "renovaciones": n (3 por defecto),
                                "elementos_exteriores": [{"area_m2": A, "U": U (2 por defecto)}, ...]}
  suma Ru = Ai / (Σ A·U + 0,33·n·V) como capa homogénea; Ai es el área de todos los elementos entre el interior y
  ese espacio, y los elementos exteriores excluyen el subsuelo. Criterio propio: se mantiene la Rse (como en la
  Tabla 9, que la excluye de Ru).
- Anexo G (Tabla G.1, `data/nch853_2021_conductividades.csv`): una capa {"material": "Yeso-cartón", "densidad": 650,
  "e_m": 0.015} sin "lambda" toma la λ de la tabla. Con varias densidades hay que dar "densidad"; si cae entre dos
  filas se toma la λ mayor (criterio propio, del lado seguro). Una λ dada como rango usa el valor alto.
- Anexo D: cámara con "emisividades": [e1, e2] (por ejemplo, una cara de foil) y opcional "delta_t" (K): R = 1/(ha+hr)
  con ha de las Tablas D.1/D.2 y hr de la emitancia entre ambas caras; el coeficiente de radiación del cuerpo negro
  se calcula como 4·σ·T³ a 10 °C (física; reproduce la Tabla 8 con emisividad 0,9).
- Anexo F (Uc = U + ΔU), sobre la sección de mayor fracción y las capas "aislante": "huecos_nivel": 0 | 1 | 2 (F.2),
  "fijaciones_metalicas": {"lambda", "area_mm2", "por_m2", "d1_m", "d0_m"} (F.3; true solo avisa) y
  "techo_invertido": {"p_mm_dia", "fx"} (F.4, XPS sobre la membrana; sin p se usa 3 mm/día del Anexo B). "cumple"
  usa Uc.
- Anexo D.4: cámara pequeña o dividida con "ancho_m" menor que 10 veces su espesor.
- Anexo E: "espesor_variable": {"lambda": λ de la capa variable, "partes": [{"forma": "rectangular" |
  "triangular_max_vertice" | "triangular_min_vertice" | "triangular_distintos", "area_m2", "d2_m", "d1_m",
  "pendiente_pct"}]}; las secciones describen la parte constante (sin la capa variable). Pendientes de hasta 5 %.
- 5.9.4: un revestimiento exterior sobre cámara muy ventilada no se cuenta. Marque esas capas (las más exteriores, al
  final de la lista) con "exterior_ventilado": true: se descartan y la resistencia superficial exterior pasa a ser la
  del aire en reposo (igual a Rsi).
"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
LAMBDA_METAL = 10.0  # W/mK: sobre este valor una capa se trata como metal (criterio propio; acero ~50, aluminio ~160+)
ELEMENTO_RS = {"techumbre": "techo", "muro": "muro", "piso_ventilado": "piso_ventilado", "puerta": "muro"}
COLUMNA = {"puerta": "puerta_opaca"}  # columna de las Tablas 1 y 10
AVISO_PUERTA_RS = ("Puerta: el Anexo 2 de la Res. Ex. 1802 no trae fila de puertas; se usan Rsi/Rse de muro "
                   "(flujo horizontal) como criterio declarado.")
AVISO_PUERTA_VIAS = ("Puertas opacas: se acreditan por ensayo (NCh 3076/1-2), Memoria de Cálculo (NCh 3137/1-2) o "
                     "solución del LOSCAT; no tienen vía R100 en la Tabla 2, pero el LOSCAT admite puertas con aislante "
                     "con R100 >= 70 (`loscat-e14`; ver loscat.md y exigencias-A-envolvente.md).")


def _rs() -> dict[str, tuple[float, float]]:
    with (DATA / "res1802_anexo2_rs.csv").open(encoding="utf-8") as f:
        return {r["elemento"]: (float(r["rsi_m2k_w"]), float(r["rse_m2k_w"])) for r in csv.DictReader(f)}


def exigencia(elemento: str, zona: str, uso: str) -> float | None:
    """U máx. según Tabla 1 (residencial y hotel) o Tabla 10 (educación y salud)."""
    tabla = "ds15_t10_u_rt_edu_salud.csv" if uso in ("educacion", "salud") else "ds15_t01_u_rt_residencial.csv"
    with (DATA / tabla).open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["zona"] == zona:
                v = r[f"{COLUMNA.get(elemento, elemento)}_u"]
                return float(v) if v else None
    raise ValueError(f"zona inválida: {zona}")


def exigencia_r100(elemento: str, zona: str, uso: str) -> tuple[float | None, str]:
    """R100 mínimo según Tabla 2 (residencial y hotel) o Tabla 11 (educación y salud). Puertas: sin vía R100."""
    edu = uso in ("educacion", "salud")
    fuente = "DS 15 Tabla 11" if edu else "DS 15 Tabla 2"
    if elemento not in ("techumbre", "muro", "piso_ventilado"):
        return None, fuente
    tabla = "ds15_t11_r100_edu_salud.csv" if edu else "ds15_t02_r100_residencial.csv"
    with (DATA / tabla).open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["zona"] == zona:
                v = r[f"{elemento}_r100"]
                return (float(v) if v else None), fuente
    raise ValueError(f"zona inválida: {zona}")


CSV_853 = "nch853_2021_resistencias.csv"
FLUJO = {"muro": "horizontal", "puerta": "horizontal", "techumbre": "ascendente", "piso_ventilado": "descendente"}


def _tabla_853() -> list:
    with (DATA / CSV_853).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def r_camara(espesor_mm: float, flujo: str) -> float:
    """R de una cámara de aire no ventilada de alta emisividad (NCh 853:2021 Tabla 8, interpolación lineal)."""
    pts = sorted((float(r["espesor_mm"]), float(r["r_m2k_w"])) for r in _tabla_853()
                 if r["tabla"] == "camara_no_ventilada" and r["flujo"] == flujo)
    if not pts:
        raise ValueError("flujo de cámara: ascendente, horizontal o descendente")
    if espesor_mm < 0 or espesor_mm > pts[-1][0]:
        raise ValueError("espesor de cámara fuera de la Tabla 8 de la NCh 853 (0 a {} mm): declare R".format(pts[-1][0]))
    for (e0, r0), (e1, r1) in zip(pts, pts[1:]):
        if e0 <= espesor_mm <= e1:
            return r0 + (r1 - r0) * (espesor_mm - e0) / (e1 - e0)
    return pts[-1][1]


CSV_853_LAMBDA = "nch853_2021_conductividades.csv"
CSV_853_ANEXOS = "nch853_2021_anexos.csv"
SIGMA = 5.67e-8  # W/(m²K⁴), constante de Stefan-Boltzmann


def _anexos() -> dict:
    with (DATA / CSV_853_ANEXOS).open(encoding="utf-8") as f:
        return {r["parametro"]: float(r["valor"]) for r in csv.DictReader(f)}


def _norm(t: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", str(t).lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return " ".join(t.replace("-", " ").replace(",", " ").split())


def _rango(x: str) -> tuple:
    a, _, b = x.partition("-")
    return float(a), float(b or a)


def lambda_material(nombre: str, densidad=None) -> tuple:
    """(λ, cita) de la Tabla G.1 de la NCh 853:2021 por nombre de material y densidad aparente (kg/m³)."""
    with (DATA / CSV_853_LAMBDA).open(encoding="utf-8") as f:
        filas = [r for r in csv.DictReader(f) if _norm(r["material"]) == _norm(nombre)]
    if not filas:
        with (DATA / CSV_853_LAMBDA).open(encoding="utf-8") as f:
            nombres = sorted({r["material"] for r in csv.DictReader(f)})
        cerca = [n for n in nombres if any(w in _norm(n) for w in _norm(nombre).split() if len(w) > 3)]
        raise ValueError("material sin λ en la Tabla G.1 de la NCh 853: {}. Parecidos: {}".format(
            nombre, ", ".join(cerca[:8]) or "ninguno; declare lambda"))
    cita = "NCh 853:2021 Anexo G Tabla G.1"
    lam = lambda r: _rango(r["lambda_w_mk"])[1]  # rango: valor alto, del lado seguro
    if len(filas) == 1 and densidad is None:
        return lam(filas[0]), cita
    if densidad is None:
        raise ValueError("{}: la Tabla G.1 trae varias densidades ({}); declare densidad".format(
            nombre, ", ".join(r["densidad_kg_m3"] for r in filas)))
    d = float(densidad)
    con_d = [r for r in filas if r["densidad_kg_m3"]]
    for r in con_d:
        a, b = _rango(r["densidad_kg_m3"])
        if a - 1e-9 <= d <= b + 1e-9:
            return lam(r), cita
    pts = sorted(con_d, key=lambda r: _rango(r["densidad_kg_m3"])[0])
    for r0, r1 in zip(pts, pts[1:]):
        if _rango(r0["densidad_kg_m3"])[1] < d < _rango(r1["densidad_kg_m3"])[0]:
            return max(lam(r0), lam(r1)), cita + " (entre dos densidades: λ mayor)"
    raise ValueError("{}: densidad {} fuera de la Tabla G.1 ({})".format(
        nombre, densidad, ", ".join(r["densidad_kg_m3"] for r in con_d)))


def r_camara_anexo_d(espesor_m: float, flujo: str, e1: float, e2: float, delta_t=None, t_media_c: float = None,
                     ancho_m=None) -> float:
    """R de una cámara no ventilada por el Anexo D de la NCh 853:2021 (D.2; D.4 si el ancho es menor que 10 veces d)."""
    k = _anexos()
    d = float(espesor_m)
    if d <= 0:
        raise ValueError("espesor de cámara > 0")
    dt = None if delta_t is None else float(delta_t)
    if dt is None or dt <= k["dt_limite"]:
        ha = {"horizontal": k["ha_dt_bajo_horizontal"], "ascendente": k["ha_dt_bajo_ascendente"],
              "descendente": k["ha_dt_bajo_descendente_coef"] * d ** k["ha_descendente_exp_d"]}[flujo]
    else:
        ha = {"horizontal": k["ha_dt_alto_horizontal_coef"] * dt ** k["ha_dt_alto_exp_dt"],
              "ascendente": k["ha_dt_alto_ascendente_coef"] * dt ** k["ha_dt_alto_exp_dt"],
              "descendente": k["ha_dt_alto_descendente_coef"] * dt ** k["ha_dt_alto_descendente_exp_dt"]
              * d ** k["ha_descendente_exp_d"]}[flujo]
    ha = max(ha, k["ha_conduccion_coef"] / d)
    tm = k["tabla8_temperatura_c"] if t_media_c is None else float(t_media_c)
    hr0 = 4 * SIGMA * (273.15 + tm) ** 3
    if ancho_m is not None and float(ancho_m) < k["camara_pequena_relacion_ancho"] * d:
        q = d / float(ancho_m)  # D.4: cámara pequeña o dividida
        return 1 / (ha + hr0 / (1 / float(e1) + 1 / float(e2) - 2 + 2 / (1 + (1 + q * q) ** 0.5 - q)))
    e = 1 / (1 / float(e1) + 1 / float(e2) - 1)
    return 1 / (ha + e * hr0)


def resolver_capas(secs: list, elemento: str) -> list:
    """Secciones con la λ de las capas "material" (Tabla G.1) y la R de las capas "camara_aire" (Tabla 8 o Anexo D)."""
    out = []
    for s in secs:
        capas = []
        for c in s["capas"]:
            if c.get("material") and "lambda" not in c and "R" not in c and not c.get("camara_aire"):
                lam, cita = lambda_material(c["material"], c.get("densidad"))
                c = dict(c, **{"lambda": lam, "fuente_lambda": cita})
            if c.get("camara_aire") and "R" not in c:
                flujo = c.get("flujo") or FLUJO.get(elemento, "horizontal")
                if c.get("emisividades") or c.get("ancho_m") is not None:
                    e1, e2 = c.get("emisividades") or (0.9, 0.9)
                    c = dict(c, R=round(r_camara_anexo_d(float(c["e_m"]), flujo, e1, e2, c.get("delta_t"),
                                                         ancho_m=c.get("ancho_m")), 4),
                             fuente_R="NCh 853:2021 Anexo D ({}, emisividades {} y {})".format(flujo, e1, e2))
                elif c.get("baja_emisividad"):
                    raise ValueError("cámara con superficie de baja emisividad: declare \"emisividades\": [e1, e2] "
                                     "(NCh 853:2021 Anexo D) o su R")
                else:
                    c = dict(c, R=round(r_camara(float(c["e_m"]) * 1000, flujo), 4),
                             fuente_R="NCh 853:2021 Tabla 8 ({})".format(flujo))
            capas.append(c)
        out.append(dict(s, capas=capas))
    return out


resolver_camaras = resolver_capas  # nombre anterior

FORMAS_E = ("rectangular", "triangular_max_vertice", "triangular_min_vertice", "triangular_distintos")


def u_espesor_variable_parte(forma: str, r0: float, r2: float, r1=None) -> float:
    """U de una parte con capa de espesor variable (NCh 853:2021 E.2.1–E.2.4; verificado por integración numérica)."""
    from math import log
    if r2 <= 0:
        return 1 / r0
    if forma == "rectangular":
        return log(1 + r2 / r0) / r2
    if forma == "triangular_max_vertice":
        return 2 / r2 * ((1 + r0 / r2) * log(1 + r2 / r0) - 1)
    if forma == "triangular_min_vertice":
        return 2 / r2 * (1 - r0 / r2 * log(1 + r2 / r0))
    if forma == "triangular_distintos":
        if r1 is None or not 0 < r1 < r2:
            raise ValueError("triangular_distintos: 0 < d1 < d2")
        num = r0 * r1 * log(1 + r2 / r0) - r0 * r2 * log(1 + r1 / r0) + r1 * r2 * log((r0 + r2) / (r0 + r1))
        return 2 * num / (r1 * r2 * (r2 - r1))
    raise ValueError("forma: " + ", ".join(FORMAS_E))


def u_espesor_variable(ev: dict, r0: float) -> tuple:
    """(U global, detalle, avisos) del Anexo E: U = Σ Ui·Ai / Σ Ai."""
    lam = float(ev["lambda"])
    partes = ev.get("partes") or []
    if not partes:
        raise ValueError("espesor_variable.partes vacío")
    pmax = _anexos()["espesor_variable_pendiente_max"]
    det, avisos, num, den = [], [], 0.0, 0.0
    for x in partes:
        a = float(x["area_m2"])
        r2 = float(x["d2_m"]) / lam
        r1 = float(x["d1_m"]) / lam if x.get("d1_m") is not None else None
        ui = u_espesor_variable_parte(x["forma"], r0, r2, r1)
        det.append({"forma": x["forma"], "area_m2": a, "U": round(ui, 4)})
        num, den = num + ui * a, den + a
        if x.get("pendiente_pct") is not None and float(x["pendiente_pct"]) > pmax:
            avisos.append("Pendiente {} % > {:g} %: las fórmulas del Anexo E no valen; usar métodos numéricos "
                          "(NCh 853:2021 E.2).".format(x["pendiente_pct"], pmax))
    return num / den, det, avisos


def _correcciones_f(p: dict, secs: list, rsi: float, rse: float, elemento: str) -> tuple:
    """ΔU del Anexo F (huecos, fijaciones, techo invertido) y sus avisos."""
    pedidas = [k for k in ("huecos_nivel", "techo_invertido") if p.get(k) is not None]
    fij = p.get("fijaciones_metalicas")
    if isinstance(fij, dict):
        pedidas.append("fijaciones_metalicas")
    if not pedidas:
        return None, []
    k = _anexos()
    s = max(secs, key=lambda x: float(x["fraccion"]))
    r1 = sum(r_capa(c) for c in s["capas"] if c.get("aislante"))
    if r1 <= 0:
        raise ValueError("las correcciones del Anexo F necesitan las capas aislantes marcadas \"aislante\": true")
    rtot = rsi + rse + sum(r_capa(c) for c in s["capas"])
    f2 = (r1 / rtot) ** 2
    det, avisos = {}, []
    if p.get("huecos_nivel") is not None:
        nivel = int(p["huecos_nivel"])
        if nivel not in (0, 1, 2):
            raise ValueError("huecos_nivel: 0, 1 o 2 (NCh 853:2021 Tabla F.1)")
        det["huecos"] = k["huecos_nivel_{}".format(nivel)] * f2
    if isinstance(fij, dict):
        lam_f = float(fij["lambda"])
        if fij.get("chapas_ambos_extremos"):
            avisos.append("Fijación con ambos extremos en contacto con chapas metálicas: F.3.2 no aplica (ISO 10211).")
        elif lam_f < k["fijacion_lambda_min"]:
            det["fijaciones"] = 0.0
        else:
            d1 = float(fij["d1_m"])
            d0 = float(fij.get("d0_m", d1))
            alfa = k["fijacion_alfa"] * (min(d1, d0) / d0)
            r1f = r1 * min(d1, d0) / d0 if d1 < d0 else r1
            det["fijaciones"] = (alfa * lam_f * float(fij["area_mm2"]) * 1e-6 * float(fij["por_m2"]) / d1
                                 * (r1f / rtot) ** 2)
    if p.get("techo_invertido") is not None:
        if elemento != "techumbre":
            raise ValueError("techo_invertido solo aplica a techumbre")
        ti = p["techo_invertido"]
        if ti.get("p_mm_dia") is None:
            avisos.append("Techo invertido sin lluvia declarada: se usa {:g} mm/día (NCh 853:2021 Anexo B, Tabla B.7, "
                          "opción informativa por defecto).".format(k["precipitacion_por_defecto"]))
        p_dia = float(ti.get("p_mm_dia", k["precipitacion_por_defecto"]))
        det["techo_invertido"] = p_dia * float(ti.get("fx", k["techo_invertido_fx"])) * f2
        avisos.append("Techo invertido: F.4 vale solo para aislante de poliestireno extruido (XPS) sobre la membrana y "
                      "edificios calefaccionados; p es la lluvia promedio del periodo de calefacción (mm/día).")
    return {k2: round(v, 4) for k2, v in det.items()}, avisos


def _r_espacio_techo(caso: str) -> float:
    for r in _tabla_853():
        if r["tabla"] == "espacio_techo" and r["caso"] == caso:
            return float(r["r_m2k_w"])
    raise ValueError("entretecho_ventilado: tejas_sin_fieltro, lamina_o_tejas_con_fieltro, lamina_con_baja_emisividad "
                     "o placas_y_fieltro (NCh 853:2021 Tabla 9)")


def _valor_853(tabla: str, caso: str) -> float:
    return next(float(r["r_m2k_w"]) for r in _tabla_853() if r["tabla"] == tabla and r["caso"] == caso)


def r_espacio_no_calefaccionado(e: dict) -> float:
    """Ru de un espacio no calefaccionado adyacente (NCh 853:2021 5.10.3, fórmula 12)."""
    ai = float(e["area_interior_m2"])
    v = float(e.get("volumen_m3", 0))
    n = float(e.get("renovaciones", _valor_853("espacio_no_calefaccionado", "renovaciones_por_defecto")))
    u_def = _valor_853("espacio_no_calefaccionado", "u_exterior_por_defecto")
    ext = e.get("elementos_exteriores") or []
    if ai <= 0 or not ext:
        raise ValueError("espacio_no_calefaccionado: area_interior_m2 > 0 y elementos_exteriores con area_m2")
    h = sum(float(x["area_m2"]) * float(x.get("U", u_def)) for x in ext)
    h += _valor_853("espacio_no_calefaccionado", "capacidad_termica_aire") * n * v
    return ai / h


def _limites_ventilacion() -> tuple:
    v = {r["caso"]: float(r["r_m2k_w"]) for r in _tabla_853() if r["tabla"] == "camara_ligeramente_ventilada"}
    return v["limite_inferior"], v["limite_superior"]


def r_capa(c: dict) -> float:
    if "R" in c:
        return float(c["R"])
    e = float(c["e_m"])
    if e < 0:
        raise ValueError(f"e_m debe ser >= 0 en {c}")
    if e == 0:
        return 0.0
    lam = float(c["lambda"])
    if lam <= 0:
        raise ValueError(f"λ debe ser > 0 en {c}")
    return e / lam


def _capa_salida(c: dict) -> dict:
    return {"nombre": c.get("nombre", ""), "e_m": c.get("e_m"), "lambda": c.get("lambda"), "R": round(r_capa(c), 4)}


def _paralelo(fr: list[float], rs: list[float]) -> float:
    """Capa equivalente por conductancia ponderada; una R = 0 en alguna sección da 0 (sin dividir por cero)."""
    if any(r == 0 for r in rs):
        return 0.0
    return 1 / sum(f / r for f, r in zip(fr, rs))


def _es_metal(c: dict) -> bool:
    if c.get("metal"):
        return True
    try:
        return float(c.get("lambda", 0)) >= LAMBDA_METAL
    except (TypeError, ValueError):
        return False


def _es_aislante(c: dict) -> bool:
    return bool(c.get("aislante"))


def _sin_ventilado(secs: list) -> tuple:
    """Descarta las capas exterior_ventilado (las últimas de cada sección; NCh 853:2021 5.9.4)."""
    out, hubo = [], False
    for s in secs:
        capas = list(s["capas"])
        vent = [i for i, c in enumerate(capas) if c.get("exterior_ventilado")]
        if vent:
            if vent != list(range(len(capas) - len(vent), len(capas))):
                raise ValueError("las capas exterior_ventilado deben ser las más exteriores (al final de la lista)")
            capas = capas[:len(capas) - len(vent)]
            hubo = True
        out.append(dict(s, capas=capas))
    return out, hubo


def puenteo_metalico(secs: list) -> list:
    """Capas (índice desde 0, de interior a exterior) donde un metal en una sección reemplaza aislante en otra."""
    n = len(secs[0]["capas"]) if secs else 0
    out = []
    for i in range(n):
        capas = [s["capas"][i] for s in secs]
        if any(_es_metal(c) for c in capas) and any(_es_aislante(c) for c in capas):
            out.append(i)
    return out


def _rt(secs: list, rsi: float, rse: float) -> tuple:
    """(Rt, límite superior, límite inferior) por el método simplificado (capas homogéneas: los tres iguales)."""
    fr = [float(s["fraccion"]) for s in secs]
    if abs(sum(fr) - 1) > 1e-6:
        raise ValueError(f"las fracciones deben sumar 1 (suman {sum(fr)})")
    n = {len(s["capas"]) for s in secs}
    if len(n) != 1:
        raise ValueError("todas las secciones deben tener la misma cantidad de capas, en el mismo orden")
    rt_sec = [rsi + rse + sum(r_capa(c) for c in s["capas"]) for s in secs]
    if len(secs) == 1:
        return rt_sec[0], rt_sec[0], rt_sec[0]
    sup = 1 / sum(f / r for f, r in zip(fr, rt_sec))  # caminos en paralelo
    capas_eq = []
    for i in range(n.pop()):  # capas en serie, cada una con conductancia ponderada
        capas_eq.append(_paralelo(fr, [r_capa(s["capas"][i]) for s in secs]))
    inf = rsi + rse + sum(capas_eq)
    return (sup + inf) / 2, sup, inf


def calcular(p: dict) -> dict:
    elemento = p["elemento"]
    rsi, rse = _rs()[ELEMENTO_RS[elemento]]
    todas = resolver_capas(p["secciones"], elemento)
    secs, ventilado = _sin_ventilado(todas)
    avisos_853 = []
    entretecho = p.get("entretecho_ventilado")
    if entretecho:
        if elemento != "techumbre":
            raise ValueError("entretecho_ventilado solo aplica a techumbre")
        if ventilado:
            raise ValueError("entretecho_ventilado y exterior_ventilado no se combinan: las capas son las del cielo")
        ru = _r_espacio_techo(entretecho)
        secs = [dict(s, capas=s["capas"] + [{"nombre": "entretecho ventilado y cubierta (Tabla 9)", "R": ru}])
                for s in secs]
        avisos_853.append("Entretecho ventilado naturalmente sobre cielo aislante plano: se suma R = {} del espacio y "
                          "la cubierta (NCh 853:2021 5.10.2, Tabla 9) y se mantiene la Rse. Si el entretecho tiene "
                          "ventilación mecánica, rige ISO 13789.".format(ru))
    enc = p.get("espacio_no_calefaccionado")
    if enc:
        if entretecho or ventilado:
            raise ValueError("espacio_no_calefaccionado no se combina con entretecho_ventilado ni exterior_ventilado")
        ru = round(r_espacio_no_calefaccionado(enc), 4)
        secs = [dict(s, capas=s["capas"] + [{"nombre": "espacio no calefaccionado (5.10.3)", "R": ru}]) for s in secs]
        avisos_853.append("Elemento hacia un espacio no calefaccionado: se suma Ru = {} (NCh 853:2021 5.10.3); "
                          "valores por defecto de la norma si faltan U exteriores (2) o renovaciones (3). Criterio "
                          "propio: se mantiene la Rse.".format(ru))
    aberturas = p.get("aberturas_camara_mm2")
    rt_nve = None
    if aberturas is not None:
        if not ventilado:
            raise ValueError("aberturas_camara_mm2 requiere marcar las capas exteriores a la cámara con exterior_ventilado")
        a = float(aberturas)
        lim_inf, lim_sup = _limites_ventilacion()
        if a < lim_sup:
            completas = [dict(s, capas=[dict(c, exterior_ventilado=False) for c in s["capas"]]) for s in todas]
            rt_nve = _rt(completas, rsi, rse)
        if a <= lim_inf:
            secs, ventilado = [dict(s, capas=[dict(c, exterior_ventilado=False) for c in s["capas"]]) for s in todas], False
            avisos_853.append("Cámara con aberturas <= {:g} mm²: no ventilada (NCh 853:2021 5.9.2); se cuentan todas "
                              "las capas.".format(lim_inf))
            rt_nve = None
    if ventilado:
        rse = rsi  # NCh 853:2021 5.9.4: resistencia superficial exterior de aire en reposo
    rt, sup, inf = _rt(secs, rsi, rse)
    if rt_nve is not None:  # 5.9.3: cámara ligeramente ventilada, interpolación entre los dos cálculos
        w_nve, w_ve = (lim_sup - a) / 1000.0, (a - lim_inf) / 1000.0
        rt, sup, inf = (w_nve * rt_nve[k] + w_ve * x for k, x in enumerate((rt, sup, inf)))
        avisos_853.append("Cámara ligeramente ventilada ({:g} mm²): Rt interpolado entre la cámara no ventilada y la "
                          "muy ventilada (NCh 853:2021 5.9.3).".format(a))
    err = 0.0 if len(secs) == 1 else (sup - inf) / (2 * rt)
    u = 1 / rt
    ev = p.get("espesor_variable")
    ev_out = None
    if ev:
        u, det_ev, av_ev = u_espesor_variable(ev, rt)
        ev_out = {"R0": round(rt, 3), "partes": det_ev}
        avisos_853 += ["Capa de espesor variable (NCh 853:2021 Anexo E): las secciones describen la parte constante "
                       "(R0 = {:.3f}, con Rsi y Rse) y U es el promedio por área de las partes.".format(rt)] + av_ev
        rt = 1 / u
    out = {"elemento": elemento, "Rsi": rsi, "Rse": rse, "Rt": round(rt, 3), "U": round(u, 3),
           "limite_superior_Rt": round(sup, 3), "limite_inferior_Rt": round(inf, 3), "error_relativo": round(err, 3),
           "calculo_valido": err <= 0.20 + 1e-9 and not any("Anexo E no valen" in a for a in avisos_853),
           "avisos": avisos_853,
           "capas": [[_capa_salida(c) for c in s["capas"]] for s in secs]}
    if ev_out:
        out["espesor_variable"] = ev_out
    if elemento == "puerta":
        out["avisos"] += [AVISO_PUERTA_RS, AVISO_PUERTA_VIAS]
    camaras = sorted({c["fuente_R"] for s in secs for c in s["capas"] if c.get("fuente_R")})
    if camaras:
        out["avisos"].append("R de cámaras de aire calculada con la " + ", ".join(camaras) + ": vale para cámaras no "
                             "ventiladas entre superficies de alta emisividad (la mayoría de los materiales de obra).")
    if ventilado and rt_nve is None:
        out["exterior_ventilado"] = True
        out["avisos"].append("Revestimiento sobre cámara muy ventilada: no se cuentan esas capas y Rse = Rsi (aire en "
                             "reposo), NCh 853:2021 5.9.4. Si la cámara no es muy ventilada (aberturas < 1 500 mm² por "
                             "metro), no marque exterior_ventilado.")
    metal = puenteo_metalico(secs) if len(secs) > 1 else []
    if metal:
        out["puenteo_metalico_capas"] = [i + 1 for i in metal]
        out["calculo_valido"] = False
        out["avisos"].append("Aislante puenteado por metal (capa {}): el método simplificado de la NCh 853:2021 no es "
                             "aplicable (5.7.2.1). Acreditar con el método detallado (NCh 853 4.3), ensayo (NCh 851), "
                             "solución LOSCAT o R100 del aislante.".format(", ".join(str(i + 1) for i in metal)))
    corr, avisos_f = _correcciones_f(p, secs, rsi, rse, elemento)
    out["avisos"] += avisos_f
    lams = sorted({c["fuente_lambda"] for s in secs for c in s["capas"] if c.get("fuente_lambda")})
    if lams:
        out["avisos"].append("λ tomadas de la " + "; ".join(lams) + ". Si hay ficha técnica o ensayo del producto, "
                             "declare su lambda.")
    if corr is not None:
        du = sum(corr.values())
        u = u + du
        out.update({"correcciones_anexo_F": corr, "delta_U": round(du, 4), "U_corregido": round(u, 3)})
    if p.get("fijaciones_metalicas") is True:
        out["avisos"].append("Fijaciones metálicas que atraviesan el aislante: falta la corrección de la NCh 853:2021 "
                             "Anexo F.3; el U calculado queda por debajo del real.")
    if not out["calculo_valido"] and not metal:
        out["avisos"].append("Error relativo > 20 %: usar el método detallado de la NCh 853 o acreditar por R100 "
                             "(Res. Ex. 1802 num. 3).")
    if "zona" in p:
        uso = p.get("uso", "residencial")
        umax = exigencia(elemento, p["zona"].upper(), uso)
        out.update({"zona": p["zona"].upper(), "uso": uso, "U_max": umax,
                    "fuente_exigencia": "DS 15 Tabla 10" if uso in ("educacion", "salud") else "DS 15 Tabla 1",
                    "cumple": None if umax is None else u <= umax + 1e-9})
        if umax is None:
            out["avisos"].append(f"Zona {out['zona']}: el DS 15 no fija U máximo para {elemento} (sin exigencia).")
        aislantes = [sum(r_capa(c) for c in s["capas"] if c.get("aislante")) for s in secs
                     if any(c.get("aislante") for c in s["capas"])]
        if aislantes:
            r100_min, fuente_r100 = exigencia_r100(elemento, out["zona"], uso)
            r100 = round(min(aislantes) * 100, 1)  # la sección con menos aislante manda (criterio declarado)
            out.update({"R100_exigido": r100_min, "fuente_r100": fuente_r100, "R100_aislante": r100,
                        "cumple_r100": None if r100_min is None else r100 >= r100_min - 1e-9})
        if uso in ("residencial", "hotel"):
            out["avisos"].append("Si la vivienda está en zona PDA, mandan las tablas del plan (pda-ppa.md).")
    return out


AVISO_SOBRE_COLOCACION = ("Colocación: el aislante va por el exterior del sobrecimiento (o del elemento que cumpla su "
                          "función), desde el nivel de piso terminado hasta el hombro de la fundación o hasta 30 cm "
                          "bajo el nivel de terreno; el radier o la losa sobre el terreno no exige aislante bajo ellos.")
AVISO_SOBRE_VIAS = "Vías: aislante rotulado según NCh 2251 con R100 >= el mínimo, o solución inscrita en el LOSCAT."
AVISO_SIN_SOBRE = ("Si hay piso sobre el terreno sin sobrecimiento, el elemento que separa el piso terminado y los "
                   "muros del terreno debe cumplir el mismo R100: en ese caso declare existe: true con ese elemento.")


def _plan_r100_sobrecimiento(plan_id: str) -> dict | None:
    """R100 de sobrecimiento del plan (decreto; si no hay, actos MINVU; última etapa). Carga pda.py aquí, no al importar."""
    spec = importlib.util.spec_from_file_location("_rt_pda", Path(__file__).resolve().parent / "pda.py")
    pda = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pda)
    ex = pda.exigencias(plan_id)
    fila = pda._ultimo_valor(ex["decreto"], "R100", r"^sobrecimientos?$") \
        or pda._ultimo_valor(ex["actos_minvu"], "R100", r"^sobrecimientos?$")
    if fila is None:
        return None
    return {"r100": float(str(fila["valor"]).replace(",", ".")),
            "fuente": f"{plan_id}: {fila['decreto']}, {fila['articulo']}, {fila['tabla']}".rstrip(", ")}


def sobrecimiento(p: dict) -> dict:
    """A.6: R100 del aislante de sobrecimiento frente a la Tabla 6 (residencial, hotel) o 13 (educación, salud).

    Entrada: {zona, uso, existe, motivo, aislante: {nombre, e_m, lambda, fuente} | {r100, acreditacion}, plan_id}.
    Con plan_id y uso residencial, el R100 del plan prevalece (inc. 2°) y el DS 15 queda como nota.
    """
    zona = str(p["zona"]).upper()
    uso = p.get("uso", "residencial")
    edu = uso in ("educacion", "salud")
    num, tabla = ("2.A.6", "Tabla 13") if edu else ("1.A.6", "Tabla 6")
    archivo = "ds15_t13_r100_sobrecimiento_edu_salud.csv" if edu else "ds15_t06_r100_sobrecimiento_residencial.csv"
    cita = f"DS 15, Art. 4.1.10 num. {num} ({tabla}): sobrecimientos de pisos sobre el terreno"
    out = {"aplica": True, "estado": None, "r100_proyecto": None, "r100_min": None,
           "fuente_exigencia": f"DS 15 {tabla}", "cita": cita, "avisos": []}
    if p.get("existe", True) is False:
        motivo = p.get("motivo") or "sin sobrecimiento"
        out.update({"aplica": False, "estado": "no aplica", "fuente_exigencia": None,
                    "cita": f"{cita}; Art. 4.1.10, definición de complejo de piso ventilado (piso que no está en contacto "
                            f"directo con el terreno: se verifica como A.3). Motivo: {motivo}"})
        out["avisos"].append(AVISO_SIN_SOBRE)
        return out
    with (DATA / archivo).open(encoding="utf-8") as f:
        fila = next((r for r in csv.DictReader(f) if r["zona"] == zona), None)
    if fila is None:
        raise ValueError(f"zona inválida: {zona}")
    ds15 = float(fila["sobrecimiento_r100"]) if fila["sobrecimiento_r100"] else None
    r100_min = ds15
    if p.get("plan_id") and uso == "residencial":
        plan = _plan_r100_sobrecimiento(p["plan_id"])
        if plan:
            r100_min = plan["r100"]
            out["fuente_exigencia"] = plan["fuente"]
            out["avisos"].append(f"Prevalece el plan (Art. 4.1.10 inc. 2°); DS 15 {tabla}, zona {zona}: "
                                 + (f"R100 {ds15:g}." if ds15 is not None else "sin exigencia."))
        else:
            out["avisos"].append(f"El plan {p['plan_id']} no fija R100 de sobrecimiento: rige el DS 15 {tabla}.")
    out["r100_min"] = r100_min
    ais = p.get("aislante") or {}
    if "r100" in ais or "r100" in p:
        out["r100_proyecto"] = round(float(ais.get("r100", p.get("r100"))), 1)
    elif "e_m" in ais and "lambda" in ais:
        out["r100_proyecto"] = round(r_capa(ais) * 100, 1)
    out["avisos"] += [AVISO_SOBRE_COLOCACION, AVISO_SOBRE_VIAS]
    if r100_min is None:
        out["estado"] = "sin exigencia"
    elif out["r100_proyecto"] is None:
        out["estado"] = "falta dato"
        out["avisos"].append("Falta el aislante: e_m y lambda, o el r100 declarado.")
    else:
        out["estado"] = "cumple" if out["r100_proyecto"] >= r100_min - 1e-9 else "no cumple"
    return out


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--sobrecimiento":
        print(json.dumps(sobrecimiento(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(calcular(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))), ensure_ascii=False, indent=2))

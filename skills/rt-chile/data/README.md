# data/ — tablas normativas en formato máquina

Solo valores de **actos públicos** (DS 15/2024 y tabla MINVU de zonas) y de **publicaciones MINVU** (planillas), con su fuente. De las normas NCh, solo valores puntuales en tabla propia,
con su cláusula (`docs/COPYRIGHT-POLICY.md`); nunca sus tablas tal como están.
Valores numéricos con punto decimal. IDs de fuente en `sources/manifest.yaml`.

| Archivo | Contenido | Fuente | Cómo se obtuvo |
|---|---|---|---|
| `zonas_comunas.csv` | Comuna → zona A–I, con límites de altitud/meridiano | `ds15-tabla-zonas` | `scripts/build_zonas_csv.py` (valida sha256) |
| `ds15_t01_u_rt_residencial.csv` | Tabla 1: U máx./Rt mín. residencial | `ds15-2024`, num. 1.A | Transcripción + OCR + test Rt≈1/U |
| `ds15_t02_r100_residencial.csv` | Tabla 2: R100 mín. residencial | `ds15-2024`, num. 1.A | Transcripción + OCR + test R100=Rt·100 |
| `ds15_t03_ventanas_pct_residencial.csv` | Tabla 3: % máx. de ventanas por zona/orientación/U | `ds15-2024`, num. 1.A.5 | Transcripción + verificación literal en `ditec-lamina-puertas-ventanas` |
| `ds15_t04_orientaciones.csv` | Tabla 4: rangos de azimut por orientación | `ds15-2024`, num. 1.A.5 | Transcripción |
| `ds15_t05_upvm_residencial.csv` | Tabla 5: Upvm máx. (zonas B–I) | `ds15-2024`, num. 1.A.5 | Transcripción + verificación literal en `ditec-lamina-puertas-ventanas` |
| `ds15_t06_r100_sobrecimiento_residencial.csv` | Tabla 6: R100 sobrecimiento | `ds15-2024`, num. 1.A.6 | Transcripción + OCR |
| `ds15_t10_u_rt_edu_salud.csv` | Tabla 10: U/Rt educación y salud | `ds15-2024`, num. 2.A | Transcripción + OCR + test Rt≈1/U |
| `ds15_t11_r100_edu_salud.csv` | Tabla 11: R100 educación y salud | `ds15-2024`, num. 2.A | Transcripción + OCR |
| `ds15_t12_ventanas_edu_salud_hoteles.csv` | Tabla 12: U/Rt de ventanas en educación, salud y hoteles | `ds15-2024`, num. 2.A.5 | Transcripción + OCR |
| `ds15_t13_r100_sobrecimiento_edu_salud.csv` | Tabla 13: R100 sobrecimiento | `ds15-2024`, num. 2.A.6 | Transcripción + OCR |
| `ds15_t07_t14_infiltracion_provincia.csv` | Tablas 7 y 14 (iguales): clase máx. de infiltración por provincia | `ds15-2024`, num. 1.C y 2.C | Transcripción de imagen + test de cobertura de las 56 provincias de la tabla de zonas; contraste con `ditec-lamina-rt` (C24) |
| `ds15_t08_muestra_infiltracion_residencial.csv` | Tabla 8: muestra del ensayo en terreno, residencial | `ds15-2024`, num. 1.C | Transcripción de imagen (">501" registrado como 502+) |
| `ds15_t09_t16_permeabilidad_zona.csv` | Tablas 9 y 16 (iguales): clase mín. de permeabilidad por zona | `ds15-2024`, num. 1.C y 2.C | Transcripción de imagen |
| `ds15_t15_muestra_infiltracion_educacion.csv` | Tabla 15: muestra por recintos docentes | `ds15-2024`, num. 2.C | Transcripción de imagen |
| `ventanas_techumbre_ds15.csv` | U máx. de ventanas en techumbre con inclinación ≤ 60°, zonas B–I (A sin valor) | `ds15-2024`, num. 1.A.5 y 2.A.5 (D.O. 27-05-2024, pp. 8 y 15) | Lectura del texto del decreto (no es tabla numerada) |
| `res1802_anexo2_rs.csv` | Rsi/Rse para cálculo de condensación | `res-ex-1802-2025`, Anexo 2 | Lectura de imagen (PDF escaneado) + OCR |
| `res1802_anexo1_clima.csv` | T°ext/HRext por zona y comuna o localidad (Anexo 1) | `res-ex-1802-2025`, Anexo 1 | `scripts/build_res1802_anexo1.py` (OCR por coordenadas) + corrección manual con las imágenes de pp. 4–11 + test de unión con `zonas_comunas.csv` |
| `res1802_macrozonas.csv` | T°ext/HRext por macrozona | `res-ex-1802-2025`, Anexo 1 (final) | Lectura de imagen + OCR |
| `res1802_condiciones.csv` | Condiciones de cálculo de condensación: T° y HR interior, φ crítico (100 %) y para moho (80 %), μ infinito | `res-ex-1802-2025`, num. 1.1, 1.2 y nota del 1.3 (pp. 2–3) | Lectura de imagen (PDF escaneado) |
| `pda.csv` | 650 valores de las tablas térmicas de vivienda de 11 PDA/PPA (con artículo, tabla y etapa) | 11 decretos MMA (IDs `pda-*`/`ppa-*`) | Transcripción por plan + OCR independiente por tabla; registros en `docs/pda-verificacion/` |
| `pda_planes.csv` | Comuna → plan, cobertura total/parcial, exige envolvente (sí/no) | Art. 1 de cada decreto | Lectura del texto; nombres alineados con `zonas_comunas.csv` |
| `pda_ventilacion.csv` | Por plan con envolvente: artículo de ventilación de la vivienda nueva, si exige dispositivos de entrada de aire o deja elegirlas, y puntos mínimos de extracción | 11 decretos MMA (IDs `pda-*`/`ppa-*`) | Lectura del texto de cada decreto (2026-12-18); el artículo coincide con la nota de `pda.csv` (test) |
| `pda_minvu_actos.csv` | 454 valores de actos MINVU que completan los PDA (Ord. 1773/2017, Ord. 209/2018, Res. Ex. 9868/2018 Temuco, Res. Ex. 1729/2019 Valdivia, Res. Ex. 9869/2018 Osorno, Ord. 840/2019) | `minvu-ord1773-2017`, `minvu-ord209-2018`, `minvu-res-ex-9869-2018`, `minvu-ord840-2019` | Transcripción de imagen + OCR; registro en `docs/pda-verificacion/minvu-actos-pda*.` |
| `nch3309_2022_ventilacion.csv` | Valores de la NCh 3309:2022 que usa `ventilacion.py` (tasa total, extracción por demanda, aberturas operables, combustión, entradas de aire), en tabla propia | `nch3309` (© INN; valores puntuales con su cláusula, sin texto) | Lectura de la copia de trabajo de la 2.ª edición (2022-06-23) el 2026-12-18; Tabla 6 desde capturas del visor oficial del 2026-12-18 |
| `nch3308_2024_ventilacion.csv` | Valores de la NCh 3308:2024 que usa `ventilacion.py --educacion` (profundidad de la ventilación natural) | `nch3308` (© INN; valores puntuales con su cláusula) | Lectura de la copia de trabajo 2024 el 2026-12-18 |
| `nch3308_2024_tasas.csv` | Tabla 2 completa: Rp, Ra, densidad y clase de aire por uso | `nch3308` (© INN; valores con su cláusula) | capturas del visor oficial del 2026-12-18 |
| `nch3308_2024_ez.csv` | Eficacia de distribución del aire (Tabla 5) | `nch3308` | capturas del visor oficial del 2026-12-18 |
| `nch3308_2024_escape.csv` | Tabla 3 completa: extracción mínima por uso | `nch3308` | capturas del visor oficial del 2026-12-18 |
| `nch3308_2024_clase_aire.csv` | Tabla 4: clase de aire de campanas y otras fuentes | `nch3308` | capturas del visor oficial del 2026-12-18 |
| `nch853_2021_conductividades.csv` | Tabla G.1 completa: λ y densidad aparente de 152 materiales | `nch853` | capturas del visor oficial del 2026-12-18 |
| `nch853_2021_anexos.csv` | Coeficientes de los Anexos D (cámaras), E (pendiente máxima), F (huecos, fijaciones, techo invertido) y B (lluvia por defecto) | `nch853` | capturas del visor oficial del 2026-12-18 |
| `nch853_2021_resistencias.csv` | Tablas 7 (Rs), 8 (cámaras no ventiladas) y 9 (entretechos), límites de 5.9.1 y 5.9.3 y valores de 5.10.3 | `nch853` | capturas del visor oficial del 2026-12-18 |
| `ventilacion_planilla_minvu.csv` | Criterios de las planillas MINVU de ventilación V3.1: redondeo, reparto por recinto seco, abertura útil por l/s y extracción continua | `planilla-ventilacion-nch3309-v31-2018` y `planilla-ventilacion-nch3309-v31` (publicaciones MINVU), con hoja y celda | Lectura de las fórmulas de la planilla + test que reproduce su ejemplo |
| `pda_otras_exigencias.csv` | Exigencias de los planes que no son de envolvente (p.ej. Temuco Art. 15: vivienda nueva sin calefacción a leña), en palabras propias | `pda-temuco-ds8-2025` (DS 8/2023 MMA, Art. 15, D.O. 07-03-2025 p. 15) | Lectura del texto del decreto; solo artículos confirmados en el PDF |

Celdas vacías = "sin exigencia" ("---" o "-" en la tabla original). "na" en la Tabla 5 = sin valor para esa combinación.

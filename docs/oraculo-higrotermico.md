# Oráculo higrotérmico: paridad con la planilla MINVU

Verificado: 2026-11-30. Herramienta de desarrollo (no va al wheel): `scripts/oraculo_higrotermico.py` y
`scripts/recalcular_lo_higrotermico.py`.

## Qué compara

`u_check.py` + `condensacion.py` contra la planilla MINVU «Análisis higrotérmico» v2026.07.13
(`minvu-analisis-higrotermico-2026-07-13` en `sources/manifest.yaml`; copia privada
`sources/private/analisis-higrotermico-v2026-07-13.xlsm`, sha256
`d2780750fc3b142d5ddd5bded213f626f178a6ecf42616ecb45729d374062b00`).

La planilla calcula mes a mes (con acumulación de agua), pero tiene un **modo de condición única**: métodos de
temperatura y humedad exterior = 3 (`Cálculos!BZ8`, `BZ9`), mes de análisis 7 (`BZ15`), φsicr = 1 (`BZ13`) y Rsi de
condensación igual al Rsi del Anexo 2 (`BZ19`). La Res. Ex. 1802 pide el cálculo en un momento determinado, y ese es
el modo que reproduce `condensacion.py` y el que configura el oráculo en cada copia.

Por caso se comparan:

- modo (métodos 3/3, mes 7, φsicr), clima e interior (θe, φe, Pe, θi, φi, Pi);
- Rt y U de la sección A (`SECCIONES`, `Cálculos!BD5`, `BG5`) contra `condensacion.py`;
- U de `u_check.py` contra 1/RT total (`Cálculos!AH19`), a 3 decimales (ver *Tolerancia*);
- θsi (θ de la última interfaz, `Cálculos!DB26`);
- por interfaz n (desde el exterior): θn, psat(θn) y Pn (`COND_INTERSTICIAL`, `Cálculos!DB/DE/DF` filas 20–26);
- riesgo superficial (`SECCIONES[cumple cond superficial]`, `BN5`) e intersticial (`COND_INTERSTICIAL[Condensa]`).

## Cómo se cargan los casos en la planilla (mapa resumido)

El mapa completo está en `MAPA` dentro de `scripts/oraculo_higrotermico.py`.

| Entrada | Celdas |
|---|---|
| Tipo de elemento, espacio bajo cubierta | `Configuración!D14` (Muro/Techo/Piso ventilado), `D19` = «No aplica» |
| Secciones (nombre, fracción) | `Configuración!E25:F26` (A con 1; B igual a A con 0) |
| Espesores (capa 1 = exterior) | `Configuración!C27:C33` |
| Materiales | biblioteca de usuario `Materiales!F29:L33` (λ y μ o Sd del caso), seleccionada en `Materiales!E8:F12` y llevada a `Configuración!E27:F33` |
| Modo y clima | `Cálculos!BZ4:BZ5` = 2 (clima de usuario), `BZ8:BZ11` = 3, 3, 2, 3; `Cálculos!CG10`/`CK10` = θe/φe del mes 7 |
| φsicr, mobiliario | `Condensación!C11` = 1, `C12` = «No» |

Los materiales se cargan como filas de usuario con los mismos λ y μ del caso, para comparar el cálculo y no las
bibliotecas. La planilla solo admite materiales de su hoja Materiales: esa es la vía que ofrece para valores propios.

## Casos

- Públicos (en el código, `CASOS_PUBLICOS`): muro, techumbre y piso ventilado de Casa Los Coihues (Dalcahue,
  3,5 °C / 98 %, Anexo 1). Los μ se toman de la hoja Materiales de la planilla, con la fila citada en `fuente_mu`.
- Privados: `sources/private/oraculo-higrotermico/casos-privados.json` (ignorado por git), los entrega el
  mantenedor. Ningún archivo versionado los nombra.

## Tolerancia

Relativa 1e-6, con un piso absoluto de 1e-9 para valores cercanos a cero: `|rt − planilla| <= max(1e-6·|planilla|, 1e-9)`.
La única excepción es la U de `u_check.py`, que el script publica con 3 decimales. Se compara a esa precisión (contra
1/RT de la planilla redondeado a 3 decimales), y la U sin redondear de la sección se compara a 1e-6 con
`condensacion.py`. No se ajusta ni el código ni la tolerancia para pasar.

## Cómo correrlo

```bash
.venv/bin/python scripts/oraculo_higrotermico.py comparar --fuente auto   # lo habitual
.venv/bin/python scripts/oraculo_higrotermico.py recalcular               # solo recalcula con LibreOffice
```

`recalcular` copia la planilla a `sources/private/oraculo-higrotermico/trabajo/<caso>.xlsm` y llama al helper con
`/usr/bin/python3` (LibreOffice + UNO, macros desactivadas). El helper corre `nice soffice --headless`, escribe,
recalcula (`calculateAll`), lee y deja `resultados/<caso>.json`. Antes exige que `pgrep -x soffice.bin` no
encuentre otro proceso, y cierra el suyo al terminar. La salida es una línea por caso y, al final,
`HIGROTERMICO OK (<n> casos)` o `HIGROTERMICO FAIL: <caso> <campo> rt=<x> planilla=<y>` (código 1).

**Respaldo Excel** (si LibreOffice no recalculara algo que dependa del VBA): `preparar --para-excel` deja las copias
con las entradas en `para-excel/` (los materiales van como referencias a `Materiales!C8:C12`). Se abren y recalculan
en Excel, se guardan en `excel/<caso>.xlsm`, y `comparar --fuente excel` (o `auto`, si están todas) las lee con
openpyxl. openpyxl se usa solo en esa ruta. Con la v2026.07.13 LibreOffice 7.3 recalcula todo lo comparado sin VBA.

## Límites

- Solo casos de una sección (A); la sección B de la planilla repite A con fracción 0.
- Momento único: no se compara la acumulación mensual de agua de la planilla (fuera del alcance de `condensacion.py`).
- Clima cargado como clima de usuario con el valor que resuelve rt-chile (Anexo 1): se compara el cálculo, no la
  tabla de comunas de la planilla.
- Hasta 7 capas y 5 materiales distintos por caso (tamaño de las tablas de la planilla).

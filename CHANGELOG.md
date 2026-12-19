# Cambios

Versionado semántico. Criterios en [docs/mantencion.md](docs/mantencion.md).

## [Sin publicar]

### Cambiado

- `informe.py`: en elementos heterogéneos muestra las capas de la sección principal, las capas que la reemplazan, una
  tabla por sección (nombre, fracción, Rt y U) y el cálculo ponderado con los límites superior e inferior (Res. Ex.
  1802 num. 3). Claves opcionales `nombre` (sección), `nota` y `superficie_m2` (elemento). Los supuestos de una capa
  sin fuente ya no se repiten por sección. Sin cambios en los resultados. Detalle en `ROADMAP.md` R1.
- `u_check.py` (NCh 853:2021): λ por `material` desde la Tabla G.1; cámaras de aire por Tabla 8 o por el Anexo D
  (emisividades, foil, cámaras angostas D.4); entretecho ventilado (Tabla 9), espacio no calefaccionado (5.10.3) y
  cámara ligeramente ventilada (5.9.3); correcciones del Anexo F (huecos, fijaciones metálicas, techo invertido con
  lluvia por defecto de la Tabla B.7); capas de espesor variable (Anexo E); avisos de las condiciones de 5.9.1.
  Con correcciones, «cumple» usa el U corregido.
- `condensacion.py` (NCh 1973:2014): revisa todas las secciones, divide las capas gruesas en subcapas y admite
  mobiliario adosado (Rsi 0,25).
- `informe.py`: la sección D calcula la ventilación con `ventilacion.py` cuando el proyecto trae `ventilacion`; la
  sección A pasa las opciones nuevas de `u_check.py` y muestra el U corregido; la sección B informa todas las secciones.
  Corrección: `_num` con 0 decimales mostraba 40 como «4». La vía R100 se rotula como alternativa y el recorrido de
  la envolvente muestra el entretecho ventilado o el espacio no calefaccionado (ROADMAP R4).

### Agregado

- `scripts/ventilacion.py`: tasa de ventilación de vivienda según NCh 3309:2022 (tasa total, extracción local de la
  Tabla 6, ingresos con el criterio DITEC de la planilla MINVU, aberturas operables y combustión) y de educación
  según NCh 3308:2024 (`--educacion`: Rp, Ra, Ez, Voz, Vot, extracción de la Tabla 3 y ventilación natural).
- Datos con cita `verified`, transcritos del visor oficial como tablas propias de valores:
  `nch3309_2022_ventilacion.csv`, `ventilacion_planilla_minvu.csv`, `nch3308_2024_tasas.csv` (Tabla 2),
  `nch3308_2024_escape.csv` (Tabla 3), `nch3308_2024_clase_aire.csv` (Tabla 4), `nch3308_2024_ez.csv` (Tabla 5),
  `nch3308_2024_ventilacion.csv`, `nch853_2021_resistencias.csv` (Tablas 7, 8 y 9), `nch853_2021_conductividades.csv`
  (Tabla G.1) y `nch853_2021_anexos.csv` (Anexos B, D, E y F). Ningún CSV existente cambió.
- `data/pda_ventilacion.csv` y `pda.ventilacion_plan()`: en los 11 planes con envolvente, si el plan exige
  dispositivos de entrada de aire (Temuco y Quillota) o deja elegir entradas naturales o mecánicas (los otros nueve),
  con su artículo y los puntos mínimos de extracción. `pda.py` e `informe.py` (sección D) lo muestran.
- `examples/vivienda-completa.yaml`: vivienda ficticia en Temuco con todas las claves del informe (secciones con
  `nombre`, `nota`, `material`, entretecho ventilado, Anexo F y `ventilacion`).
- Casos de eval `ventilacion-entradas-01` y `-02` (entradas de aire fuera de PDA y en Temuco).
- Referencias `nch3308.md`, `nch3309.md` y `exigencias-D-ventilacion.md`; ampliadas `exigencias-A-envolvente.md` y
  `exigencias-B-condensacion.md`.

## [1.2.0] — 2026-11-30

Motor de cálculo de la envolvente e informe en el orden del formato del MRT V1.04. **Los datos normativos existentes no
cambiaron:** ningún CSV de `data/` de la versión 1.1.0 se modificó; solo se agregaron tres CSV nuevos, cada uno con su
fuente verificada.

### Agregado

- `scripts/condensacion.py`: condensación superficial e intersticial en un momento único (Res. Ex. 1802), secciones A y
  B, excepciones del num. 1.3 y μ que nunca se supone (si falta, se nombra). Algoritmo propio escrito desde la planilla
  MINVU «Análisis higrotérmico» v2026.07.13, con paridad comprobada contra esa planilla (oráculo de desarrollo
  `scripts/oraculo_higrotermico.py`, fuera del wheel; `docs/oraculo-higrotermico.md`).
- `scripts/soluciones.py`: aislante mínimo por U y por R100, y 2–3 alternativas recalculadas por incumplimiento
  (opacos, puertas, ventanas por orientación y sobrecimiento), con quién ejecuta, por qué vía se acredita y su cita.
- `scripts/esquemas.py`: SVG deterministas de la sección de capas y del diagrama de Glaser (eje S'd).
- `u_check.py`: puertas (`"elemento": "puerta"`), R por capa, vía R100 y `--sobrecimiento` (A.6, Tabla 6/13 o el
  plan, casa sobre pilotes).
- `ventanas.py --uh`: A.5 por unidad habitacional (tabla del plan, OGT, Tabla 3, Upvm y ventanas en techumbre) y
  recintos exentos de A.5 (MRT V1.04, Tabla 51).
- `pda.py`: otras exigencias del plan (Temuco, Art. 15: vivienda nueva sin calefacción a leña).
- Datos nuevos: `data/pda_otras_exigencias.csv`, `data/ventanas_techumbre_ds15.csv`, `data/res1802_condiciones.csv`.
- `references/recorrido-e-informe.md` (recorrido de la envolvente y estructura del informe, MRT V1.04 Tablas 50–52);
  MRT V1.04 y la planilla higrotérmica `verified` en el manifiesto (la planilla no entra a NotebookLM).
- `install.sh --project <ruta>`: instalación por proyecto, sin la carpeta `tests/`.
- Ejemplos `examples/los-coihues.yaml` (vivienda sobre pilotes en Dalcahue) y `examples/edificio-ejemplo.yaml`
  (edificio ficticio en Temuco con varias UH).
- Paquete: `rt_chile.condensacion()`, `soluciones()`, `esquemas()` e `informe()`. Los tres primeros no tocan
  `sys.path`; `informe()` agrega su carpeta, como siempre lo hizo `informe.py`.
- Test de compatibilidad con Python 3.8 y biblioteca estándar para los scripts distribuidos.

### Cambiado

- `informe.py` sigue el formato propuesto del MRT V1.04: portada, descripción con el recorrido de la envolvente,
  metodología, A.1–A.6 (A.5 por UH), B, C, D, soluciones, resumen con supuestos y faltantes, origen de los datos y
  límites. `--salida <carpeta>/` (directorio existente o ruta terminada en `/`) escribe `informe.md` y los SVG;
  cualquier otra ruta escribe un archivo, como antes. `generar(p, hoy)` conserva su firma.
- `SKILL.md`: flujo con puertas, A.5 por UH, A.6, condensación con `scripts/condensacion.py` y soluciones; nueva
  referencia del recorrido y del informe.

### Corregido

Hallazgos de la prueba Casa Los Coihues:

1. El informe ya no escribe «Ninguno» si faltan datos, y lista como supuesto cada λ sin fuente, con elemento y capa.
2. El informe evalúa puertas, sobrecimiento y el % de ventanas de un plan de descontaminación.
3. La columna R de cada capa se llena cuando la capa trae espesor y λ.
4. `u_check.py` acepta puertas y capas de espesor 0.
5. Conteo de `pda_minvu_actos.csv` alineado: 454 valores en `data/README.md` y en `references/pda-ppa.md`.
6. `pda.py Temuco` muestra el Art. 15 (calefacción distinta de la leña).
7. La instalación por proyecto (`install.sh --project`) excluye los tests y la guía lo dice.
8. Casa sobre pilotes: A.6 no aplica (sin piso sobre el terreno, el piso es piso ventilado y se verifica en A.3).
   Sigue abierto si el pellet cuenta como «distinto de la leña» en el Art. 15 de Temuco.
9. El informe trae el detalle de cada cálculo, el origen de cada dato y soluciones recalculadas por incumplimiento.

Además:

- **V11:** la recepción atribuye el ensayo de infiltración al «4.1.10 num. 1.C/2.C (DS 15), presentado según 5.2.6 N° 7».
- **T5:** instalación por proyecto con `install.sh --project <ruta>`, en vez de un `cp` manual que copiaba `tests/`.
- **Evals y `SKILL.md`:** el calificador normaliza «N.º», «N.°», «Nro.» y «N°» a «Nº», acepta «DS MMA/MINVU Nº …» y
  «**Zona térmica:** X», y en zona-06 acepta «no tiene zona». `SKILL.md` pide listar Rsi y Rse por separado, nombrar la
  tabla del plan en la línea donde se aplica, resumir con citas y pendientes tras correr `informe.py`, cerrar siempre
  con los links (también fuera de alcance, sumando al menos dos links oficiales de RT al del sistema externo), nombrar
  la tabla del plan que fija la muestra de infiltración aunque falte el tamaño del lote (completa, con su número) y
  citar la NCh 3295 en el ensayo de infiltración.

## [1.1.0] — 2026-11-21

Empaquetado. Sin cambios en los datos normativos, en `SKILL.md`, en las referencias, en los scripts ni en `install.sh`.

### Agregado

- `pyproject.toml` y paquete `rt_chile` (Python 3.8+, solo biblioteca estándar): `rt_chile.zona()`, `rt_chile.leer_csv()`, `rt_chile.ventanas()`, `rt_chile.u_check()`, `DATA_DIR`, `SCRIPTS_DIR`. El wheel incluye `rt_chile/data/` y `rt_chile/scripts/` (sin tests). Extra opcional `rt-chile[yaml]`.
- Test de empaquetado (`skills/rt-chile/tests/test_paquete.py`).

## [1.0.1] — 2026-11-09

Correcciones de instalación y documentación tras una prueba de instalación desde cero. Sin cambios en los datos normativos.

### Corregido

- `informe.py` y `checklist.py` con entrada YAML: si falta `pyyaml`, muestran un mensaje en español con qué instalar, en vez de un traceback. El README lo indica en la sección del informe.
- `install.sh`: acepta `-h`/`--help` (muestra el uso y sale sin instalar), rechaza opciones desconocidas con error y avisa antes de reemplazar una instalación existente.
- Dependencias separadas: `requirements.txt` solo con lo que necesita el usuario (`pyyaml`) y `requirements-dev.txt` con lo de desarrollo (pytest, pypdf, pymupdf, rapidocr).
- Misma pregunta de prueba en el README, `docs/instalacion.md` e `install.sh`. Aclarado que los scripts funcionan con Python 3.8+ y que 3.12 es el entorno de desarrollo.
- `SKILL.md`: los archivos temporales se escriben en el directorio de trabajo del usuario, no en `/tmp`.

## [1.0.0] — 2026-11-06

Primera versión pública. Se publica para recibir evaluaciones de uso real.

### Limitaciones conocidas

- Medida con un solo modelo (OpenCode y DeepSeek V4.1 Flash), por reglas y sin juez automático. Esta versión no se midió con Claude Code ni con Codex.
- La auditoría a mano no salió limpia: de 18 respuestas, 1 tenía un valor incorrecto y 1 una cita incorrecta. Los datos de la skill estaban bien, pero el modelo se equivocó.
- El borrador de informe solo se probó con un proyecto ficticio.
- Hay fuentes pendientes de verificación, declaradas en `docs/verificaciones.md` y `sources/manifest.yaml`.

### Agregado

- Skill para Claude Code, Codex y OpenCode: Art. 4.1.10 OGUC (DS 15/2024), PDA/PPA, LOSCAT E14, vías de acreditación y expediente.
- Datos transcritos de fuentes oficiales: tablas del DS 15, zonas por comuna, clima de la Res. Ex. 1802 y valores de 11 planes.
- Scripts `zona.py`, `pda.py`, `u_check.py`, `ventanas.py` y `checklist.py`.
- `informe.py`: borrador de informe de un proyecto.
- Evaluaciones automáticas (90 casos y 20 preguntas de control), manual, guía de uso, ejemplos y plantillas de feedback.

### Corregido antes de publicar

- Arnés de evals: OpenCode corría dentro del repo y con la copia instalada de la skill. Se invalidaron las mediciones anteriores con ese agente y se volvió a medir.
- Las ventanas "por definir MINVU" de Talca, Valdivia y Osorno ya no se dan como pendientes: los actos MINVU las resuelven como % según el U.
- Título de la NCh 853:2021, según el D.Ex. 40/2025 leído en el Diario Oficial.

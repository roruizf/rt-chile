# Política de derechos de autor

| Tipo de fuente | Ejemplos | ¿Se puede incluir en repo / notebook público? |
|---|---|---|
| Actos oficiales publicados | DS 15/2024, OGUC, Resoluciones Exentas MINVU, decretos PDA/PPA, Ley 21.305, DDU | Sí, citando fuente oficial y fecha |
| Publicaciones MINVU/DITEC | LOSCAT, láminas DITEC, planillas MINVU, comunicados | Sí, con atribución a MINVU; no alterar |
| Manuales de terceros | MRT (Instituto de la Construcción) | Solo link + resumen propio, salvo licencia expresa (verificar) |
| Normas NCh (© INN) | NCh 853, 1079, 1973, 3117, 3137, 3295-3297, 3308, 3309, 2251, 851, 3076 | **Contenido sí, texto no.** Ver abajo |

## Normas NCh: qué se publica y qué no

Las NCh que exige la OGUC se pueden consultar gratis en el [visor del MINVU](https://normastecnicas.minvu.cl/). Que
se puedan leer no da permiso para redistribuirlas, y este repo es público. Por eso la regla separa el **contenido**
técnico, que la skill necesita para trabajar, del **texto** de la norma, que pertenece al INN.

**Se publica** (en `references/` y `data/`):
- metadatos: código, título, edición, cláusulas, rol en la RT y fecha de lectura;
- resúmenes en palabras propias de lo que exige cada cláusula que la skill usa, incluido lo que una cláusula no
  menciona;
- tablas propias con los valores que hacen falta para calcular, en el orden y formato de la skill, cada fila con su
  cita (norma, edición, cláusula o tabla) y su estado `verified` en `sources/manifest.yaml`;
- métodos de cálculo escritos como algoritmo propio en `scripts/`.

**No se publica:** el texto copiado, las tablas tal como están en la norma, sus figuras, ni capturas o conversiones
a Markdown de sus páginas.

**Copias de trabajo:** el texto completo, las capturas y las conversiones a Markdown se guardan solo en
`sources/private/` (ignorado por git) o en almacenamiento privado, para leer y verificar. Nunca se suben a un
notebook compartido.

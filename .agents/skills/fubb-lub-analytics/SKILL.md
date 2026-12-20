---
name: fubb-lub-analytics
description: Use when downloading, processing, analyzing, or designing scouting reports and player cards for FUBB / Liga Uruguaya de Basquetbol (LUB) data from FIBA LiveStats, including Four Factors, 5-zone FIBA shot charts, defensive zones, On/Off splits, xFG%/Shot Making, archetypes, pre-match matchups, or HTML/PDF/SVG Editorial Pro scouting layouts. Usar cuando el usuario mencione FUBB, LUB, fibalivestats, scouting colectivo/individual, matchup pre-partido, quintetos, zonas FIBA o fichas Basketmatica.
---

# fubb-lub-analytics

Sistema completo de datos, analítica táctica avanzada y diseño **Editorial Pro** para la FUBB / Liga Uruguaya de Básquetbol (LUB) usando **100% datos reales** de FIBA LiveStats y el pipeline canónico en la raíz del repositorio.

**Regla inviolable:** Nunca inventar datos, biografías ni proyecciones sin respaldo en los CSV reales, ni duplicar scripts en `scripts/`; los scripts de la raíz son la única fuente de verdad.

## Referencias modulares (cargar bajo demanda)

- **Endpoints, esquemas de los 13 CSV y fórmulas base FIBA/Oliver:** [references/endpoints_y_formulas.md](./references/endpoints_y_formulas.md)
- **Las 5 capas de analítica avanzada, arquetipos y umbrales de muestra:** [references/analitica_avanzada.md](./references/analitica_avanzada.md)
- **Sistema de diseño Editorial Pro (HTML/CSS/SVG autocontenido + A4):** [references/design_system.md](./references/design_system.md)

## Pipeline canónico (raíz del repositorio)

Ejecutar siempre desde la raíz usando `python` (ver `--help` en cada script para flags opcionales):

1. **Orquestador completo (recomendado):**
   ```powershell
   # Paquete pre-partido (autoscouting + rival + fichas de jugadores enlazadas):
   python 05_ejecutar_pipeline.py --equipo "GOES" --rival "PEÑAROL" --con-jugadores

   # Reprocesar solo con JSON locales ya descargados (sin red):
   python 05_ejecutar_pipeline.py --only-local --equipo "TODOS"

   # Regenerar analítica y reportes HTML sin repetir descarga:
   python 05_ejecutar_pipeline.py --skip-download --equipo "GOES" --rival "PEÑAROL" --con-jugadores

   # Paquete post-partido para un ID_Partido puntual:
   python 05_ejecutar_pipeline.py --skip-download --partido 2919705
   ```
2. **Etapas individuales (cuando solo se actualiza o audita un módulo):**
   - `01_descargar_base.py`: descarga `data.json` en `salida_fubb/raw_json/` y genera los 5 CSV base + Excel.
   - `02_analitica_pbp.py`: reconstruye quintetos sin garbage time, Clutch, ATO, pérdidas de pelota viva, duplas de asistencia y splits asistidos.
   - `03_zonificacion_tiros.py`: clasifica tiros en las 5 zonas FIBA y benchmarks LUB por equipo y jugador.
   - `04_reporte_scouting.py`: genera fichas colectivas HTML/SVG (`reportes_scouting/`).
   - `generar_ficha_jugador.py`: genera fichas individuales (`--jugador`, `--equipo` o `--partido`).
   - `lub_utils.py`: utilidades compartidas (`parse_min`, `sort_fecha_key`, `build_player_lookup`, `SANCIONES_LUB_26_27`, SVGs de cancha).

## Contrato obligatorio de análisis táctico

Al producir o extender cualquier informe colectivo, pre-partido o individual, consultar [references/analitica_avanzada.md](./references/analitica_avanzada.md) y garantizar:

1. **Métricas por 100 posesiones (`ORtg`, `DRtg`, `NetRtg`) + Four Factors** (`eFG%`, `TOV%`, `ORB%`, `DRB%`, `FTr`), siempre comparando **Temporada vs. Últimos 5 PJ (L5)**.
2. **Filtro de *garbage time*** (`Periodo == 4` y `|Ventaja| > 20`) aplicado a quintetos, On/Off, tiros asistidos/creados y mapas limpios.
3. **5 capas avanzadas estandarizadas:** Defensa concedida por 5 zonas + cruce de Matchup A vs B; Impacto On/Off desde PBP; `xFG%`/`xPPS` y `Shot Making` vs benchmark LUB; Splits contextuales (`V/D`, `Local/Visita`, `vs Top/Bottom`, `L5`); Arquetipos tácticos deterministas.
4. **Respeto estricto de muestras mínimas y alertas:** `3PA < 50` (alerta de regresión), `>= 5 PJ` para perfiles similares/arquetipos consolidados, `>= 100 pos` On y Off para impacto On/Off, `>= 15–20` tiros por zona antes de declarar zona caliente/fría.
5. **Formato ejecutable para cuerpo técnico:** abrir siempre con **Claves tácticas en 30 segundos** (3 puntos accionables respaldados por cifras reales).

## Contrato obligatorio de diseño (Editorial Pro)

Al crear o mejorar vistas HTML/PDF/SVG, consultar [references/design_system.md](./references/design_system.md) y garantizar:

- **100% HTML + CSS + SVG inline autocontenido** (cero CDNs, cero Playwright/WeasyPrint obligatorios, cero librerías JS externas) y `html.escape()` en todo texto de datos.
- **Identidad Editorial Pro** (tema claro alto contraste estilo Cleaning the Glass / Basketmática Pro): barras de percentiles `0–99` con escala divergente daltonismo-segura (polaridad invertida en `DRtg`/`TOV%`/`OPP_*`), badges de arquetipo, tarjetas KPI con delta L5 y SVGs FIBA `15m × 14m`.
- **Impresión A4 limpia** (`1` página exacta en ficha de jugador, `1–2` páginas en ficha colectiva con `break-inside: avoid`) + responsive limpio para tablet en el banco.
- **Cero marcadores vacíos:** omitir por completo bloques biográficos/históricos ausentes en los CSV.

## Gotchas críticos (no negociables)

- **Nombres abreviados en `shot_chart.csv` y `pbp.csv`:** usar siempre `build_player_lookup` + `resolve_full_name` de `lub_utils.py` (camiseta + apellido → inicial + apellido → apellido), nunca igualdad exacta de nombre completo.
- **Formato de `Fecha` y orden cronológico:** leer siempre con `dtype={"Fecha": str}` (evita que `"19.10"` pase a `19.1`) y ordenar con `sort_fecha_key()` (temporada hemisferio sur Oct → Jun).
- **Quitas administrativas FUBB:** aclarar siempre en tablas de posiciones o splits `vs Top/Bottom` que el cálculo deportivo no refleja sanciones administrativas (`SANCIONES_LUB_26_27` en `lub_utils.py`: `AGUADA: -2`, `LARRAÑAGA: -3`).
- **Promedios ponderados reales:** nunca promediar porcentajes partido a partido (`TS%`, `eFG%`, `FG%`); sumar numeradores y denominadores y dividir una sola vez.
- **Al modificar código Python del pipeline:** activar y cumplir también la skill global `python-data-expert` (separación I/O vs lógica pura, vectorización, `utf-8-sig` y `pytest`).

## Checklist de verificación antes de entregar

- [ ] Comandos referencian scripts canónicos de la raíz (`01`–`05`, `generar_ficha_jugador.py`, `lub_utils.py`).
- [ ] `Fecha` leída como `str`, nombres resueltos con `build_player_lookup` y porcentajes calculados con agregación ponderada.
- [ ] Muestras mínimas verificadas (`3PA < 50`, `PJ < 5`, posesiones On/Off, tiros por zona) y nota de sanciones FUBB presente cuando hay posiciones.
- [ ] HTML/SVG autocontenido sin peticiones externas, con `html.escape()`, percentiles con polaridad correcta e impresión A4 sin bloques partidos.

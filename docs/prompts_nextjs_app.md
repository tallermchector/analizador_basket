# Mega-Prompt Maestro: Aplicación Web de Scouting LUB 26/27 en Next.js (App Router)

Este documento contiene un único **Mega-Prompt en lenguaje natural** listo para copiar y pegar de una sola vez en cualquier agente de código IA (Antigravity, Claude Code, Cursor, Codex) para crear desde cero la aplicación web independiente de scouting de la **Liga Uruguaya de Básquetbol (LUB 2026/2027)** siguiendo la guía oficial de instalación de [Next.js App Router](https://nextjs.org/docs/app/getting-started/installation).

### Requisitos previos y uso como kit portable (`docs/`)
- **Node.js 20.9+** (requerido por la última versión de Next.js App Router) y `npm` (o `pnpm`).
- Opcional para modo producción: una base de datos **PostgreSQL / Supabase** (`DATABASE_URL`).
- **Kit autocontenido en `docs/`:** puedes copiar toda la carpeta `docs/` dentro de tu nuevo proyecto vacío. Incluye:
  - [`docs/esquema_y_muestras_reales.md`](./esquema_y_muestras_reales.md) (esquemas literales + muestras + fixtures golden)
  - `docs/referencia/scripts/` (los 7 scripts Python canónicos `01`–`05`, `generar_ficha_jugador.py`, `lub_utils.py`)
  - `docs/referencia/skill/` (`SKILL.md`, `endpoints_y_formulas.md`, `analitica_avanzada.md`, `design_system.md`)
  - `docs/referencia/datos/salida_fubb/` (los 13 CSVs reales listos para `DATA_SOURCE=csv`)
  - `docs/referencia/datos/raw_json_muestra/2919661.json` (JSON crudo real de FIBA LiveStats para probar el parser y el sync sin internet)

> **Instrucción rápida:** si copiaste `docs/` en tu proyecto nuevo, basta con decirle al agente: *"Lee `docs/prompts_nextjs_app.md` y todo `docs/referencia/` y ejecuta el Mega-Prompt completo"*. También puedes copiar y pegar directamente el bloque de abajo.

````markdown
Actúa como un arquitecto senior de software full-stack (Next.js App Router + TypeScript + PostgreSQL/Drizzle) y analista táctico de básquetbol FIBA. Tu objetivo es crear desde cero una aplicación web independiente llamada `lub-scouting-web` para el scouting colectivo, matchup pre-partido y análisis individual de la **Liga Uruguaya de Básquetbol (LUB 2026/2027 · FUBB / FIBA LiveStats)**, replicando y expandiendo la metodología del repositorio de referencia `https://github.com/tallermchector/analizador_basket`.

Antes de escribir funcionalidades, **inspecciona primero los archivos reales presentes en `./docs/` si existen en el workspace** (`docs/esquema_y_muestras_reales.md`, `docs/referencia/scripts/*.py`, `docs/referencia/skill/`, `docs/referencia/datos/salida_fubb/*.csv`, `docs/referencia/datos/partidos_lub_26_27.csv` y `docs/referencia/datos/raw_json_muestra/2919661.json`). Úsalos como fuente autoritativa de paridad para fórmulas, mapeos JSON, SVG de cancha FIBA y tests con datos reales.

Luego, crea el proyecto respetando la instalación oficial actual de Next.js App Router (`https://nextjs.org/docs/app/getting-started/installation`) y entrega una aplicación compilando en limpio, testeada y lista para correr tanto con **PostgreSQL/Supabase + sincronización directa desde FIBA LiveStats** como en **modo rápido local leyendo los CSV/JSON de `docs/referencia/datos/salida_fubb/` (o `salida_fubb/`)**.

---

### 1. Inicialización oficial de Next.js (App Router) y Stack Tecnológico

1. Crea el proyecto usando el CLI oficial (requiere Node.js 20.9+):
   ```bash
   npx create-next-app@latest lub-scouting-web --typescript --tailwind --eslint --app --src-dir --turbopack --import-alias "@/*"
   ```
   *(Si `docs/` ya está en el directorio actual, crea la app y mueve o conserva `docs/` en la raíz del proyecto Next.js generado para que `./docs/referencia/datos/salida_fubb` quede accesible directamente.)*
2. Stack obligatorio dentro de `lub-scouting-web`:
   - **Framework:** Next.js (App Router, Server Components por defecto, Client Components solo para interactividad puntual como selectores de matchup, filtros de mapa de tiros y formularios de admin).
   - **Lenguaje:** TypeScript en modo `strict: true` (cero `any` innecesarios).
   - **Estilos:** Tailwind CSS + tokens CSS propios en `src/app/globals.css` (tema **Editorial Pro** claro de alto contraste + `@media print` A4).
   - **Base de datos y ORM (Modo Producción):** PostgreSQL / Supabase con **Drizzle ORM** (`drizzle-orm`, `postgres`, `drizzle-kit`).
   - **Validación y CSV:** `zod` para validar variables de entorno, payloads JSON de FIBA LiveStats y endpoints API; `csv-parse` para importar/leer los CSV de `salida_fubb/` respetando UTF-8 BOM y strings con ceros significativos.
   - **Visualización:** **Cero librerías pesadas de gráficos (no instalar Chart.js, Recharts ni D3)**. Todos los gráficos de cancha FIBA, barras de percentiles, duelos de Four Factors y sparklines deben construirse como componentes React **SVG inline nativos** ligeros, responsivos y perfectos para impresión A4.
   - **Testing:** `vitest` para pruebas unitarias del motor analítico, geometría FIBA, parsers y adaptadores de datos.

---

### 2. Arquitectura de Datos Dual (Patrón Repository / Data Source Adapter)

Diseña una capa de repositorio desacoplada en `src/lib/data/` con una interfaz única `ScoutingRepository` y **dos implementaciones intercambiables** mediante la variable de entorno `DATA_SOURCE` (`"postgres"` | `"csv"`, con fallback claro y documentado):

#### A. Modo Producción / Live (`DATA_SOURCE=postgres`)
- **Base de datos PostgreSQL / Supabase** definida con Drizzle ORM en `src/db/schema.ts`:
  - `games`: `id` (PK `ID_Partido`), `fecha` (`text`, ej. `"19.10"`), `season_sort_key` (`integer`), `fase`, `sede`, `home_team`, `home_code`, `home_score`, `away_team`, `away_code`, `away_score`, `home_coach`, `away_coach`, `q1_home..q4_away`, `ot_home`, `ot_away`, `is_ot`, `lead_changes`, `ties`, `referee_1..3`, `source_url`, `raw_json` (`jsonb` opcional), `synced_at`.
  - `team_game_stats`: 2 filas por partido (`game_id`, `team`, `opponent`, `is_home`, `won`, boxscore completo, `pts_paint`, `pts_off_tov`, `pts_second_chance`, `pts_fastbreak`, `pts_bench`, `max_lead`, `max_run`, `min_leading`, `est_possessions`, `efg_pct`, `ts_pct`, `ortg`, `drtg`, `eff`).
  - `player_game_stats`: `game_id`, `fecha`, `team`, `player_name`, `jersey` (`text`), `position`, `is_starter`, `minutes_raw`, `minutes_dec`, tiros (`fgm/fga`, `p2m/p2a`, `p3m/p3a`, `ftm/fta`), rebotes (`orb/drb/reb`), `ast`, `tov`, `stl`, `blk`, `pf`, `pfr`, `plus_minus`, `eff`, `efg_pct`, `ts_pct`.
  - `shots`: `game_id`, `action_number`, `fecha`, `team`, `defender_team`, `player_short`, `player_full`, `jersey`, `period`, `shot_type` (`2pt`/`3pt`), `subtype`, `made` (`boolean`), `x`, `y`, `zone`, `dist_m`, `shot_points`, `is_assisted`, `is_garbage_time`.
  - `pbp_events`: `game_id`, `action_number`, `period`, `clock`, `clock_sec`, `score_home`, `score_away`, `lead`, `team`, `player_short`, `player_full`, `jersey`, `action`, `subtype`, `success`, `qualifiers`, `is_garbage_time`, `is_clutch`.
  - Tablas agregadas/materializables o calculadas en sincronización: `lineups`, `assist_pairs`, `team_pbp_trends`, `player_assisted_splits`, `team_sanctions` (sembrada por defecto con `AGUADA: -2`, `LARRAÑAGA: -3`), y `sync_logs`.
- **Motor de sincronización en TypeScript (`src/lib/fiba/sync.ts`):**
  - Consulta directamente los feeds públicos JSON de Genius Sports / FIBA LiveStats (sin navegador headless):
    - Partido: `https://fibalivestats.dcd.shared.geniussports.com/data/{ID_Partido}/data.json`
    - Competición LUB: `https://fibalivestats.dcd.shared.geniussports.com/data/competition/48785.json`
  - Envía siempre headers: `User-Agent` estándar, `Accept: application/json`, `Referer: https://www.fubb.org.uy/`.
  - Soporta tanto el JSON crudo (`data.tm`) como wrappers con `api_responses`.
  - Es 100% **idempotente** por `game_id` (transacción por partido que actualiza o reemplaza sus filas sin duplicar tiros ni eventos PBP) y recalcula las tablas derivadas (quintetos, zonas, duplas, On/Off) al terminar.

#### B. Modo Rápido / Local / Seed (`DATA_SOURCE=csv`)
- Implementa `src/lib/csv/loader.ts` que lee en el servidor directamente los CSV procesados desde `CSV_DATA_DIR` (autodetectando `./docs/referencia/datos/salida_fubb`, `./data/salida_fubb` o `../analizador_basket/salida_fubb` si no se sobreescribe en `.env`):
  - `partidos.csv`, `equipos_por_partido.csv`, `boxscore_jugadores.csv`, `shot_chart.csv`, `pbp.csv`, `quintetos.csv`, `conexiones_asistencias.csv`, `tendencias_pbp_equipo.csv`, `tiros_asistidos_jugador.csv`, `shot_chart_zonas.csv`, `zonas_liga_benchmark.csv`, `zonas_por_equipo.csv`, `zonas_por_jugador.csv`.
- Incluye caché en memoria del servidor invalidable desde `/api/admin/revalidate` o al reimportar.
- También ofrece un servicio `importCsvDirectoryToPostgres(dirPath)` invocable por script CLI (`npm run db:seed:csv`) y desde el Panel Admin para sembrar PostgreSQL en segundos desde `salida_fubb/`.

---

### 3. Reglas Críticas de Integridad del Dominio (No Negociables)

Implementa estas guardas en módulos puros de TypeScript (`src/lib/analytics/`):

1. **Fechas `"DD.MM"` y orden cronológico (`sortFechaKey`):**
   - Leer y conservar `Fecha` siempre como `string` (nunca convertir a `number` ni `Date` ambiguo).
   - La temporada LUB corre en hemisferio sur (`Octubre → Junio`): los meses `01..07` suman `+12` para ordenarse después de Diciembre (`12`).
   - Defensa contra corrupción histórica de Excel: si el mes viene como `"1"` (1 solo dígito literal, p. ej. `"19.1"`), interpretarlo como mes `10` (`"19.10"`).
2. **Resolución de nombres abreviados (`buildPlayerLookup` + `resolveFullName`):**
   - `boxscore_jugadores` trae nombre completo (`"Ja'heim Hudson"`), mientras `shot_chart` y `pbp` traen abreviado (`"J. HUDSON"`).
   - Cruzar siempre en 3 niveles por equipo: (1) `(team, jerseyInt, lastName)` → (2) `(team, initial, lastName)` → (3) `(team, lastName)`. Nunca por igualdad exacta de string completo.
3. **Agregación ponderada real:**
   - Nunca promediar porcentajes ni ratings partido a partido (`TS%`, `eFG%`, `FG%`, `ORtg`, `DRtg`). Sumar siempre numeradores y denominadores sobre el conjunto de partidos/posesiones y dividir una sola vez.
4. **Sanciones administrativas FUBB (`SANCIONES_LUB_26_27`):**
   - Sembrar y mostrar `AGUADA: -2` y `LARRAÑAGA: -3`. Toda tabla de posiciones o split `vs Top/Bottom` debe mostrar el récord deportivo y aclarar explícitamente la nota de quitas administrativas del tribunal.
5. **Cero datos inventados ni marcadores vacíos:**
   - Si no hay altura, edad, nacionalidad, fotos o historial previo en los datos reales, **omitir por completo esos bloques** (nunca mostrar `"N/D"` masivos ni datos ficticios).

---

### 4. Motor Analítico Completo (FIBA / Dean Oliver + 5 Capas Avanzadas)

Implementa en `src/lib/analytics/` funciones puras, tipadas y testeadas para:

#### Base FIBA / Dean Oliver y Geometría de 5 Zonas FIBA
- **Posesiones estimadas (Oliver):**
  - `Poss_team = FGA + 0.44 * FTA - 1.07 * (ORB / (ORB + DRB_opp)) * (FGA - FGM) + TOV`
  - `Posesiones_Est = 0.5 * (Poss_local + Poss_visita)`
- **Four Factors y eficiencia:** `eFG%`, `TS%`, `ORtg`, `DRtg`, `NetRtg`, `TOV%`, `ORB%`, `DRB%`, `FTr`, `3PAr`, `PPT`, `PP2P`, `PP3P`, `PPFT`, `EFF`.
- **Filtros PBP canónicos:**
  - *Garbage time:* `period === 4 && Math.abs(lead) > 20` (excluido por defecto en quintetos, On/Off y splits de tiros asistidos/creados).
  - *Clutch:* `period >= 4 && clockSec <= 300 && Math.abs(lead) <= 5`.
  - *Tiro asistido:* evento inmediatamente posterior (ordenado por `action_number`) es `assist` del mismo equipo.
  - *ATO PPP:* eficiencia tras tiempo muerto (`timeout`) sin contaminar entre cuartos; *Pelota viva:* `%` de pérdidas que son robos.
- **5 Zonas FIBA (`14m` media cancha × `15m` ancho, aro en `(1.575m, 7.5m)`):**
  - Plegar `x > 50` con `xf = 100 - x`, `yf = 100 - y`; `xm = (xf / 50) * 14`, `ym = (yf / 100) * 15`, `dist = hypot(xm - 1.575, ym - 7.5)`.
  - Orden estricto:
    1. Si `shot_type === "3pt" || dist >= 6.65`: si `xm <= 3.1 && (ym <= 1.5 || ym >= 13.5)` → **`Triple Esquina`**; si no → **`Triple Frontal / 45°`**.
    2. Si `dist <= 1.45` → **`Aro / Zona Restringida`**.
    3. Si `xm <= 5.8 && ym >= 5.05 && ym <= 9.95` → **`Pintura No Restringida`**.
    4. Resto → **`Media Distancia`**.

#### Las 5 Capas Analíticas Avanzadas
1. **Capa 1 — Defensa por 5 Zonas Concedida + Matchup Pre-Partido (`A vs B`):**
   - Asignar `defender_team` a cada tiro, calcular `OPP_Frec%`, `OPP_FG%`, `OPP_PPS`, `Dif_OPP_FG%_vs_LUB = OPP_FG% - FG_Liga%` (negativo = buena defensa) y `Dif_OPP_Frec%_vs_LUB`.
   - En el Matchup bidireccional (`Ataque A vs Defensa B` y `Ataque B vs Defensa A`):
     - `Ventaja_Zona_{A→B} = (FG%_{A,z} - FG_Liga%_z) + (OPP_FG%_{B,z} - FG_Liga%_z)`
     - `Presión_Volumen_{A→B} = (Frec%_{A,z} - Frec_Liga%_z) + (OPP_Frec%_{B,z} - Frec_Liga%_z)`
     - Marcar **Foco prioritario** si `Ventaja_Zona >= +3.0 pp` (con `>= 20` intentos en ambos) y **Zona trampa** si `<= -3.0 pp`.
   - Cruce de Four Factors enfrentados (`eFG% A vs OPP_eFG% B`, `TOV% A vs OPP_TOV% B + TOV_Viva%`, `ORB% A vs 100 - DRB% B`, `FTr A vs OPP_FTr B`) y ritmo esperado `0.5 * (Pace_A + Pace_B)`.
2. **Capa 2 — Impacto On/Off por Jugador desde PBP (Sin Garbage Time):**
   - Reconstruir stints de 5 jugadores desde titulares + sustituciones excluyendo `Q4 |Ventaja| > 20`.
   - Calcular sobre los partidos donde el jugador tuvo `MIN > 0`: `ORtg_On/Off`, `DRtg_On/Off`, `NetRtg_On/Off`, `Delta_ORtg`, `Delta_DRtg`, `Delta_NetRtg` (y opcionalmente Four Factors On/Off).
   - **Guardas:** exigir `Poss_On >= 100 && Poss_Off >= 100` (si no, atenuar con badge `Muestra baja`), prohibir conclusiones On/Off en `L5`, y señalar si el jugador comparte `> 75%` de sus minutos con los titulares (colinealidad).
3. **Capa 3 — Calidad de Tiro Esperada (`xFG%` / `xPPS`) y `Shot Making`:**
   - Sin ML caja negra; 100% auditable con el benchmark LUB de las 5 zonas:
     - `xFG% = sum(FGA_z * FG_Liga%_z) / sum(FGA_z)`
     - `xPPS = sum(FGA_z * PPS_Liga_z) / sum(FGA_z)` (`xeFG% = xPPS / 2 * 100`)
     - `Shot_Making_FG = FG%_real - xFG%`, `Shot_Making_PPS = PPS_real - xPPS`, `Puntos_Sobre_Esperado = sum(Puntos_z - FGA_z * PPS_Liga_z)`.
   - Clasificar en los 4 cuadrantes tácticos (*Élite*, *Buena selección / frío → regresión positiva*, *Tiros difíciles / caliente → regresión negativa*, *Mala selección y ejecución*).
4. **Capa 4 — Splits Contextuales y Forma Reciente:**
   - `Victorias vs Derrotas` (resaltando automáticamente el Four Factor con mayor brecha `|V - D|`).
   - `Local vs Visitante`.
   - `vs Top 50%` vs `vs Bottom 50%` (según tabla deportiva con aclaración de `SANCIONES_LUB_26_27`).
   - `Temporada vs Últimos 5 PJ (L5)` con deltas (`ΔORtg`, `ΔDRtg`, `ΔNetRtg`, `ΔPace`, Four Factors), alerta de tendencia si `|ΔNetRtg| >= 4.0` o `|ΔPace| >= 3.0` (`>= 3 PJ`) y alerta de cambio de rotación/recambio si `|MIN_L5 - MIN_Temp| >= 5.0` o `PJ <= 5 && MIN_L5 >= 15`.
5. **Capa 5 — Arquetipos Tácticos Deterministas + Tabla Maestra de Muestras Mínimas:**
   - Evaluar solo si `PJ >= 5 && MIN_tot >= 75` (si no: `Muestra en desarrollo`).
   - Orden estricto de prioridad (primer criterio cumplido):
     1. **Creador Primario:** `AST_40 >= 5.0 && (Uso_40 >= 16.0 || Pct_Asist_Total <= 45)`
     2. **Anotador con Balón:** `Uso_40 >= 18.0 && Pct_Asist_Total <= 50 && AST_40 < 5.0`
     3. **Stretch Big:** `(REB_40 >= 7.0 || isBigPosition) && ThreePAr >= 30`
     4. **Interior Finalizador / Rim Runner:** `Pct_Pintura >= 65 && ThreePAr < 15 && (REB_40 >= 7.5 || RO_40 >= 2.2)`
     5. **Tirador Especialista (C&S):** `ThreePAr >= 50 && (Pct_3P_Asist >= 75 || Pct_Asist_Total >= 70)`
     6. **3&D / Especialista Perimetral:** `ThreePAr >= 35 && (ROB_40 >= 1.5 || Delta_DRtg <= -2.0) && Uso_40 < 16.0`
     7. **Conector / Rol Híbrido:** resto con muestra válida.
   - **Alertas de muestra obligatorias en UI:**
     - `3PA < 50`: mostrar badge `⚠ <50 3PA (regresión a la media)`.
     - Zonas con `< 15 FGA` (jugador) o `< 20 FGA` (equipo): borde punteado en SVG y excluidas de "Claves tácticas".
     - `PJ < 5`: omitir por completo el bloque "Perfiles similares" (distancia euclídea estandarizada sobre `PTS_40`, `REB_40`, `AST_40`, `3PAr`, `FTr`, `TS%`, `TOV%`).
     - Splits con `< 3 PJ`: marcar `Muestra chica (<3 PJ)`.
     - `ATO_Posesiones < 10`: mostrar en KPI pero no generar regla defensiva principal.

---

### 5. Sistema de Diseño Editorial Pro (Cleaning the Glass / Basketmática Pro)

- **Tema claro de alto contraste** (óptimo para tablet bajo luces de gimnasio y para impresión A4):
  - Superficies/inks: `--bg-page: #F1F5F9`, `--bg-sheet: #FFFFFF`, `--bg-subtle: #F8FAFC`, `--ink: #0F172A`, `--ink-2: #334155`, `--mute: #64748B`, `--hair: #DCE2EA`.
  - Identidad: `--accent: #0F3578` (Autoscouting / Primario), `--rival: #B91C1C` (Rival en Matchup).
  - **Escala divergente de percentiles `0–99` (daltonismo-segura):**
    - `P80–P99` Élite: `#0F766E` / fondo `#CCFBF1`
    - `P60–P79` Sobre media: `#0369A1` / fondo `#E0F2FE`
    - `P40–P59` Promedio: `#64748B` / fondo `#F1F5F9`
    - `P20–P39` Bajo media: `#B45309` / fondo `#FEF3C7`
    - `P0–P19` Crítico: `#B91C1C` / fondo `#FEE2E2`
  - **Polaridad consistente:** "teal/verde a la derecha (`P80+`) = **siempre bueno**". Invertir automáticamente (`100 - pct`) en `DRtg`, `TOV%`, `OPP_eFG%`, `OPP_ORB%`, `OPP_FTr`, `OPP_FG%` por zona y `FP/40`.
  - **Tipografía numérica:** `font-variant-numeric: tabular-nums` en todas las tablas y KPIs.
- **Componentes visuales reutilizables (`src/components/scouting/`):**
  - `KpiDeltaCard`: cifra principal, ranking/percentil LUB (`#2 de 12 · P91`), badge delta L5 (`Ult. 5: +6.2 ▲`) y sparkline SVG opcional.
  - `PercentileBar`: valor + track `6px` con línea central al `50%` (media LUB) + pill `P84` (atenuada `opacity-45` si muestra baja).
  - `TacticalKeysBox`: "Claves tácticas en 30 segundos" (3–4 bullets generados desde datos reales).
  - `ArchetypeBadge`: pill de arquetipo determinista con tooltip explicativo.
  - `FibaZoneCourtSvg`: media cancha FIBA `15m × 14m` con las 5 zonas coloreadas (modo `offense` y modo `defense` con polaridad invertida, y borde punteado `stroke-dasharray="4 3"` en baja muestra).
  - `PlayerShotChartSvg`: mapa de tiros SVG con `●` asistido / `◆` creado solo, acierto/fallo y selector opcional para destacar un partido puntual sobre el fondo de temporada.
  - `FourFactorsDuel`: barras enfrentadas `Equipo A` vs `Rival B` desde eje central.
  - `PrintA4Button`: botón `.no-print` que invoca `window.print()`.
- **Impresión PDF A4 (`@media print`):**
  - `@page { size: A4 portrait; margin: 8mm; }`, `print-color-adjust: exact`, ocultar navegación/filtros (`.no-print`), `break-inside: avoid` en tarjetas, SVGs y tablas. Presupuesto estricto: **1 página A4** en Ficha de Jugador y Matchup Pre-Partido; **1–2 páginas A4** en Ficha Colectiva (sin líneas huérfanas). Responsive limpio para tablet (`<= 820px`).

---

### 6. Rutas App Router y Panel Admin Protegido

Construye las siguientes rutas en `src/app/`:

1. **`/` (Home — Panorama LUB 26/27):**
   - Tabla de posiciones deportiva + columna/nota de quitas FUBB (`SANCIONES_LUB_26_27`), `ORtg`, `DRtg`, `NetRtg`, `Pace`, racha `L5` y enlace directo a cada equipo.
   - Selector rápido de **Matchup Pre-Partido** (`Equipo A` vs `Equipo B` → redirige a `/matchup/[equipoA]/[equipoB]`).
   - Top líderes de la liga (eficiencia, `Shot Making`, impacto `On/Off` con filtro de muestra mínima) y buscador instantáneo de jugadores/equipos.
2. **`/equipos/[slug]` (Scouting Colectivo Editorial Pro):**
   - Header táctico (récord, Pace, Clutch, `%` asistidos, nota de sanción si aplica) + botón Imprimir A4 + acceso rápido "Analizar Matchup con este equipo".
   - KPI Strip (4 tarjetas: `ORtg`, `DRtg`, `NetRtg`, `ATO PPP` + `% Pelota Viva` + delta L5).
   - "Claves tácticas en 30 segundos" + Fortalezas vs Focos Vulnerables.
   - Four Factors + Splits Contextuales (`Temporada + Rank/Pxx`, `L5`, `V vs D`, `Local vs Visita`, `vs Top/Bottom 50%`) con barras de percentiles.
   - Perfil Espacial de 5 Zonas FIBA lado a lado (**Ataque propio** + **Defensa concedida**) + tabla con `xPPS`, `PPS real` y `Shot Making`.
   - Top Quintetos sin *garbage time* (`MIN`, `Poss`, `ORtg`, `DRtg`, `NetRtg`, `DRB%`, `Clutch`).
   - Rotación principal (enlazada a `/jugadores/[slug]`, con `ArchetypeBadge`, alerta de cambio L5, `TS%` ponderado y `On/Off ΔNet`) + Top Duplas de Asistencia.
3. **`/matchup` y `/matchup/[equipoA]/[equipoB]` (Dossier Pre-Partido Interactivo):**
   - Selectores para cambiar `Equipo A` y `Rival B` sin recargar toda la página (navegación por URL limpia compartible).
   - Duelo enfrentado de Four Factors + ritmo esperado + vías de anotación (pintura, 2da oportunidad, tras pérdida, contraataque).
   - Cruce bidireccional de 5 zonas FIBA (*Dónde lastima A a B* y *Dónde lastima B a A*) con dos pares de canchas/tablas destacando focos prioritarios (`>= +3.0 pp`) y zonas trampa (`<= -3.0 pp`).
   - Bloque "3 Claves del Partido" + enlaces directos a ambas fichas completas + Impresión A4 en 1 hoja.
4. **`/jugadores/[slug]` (Ficha Individual Editorial Pro):**
   - Header con `#Dorsal`, Nombre, Equipo, Posición, `PJ`, `MIN/PJ` y `ArchetypeBadge`.
   - KPI Strip (`PTS/40`, `REB/40`, `AST/40`, `TS%` / `Shot Making`, `On/Off ΔNet` o `EFF/PJ` si baja muestra).
   - Tabla Temporada / L5 / Per-40 + barras de percentiles LUB `0–99` (`eFG%`, `TS%`, `3PAr`, `FTr`, `TOV%` invertido, `AST%`, `ORB%`, `DRB%`) + alerta `⚠ <50 3PA`.
   - Panel espacial + creación: `PlayerShotChartSvg` (con selector interactivo de partido para resaltar tiros de un juego sobre el fondo de temporada), tabla de 5 zonas (`xFG%` vs `FG%` + `Shot Making`), barra `% Asistidos vs Creados Solos` (sin GT) y conexiones de asistencia (`Quién lo asiste` / `A quién asiste`).
   - Pie compacto: Récords de temporada, FODA 2×2 basado en datos y Perfiles Similares LUB (omitido si `PJ < 5`).
5. **`/admin` (Panel de Administración Protegido) + Auth:**
   - Protegido con `src/middleware.ts` + login en `/admin/login` usando sesión firmada en cookie `HttpOnly` (`ADMIN_PASSWORD` / `SESSION_SECRET` en `.env`, compatible con ampliar a Supabase Auth).
   - Muestra estado de conexión (`DATA_SOURCE`, total de partidos/tiros/eventos PBP cargados, último `sync_log`).
   - Acciones protegidas (vía Server Actions / Route Handlers `POST /api/admin/sync`, `POST /api/admin/import-csv`):
     - Sincronizar un `ID_Partido` puntual desde FIBA LiveStats (`data.json`).
     - Detectar y sincronizar partidos nuevos desde el feed de competición (`48785.json`) o lista de IDs.
     - Importar / sembrar PostgreSQL desde la carpeta local `salida_fubb/` (CSV/JSON).
     - Gestionar sanciones administrativas (`team_sanctions`) y revalidar caché (`revalidatePath`).
6. **`/api/health`**: devuelve estado de la app, fuente activa (`postgres` o `csv`) y conteo básico de partidos.

---

### 7. Contratos Reales del Repositorio (JSON FIBA LiveStats, Reglas PBP y Fixtures Golden)

Usa exactamente estos contratos verificados sobre los archivos reales de `tallermchector/analizador_basket` (`salida_fubb/`, `01_descargar_base.py`, `02_analitica_pbp.py`, `03_zonificacion_tiros.py`, `lub_utils.py`; detalle extendido en `docs/esquema_y_muestras_reales.md`):

#### A. Peculiaridades reales de `data.json` (FIBA LiveStats)
- **Orden inverso en `data.pbp`:** el array `pbp` llega de fin a inicio (`actionNumber: 839, 838, 836...` desde `Q4 00:00` hacia atrás). **Obligatorio** ordenar por `actionNumber` ascendente antes de procesar sustituciones, ATO o `assist`.
- **Campos exactos de `pbp[]`:** `period` (num), `gt` (`"MM:SS"`), `s1` y `s2` (**strings**, ej. `"78"`, `"94"` — convertir con `Number()`), `lead` (num), `tno` (`0` juego/reloj, `1` local `tm["1"]`, `2` visitante `tm["2"]`), `player` (abreviado ej. `"M. ZUBIAURRE"`), `shirtNumber` (string), `actionType`, `subType`, `success` (`1`/`0`), `qualifier` (`string[]` ej. `["2ndchance", "pointsinthepaint"]`), `actionNumber`.
- **Campos exactos de `tm["1"|"2"].shot[]`:** `r` (`1`/`0` acierto/fallo), `x` y `y` (`0..100`), `per` (período), `actionType` (`"2pt"`/`"3pt"`), `subType` (`"layup"`, `"jumpshot"`, etc.), `player` (abreviado `"D. MOORE"`), `shirtNumber`, `actionNumber`.
- **Campos exactos de `tm["1"|"2"]` y `pl`:**
  - Equipo: `name`, `code`, `coach`, `score`, `p1_score..p4_score`, `p5_score` (OT), `tot_sFieldGoalsMade/Attempted`, `tot_sTwoPointersMade/Attempted`, `tot_sThreePointersMade/Attempted`, `tot_sFreeThrowsMade/Attempted`, `tot_sReboundsOffensive/Defensive/Total/Team`, `tot_sAssists`, `tot_sTurnovers`, `tot_sSteals`, `tot_sBlocks`, `tot_sFoulsPersonal`, `tot_sFoulsOn`, `tot_sPointsInThePaint`, `tot_sPointsFromTurnovers`, `tot_sPointsSecondChance`, `tot_sPointsFastBreak`, `tot_sBenchPoints`, `tot_sBiggestLead`, `tot_sBiggestScoringRun`, `tot_sTimeLeading`, `tot_sLeadChanges`, `tot_sTimesScoresLevel`, `tot_eff_1`. *(Opcionales solo en JSON: `logo`, `logoT`, `logoS`.)*
  - Jugador (`pl[id]`): `firstName`, `familyName`, `name`, `shirtNumber`, `playingPosition`, `starter` (`1`/`0`), `sMinutes` (`"28:34"`), `sPoints`, `sFieldGoalsMade/Attempted`, `sTwoPointersMade/Attempted`, `sThreePointersMade/Attempted`, `sFreeThrowsMade/Attempted`, `sReboundsOffensive/Defensive/Total`, `sAssists`, `sTurnovers`, `sSteals`, `sBlocks`, `sBlocksReceived`, `sFoulsPersonal`, `sFoulsOn`, `sPointsInThePaint`, `sPointsSecondChance`, `sPointsFastBreak`, `sPlusMinusPoints`, `eff_1`. *(Opcionales solo en JSON: `photoT`, `photoS`; omitir si faltan en modo CSV.)*
  - Árbitros: `officials.referee1.name`, `officials.referee2.name`, `officials.referee3.name`.

#### B. Valores reales de `pbp.csv` y máquina de estados exacta (`02_analitica_pbp.py`)
- **`Accion` (16 valores reales en 40.179 eventos LUB):** `2pt`, `3pt`, `assist`, `block`, `foul`, `foulon`, `freethrow`, `game`, `headcoachchallenge`, `jumpball`, `period`, `rebound`, `steal`, `substitution`, `timeout`, `turnover`.
- **`Subtipo` clave:** `substitution` (`in`/`out`), `timeout` (`full`/`officials`), `rebound` (`offensive`/`defensive`), `freethrow` (`1of1`, `1of2`, `1of3`, `2of2`, `2of3`, `3of3`), `turnover` (`badpass`, `ballhandling`, `travel`, `offensive`, `24sec`, `outofbounds`, etc.).
- **Paridad obligatoria con `02_analitica_pbp.py`:**
  - Al cambiar de período (`period !== prevPeriod`), reiniciar `prevSec = period > 4 ? 300 : 600` y **resetear `atoActive` de ambos equipos a `false`**.
  - **Pérdida de pelota viva (`TOV_Pelota_Viva`):** `Accion === "turnover"` seguida inmediatamente en el array ordenado por `evs[i + 1]?.Accion === "steal"`.
  - **Fin de posesión (`endPoss`):** `2pt`, `3pt`, `turnover` o `freethrow` cuyo `Subtipo` contenga `1of1`, `2of2` o `3of3`. Cada `endPoss` suma `+1` a ambos quintetos en cancha y al cerrar el stint se divide por `2` (`poss = Math.max(1, rawPoss / 2)`).
  - **ATO:** `Accion === "timeout"` activa `atoActive[tm] = true`; el siguiente `endPoss` de `tm` suma `+1` a `ATO_Posesiones`, suma `ptsScored` a `ATO_Puntos` y apaga `atoActive[tm] = false`.

#### C. 12 Equipos reales LUB 26/27 y columnas exactas clave de `salida_fubb/`
- **12 equipos canónicos:** `AGUADA`, `ATENAS`, `BIGUA`, `D SPORTING`, `GOES`, `HEBRAICA Y MACABI`, `LARRAÑAGA`, `MALVIN`, `NACIONAL`, `PEÑAROL`, `UNION ATLETICA`, `URUNDAY UNIVERSITARIO`.
- **Columnas literales críticas (UTF-8 BOM `utf-8-sig`):**
  - `partidos.csv`: `ID_Partido, Fecha, Fase, Sede, Local, Cod_Local, PTS_Local, Visitante, Cod_Visitante, PTS_Visitante, DT_Local, DT_Visitante, Q1_Local..Q4_Visita, OT_Local, OT_Visita, En_OT, Cambios_Liderazgo, Empates, Arbitro_1..3, URL_Partido`.
  - `equipos_por_partido.csv`: `ID_Partido, Fecha, Condicion, Equipo, Codigo, Rival, Gano, PTS, PTS_Rival, Dif, FGM, FGA, TC%, 2PM..TL%, RO, RD, REB_Tot, REB_Equipo, AST, TOV, ROB, TAP, FP, FR, PTS_Pintura, PTS_Tras_Perdida, PTS_2da_Oportunidad, PTS_Contraataque, PTS_Banco, Max_Ventaja, Max_Racha, Min_Ganando, Posesiones_Est, eFG%, TS%, TOV%, ORB%, DRB%, FTr, 3PAr, AST%, ORtg, DRtg, NetRtg, EFF`.
  - `boxscore_jugadores.csv`: `ID_Partido, Fecha, Equipo, Rival, Condicion, Jugador, Camiseta, Posicion, Titular, MIN, PTS, FGM..TL%, RO, RD, REB, AST, TOV, ROB, TAP, TAP_Rec, FP, FR, PTS_Pintura, PTS_2da_Op, PTS_Contraataque, PlusMinus, EFF, eFG%, TS%`.
  - `shot_chart_zonas.csv`: `ID_Partido, Fecha, Equipo, Jugador, Camiseta, Periodo, Tipo, Subtipo, Anotado, X, Y, ActionNumber, Jugador_Completo, Zona, Dist_M, Puntos_Tiro`.
  - `quintetos.csv`: `Equipo, Quinteto, MIN, PTS_Favor, PTS_Contra, PlusMinus, ORtg, DRtg, NetRtg, DRB%, MIN_Clutch, PM_Clutch`.
  - `tendencias_pbp_equipo.csv`: `Equipo, ATO_Posesiones, ATO_Puntos, ATO_PPP, TOV_Totales, TOV_Pelota_Viva, TOV_Viva%, Clutch_MIN, Clutch_PM, 2P_Asist%, 3P_Asist%`.
  - `tiros_asistidos_jugador.csv`: `Equipo, Jugador, 2P_Conv, 2P_Asist, 2P_Asist%, 3P_Conv, 3P_Asist, 3P_Asist%, Tiros_GT_Excluidos`.
  - `conexiones_asistencias.csv`: `Equipo, Asistente, Anotador, Asistencias, 2PT, 3PT`.
  - `zonas_por_equipo.csv` / `zonas_por_jugador.csv`: `Equipo, [Jugador,] Zona, Intentos, Convertidos, Puntos, Tot_Equipo|Tot_Jugador, Frec_Liga%, FG_Liga%, PPS_Liga, Frec%, FG%, PPS, Dif_FG%_vs_LUB`.

#### D. Fixtures Golden reales (usar directamente en `Vitest` para garantizar paridad con Python)
- **Benchmark LUB real (`zonas_liga_benchmark.csv`, 9.955 tiros):**
  - `Aro / Zona Restringida`: `3198` int, `2013` conv, `4026` pts, `Frec_Liga%=32.1`, `FG_Liga%=62.9`, `PPS_Liga=1.26`
  - `Pintura No Restringida`: `1736` int, `694` conv, `1388` pts, `Frec_Liga%=17.4`, `FG_Liga%=40.0`, `PPS_Liga=0.80`
  - `Media Distancia`: `974` int, `310` conv, `620` pts, `Frec_Liga%=9.8`, `FG_Liga%=31.8`, `PPS_Liga=0.64`
  - `Triple Esquina`: `778` int, `270` conv, `810` pts, `Frec_Liga%=7.8`, `FG_Liga%=34.7`, `PPS_Liga=1.04`
  - `Triple Frontal / 45°`: `3269` int, `1068` conv, `3204` pts, `Frec_Liga%=32.8`, `FG_Liga%=32.7`, `PPS_Liga=0.98`
- **Partido golden real (`ID_Partido=2919661`, `Fecha="19.10"`, `BIGUA 92 - 86 HEBRAICA Y MACABI`):**
  - `BIGUA`: `FGM=32, FGA=73, 3PM=7, FTA=22, RO=15, RD=29, TOV=6` vs `HEBRAICA`: `FGM=33, FGA=77, 3PM=8, FTA=17, RO=17, RD=25, TOV=5` → debe dar `Posesiones_Est = 72.15`, `BIGUA ORtg = 127.51`, `DRtg = 119.20`, `NetRtg = +8.31`, `eFG% = 48.63`, `ORB% = 37.50`.
- **Tiro golden real:** `Tipo="3pt", X=33.240001678467, Y=60.889999389648` → debe clasificar como `Zona = "Triple Frontal / 45°"` con `Dist_M = 7.9`.

---

### 8. Archivos de Configuración, Tests y Criterios de Aceptación

1. Crea `.env.example` (y `.env.local` listo para desarrollo si existe `docs/referencia/datos/salida_fubb`) documentando claramente:
   - `DATA_SOURCE=csv` (o `postgres`)
   - `CSV_DATA_DIR=./docs/referencia/datos/salida_fubb`
   - `DATABASE_URL=postgresql://user:pass@localhost:5432/lub_scouting`
   - `ADMIN_PASSWORD=cambia-esta-clave`
   - `SESSION_SECRET=genera-un-secreto-largo`
   - `FIBA_COMPETITION_ID=48785`
2. Crea un `README.md` claro dentro de `lub-scouting-web` explicando cómo correr en 2 minutos con `DATA_SOURCE=csv` y cómo migrar/sincronizar en `DATA_SOURCE=postgres` (`drizzle-kit push`, `npm run db:seed:csv`, `/admin`).
3. Escribe tests unitarios en `Vitest` (`src/lib/analytics/__tests__/`) usando los **Fixtures Golden reales de la sección 7D** (y testeando el parser JSON directamente contra `docs/referencia/datos/raw_json_muestra/2919661.json` cuando esté presente) cubriendo obligatoriamente:
   - Paridad exacta en partido `2919661` (`Posesiones_Est=72.15`, `ORtg=127.51`, `DRtg=119.20`, `eFG%=48.63`) y agregación ponderada multi-partido.
   - Clasificación exacta de las 5 zonas FIBA en metros reales (incluyendo tiro golden `X=33.24, Y=60.89 → Triple Frontal / 45°, 7.9m`, esquinas izquierda/derecha y plegado `x > 50`).
   - Ordenamiento inverso → ascendente de `data.pbp`, detección de `turnover → steal` (pelota viva), reset de `atoActive` al cambiar de período y `poss = rawPoss / 2`.
   - `sortFechaKey` (`"19.10"` < `"15.12"` < `"05.02"`, y corrección `"19.1"` → mes 10).
   - `buildPlayerLookup` / `resolveFullName` (match por camiseta+apellido `"T. RODRIGUEZ"` → `"Thiago Rodriguez"`, respaldo inicial+apellido).
   - Cálculo de `xFG%`, `xPPS` y `Shot Making` contra el benchmark real de 5 filas.
   - Determinismo y orden de prioridad de los 7 arquetipos tácticos + guarda `PJ < 5`.
   - Polaridad invertida de percentiles (`DRtg` / `TOV%`) y exclusión de *garbage time* (`Q4 |Ventaja| > 20`).
4. **Verificación obligatoria antes de terminar:**
   - Ejecuta `npm test`, `npm run lint` y `npm run build` y corrige cualquier error hasta que los tres pasen en verde.
   - Levanta el servidor local en modo `DATA_SOURCE=csv` (con datos reales o fixture sintético si no está presente `salida_fubb/`), verifica HTTP 200 en `/`, `/equipos/[slug]`, `/matchup`, `/jugadores/[slug]`, `/api/health`, y redirección/protección en `/admin`.
   - Reporta exactamente qué comandos se ejecutaron, qué tests pasaron y las instrucciones para iniciar en desarrollo o desplegar en Vercel + Supabase.
````

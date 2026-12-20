# Analizador Basket — LUB 2026/2027 (FUBB / FIBA LiveStats)

Pipeline completo en Python para extraer, procesar y analizar estadísticas oficiales de la **Liga Uruguaya de Básquetbol (LUB) 2026/2027** directamente desde los feeds JSON públicos de **FIBA LiveStats / Genius Sports** (sin Playwright ni navegadores headless) y generar informes de scouting colectivo, paquetes pre-partido y fichas individuales HTML/SVG listas para imprimir en A4.

- **Repositorio:** [github.com/tallermchector/analizador_basket](https://github.com/tallermchector/analizador_basket)
- **Fuente oficial de datos:** Federación Uruguaya de Basketball (`fubb.org.uy`) · FIBA LiveStats (`fibalivestats.dcd.shared.geniussports.com`)
- **Principio de integridad:** 100% datos reales verificados (sin estimaciones biográficas ni valores inventados).

---

## Arquitectura del pipeline (5 etapas)

```text
partidos_lub_26_27.csv
        │
        ▼
[01] 01_descargar_base.py      ──► salida_fubb/raw_json/{id}.json (caché reanudable)
        │                          partidos.csv · equipos_por_partido.csv · boxscore_jugadores.csv
        │                          shot_chart.csv · pbp.csv · lub_26_27_completo.xlsx
        ▼
[02] 02_analitica_pbp.py       ──► quintetos.csv (sin garbage time) · conexiones_asistencias.csv
        │                          tendencias_pbp_equipo.csv (ATO, Pelota Viva, Clutch)
        │                          tiros_asistidos_jugador.csv
        ▼
[03] 03_zonificacion_tiros.py  ──► shot_chart_zonas.csv (5 zonas FIBA) · zonas_liga_benchmark.csv
        │                          zonas_por_equipo.csv · zonas_por_jugador.csv
        ▼
[04] 04_reporte_scouting.py    ──► reportes_scouting/scouting_equipo_<club>.html (SVG + Four Factors)
        │
        ▼
[05] generar_ficha_jugador.py  ──► reportes_scouting/jugadores/ficha_<club>_<jugador>.html
        │
        ▼
[Orquestador] 05_ejecutar_pipeline.py ──► index_scouting_<equipo>_vs_<rival>.html / paquete post-partido
```

Todas las utilidades compartidas (parseo de minutos, orden cronológico `Oct → Jun`, resolución en 3 niveles de nombres abreviados, sanciones administrativas FUBB y geometría SVG de media cancha FIBA `15m × 14m`) están centralizadas en [`lub_utils.py`](./lub_utils.py).

---

## Estructura del repositorio

```text
analizador_basket/
├── 01_descargar_base.py            # Descarga JSON directo de FIBA LiveStats y genera CSVs base + Excel
├── 02_analitica_pbp.py             # Quintetos (sin GT), Clutch, ATO, pérdidas pelota viva y duplas
├── 03_zonificacion_tiros.py        # Clasificación espacial en 5 zonas FIBA y benchmarks LUB
├── 04_reporte_scouting.py          # Fichas colectivas HTML/SVG con claves tácticas automáticas
├── 05_ejecutar_pipeline.py         # Orquestador maestro (pre-partido, liga completa, post-partido)
├── generar_ficha_jugador.py        # Fichas individuales estilo Basketmática (Per-40, FODA, similares)
├── lub_utils.py                    # Helpers compartidos, sanciones FUBB y constructores SVG FIBA
├── partidos_lub_26_27.csv          # Maestro de partidos del torneo (IDs, fechas, sedes, estados)
├── salida_fubb/                    # 13 CSVs procesados listos para análisis o consumo web (raw_json/ ignorado en git)
├── reportes_scouting/              # Reportes HTML autocontenidos (equipos, matchup y jugadores/)
├── .agents/skills/                 # Skill IA autodescubierta por Antigravity (fubb-lub-analytics)
├── skills/fubb-lub-analytics/      # Espejo sincronizado de la skill de analítica y diseño Editorial Pro
├── docs/                           # Kit portable (~6.2 MB) para copiar en un nuevo proyecto Next.js
│   ├── README.md                   # Guía rápida para generar la app web desde docs/
│   ├── prompts_nextjs_app.md       # Mega-Prompt maestro para crear la aplicación web en Next.js App Router
│   ├── esquema_y_muestras_reales.md # Esquemas literales de los 13 CSVs, JSON FIBA LiveStats y fixtures golden
│   └── referencia/                 # Copias autocontenidas: scripts/, skill/ y datos/ (13 CSVs + JSON 2919661)
├── otro_proyecto/                  # Archivo histórico/legado de la primera versión de 1 script
├── requirements.txt                # Dependencias Python mínimas
└── .gitignore                      # Ignora caché pesada (raw_json/, *.xlsx, __pycache__/)
```

---

## Instalación rápida

Requisitos: **Python 3.11+** (probado en Windows con Python 3.15).

```bash
git clone https://github.com/tallermchector/analizador_basket.git
cd analizador_basket

python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

---

## Uso del pipeline

### 1. Orquestador maestro (`05_ejecutar_pipeline.py`)

```bash
# Actualizar liga y generar paquete pre-partido completo (autoscouting + rival + fichas individuales enlazadas)
python 05_ejecutar_pipeline.py --equipo "GOES" --rival "PEÑAROL" --con-jugadores

# Regenerar analítica y reportes HTML usando los CSV ya generados (saltea descarga)
python 05_ejecutar_pipeline.py --skip-download --equipo "GOES" --rival "PEÑAROL" --con-jugadores

# Reprocesar toda la liga 100% offline usando el caché local salida_fubb/raw_json/
python 05_ejecutar_pipeline.py --only-local --equipo "TODOS"

# Generar paquete post-partido para un ID_Partido puntual (destaca tiros del partido sobre la temporada)
python 05_ejecutar_pipeline.py --skip-download --partido 2919705
```

### 2. Ejecución de módulos individuales

```bash
# Paso 1: descarga incremental (omite descarga de JSON ya cacheados; usar --no-excel si no se necesita .xlsx)
python 01_descargar_base.py --csv partidos_lub_26_27.csv --out salida_fubb

# Paso 2: analítica de Play-by-Play (quintetos, clutch, ATO, duplas, tiros asistidos)
python 02_analitica_pbp.py --dir salida_fubb --min-min-quinteto 3.0

# Paso 3: zonificación de tiros en 5 zonas FIBA y benchmarks de liga
python 03_zonificacion_tiros.py --dir salida_fubb

# Paso 4: ficha colectiva de un equipo o de todos
python 04_reporte_scouting.py --dir salida_fubb --out reportes_scouting --equipo "TODOS"

# Paso 5: fichas individuales por jugador, equipo o partido
python generar_ficha_jugador.py --dir salida_fubb --jugador "Ja'heim Hudson"
python generar_ficha_jugador.py --dir salida_fubb --equipo "GOES" --out reportes_scouting/jugadores
python generar_ficha_jugador.py --dir salida_fubb --partido 2919705 --out reportes_scouting/partido_2919705
```

---

## Endpoints y dataset generado (`salida_fubb/`)

### Endpoints directos de FIBA LiveStats

| Fuente | URL |
| :--- | :--- |
| **JSON de partido completo** | `https://fibalivestats.dcd.shared.geniussports.com/data/{ID_Partido}/data.json` |
| **Feed de competición LUB** | `https://fibalivestats.dcd.shared.geniussports.com/data/competition/48785.json` |
| **Vista web del partido** | `https://www.fubb.org.uy/partido/{ID_Partido}` |

### Tablas CSV verificadas (corte actual: 71 partidos finalizados · 12 equipos)

| Paso | Archivo en `salida_fubb/` | Filas actuales | Contenido principal |
| :---: | :--- | :---: | :--- |
| `01` | `partidos.csv` | 71 | Metadatos, parciales Q1–Q4/OT, DTs, cambios de liderazgo, empates, terna arbitral y URL |
| `01` | `equipos_por_partido.csv` | 142 | Boxscore colectivo, puntos pintura/pérdida/2da op./contraataque/banco, Four Factors, `ORtg`, `DRtg`, `Posesiones_Est` |
| `01` | `boxscore_jugadores.csv` | 1.700 | Boxscore individual por partido (`Camiseta`, `Posicion`, `Titular`, `MIN`, `FGM/FGA`, `3PM/3PA`, `FTM/FTA`, `REB`, `AST`, `TOV`, `PlusMinus`, `EFF`, `eFG%`, `TS%`) |
| `01` | `shot_chart.csv` | 9.955 | Coordenadas normalizadas `(X, Y)` en `0..100`, `Tipo`, `Subtipo`, `Anotado` y `ActionNumber` |
| `01` | `pbp.csv` | 40.179 | Play-by-play completo acción por acción (`Periodo`, `Reloj`, marcador, `Ventaja`, `Accion`, `Subtipo`, `Exito`, `Qualifiers`) |
| `02` | `quintetos.csv` | 461 | Stints de 5 jugadores (sin *garbage time* por defecto): `MIN`, `Poss_Est`, `ORtg`, `DRtg`, `NetRtg`, `DRB%` y `Clutch` |
| `02` | `conexiones_asistencias.csv` | 804 | Duplas `Asistente → Anotador` desglosadas en `2PT` y `3PT` |
| `02` | `tendencias_pbp_equipo.csv` | 12 | `ATO_PPP` (tras tiempo muerto), `%` pérdidas de pelota viva, rendimiento en `Clutch` y `%` tiros asistidos `2P`/`3P` |
| `02` | `tiros_asistidos_jugador.csv` | 170 | Splits de tiros `2P`/`3P` asistidos vs. creados solos por jugador (excluyendo *garbage time*) |
| `03` | `shot_chart_zonas.csv` | 9.955 | `shot_chart.csv` enriquecido con `Jugador_Completo`, `Zona`, `Dist_M` y `Puntos_Tiro` |
| `03` | `zonas_liga_benchmark.csv` | 5 | Benchmark LUB (`Frec_Liga%`, `FG_Liga%`, `PPS_Liga`) por cada una de las 5 zonas FIBA |
| `03` | `zonas_por_equipo.csv` | 60 | Perfil ofensivo de cada equipo por zona FIBA vs. promedio LUB (`Dif_FG%_vs_LUB`, `PPS`) |
| `03` | `zonas_por_jugador.csv` | 716 | Perfil ofensivo individual por zona FIBA vs. promedio LUB |

*(Además, el Paso 01 exporta localmente `lub_26_27_completo.xlsx` y guarda `raw_json/{ID_Partido}.json`, ambos excluidos de Git en `.gitignore` para mantener el repositorio liviano.)*

---

## Metodología analítica y notas importantes

### Fórmulas estándar FIBA / Dean Oliver

- **Posesiones estimadas (Oliver):**
  $$\text{Poss}_{\text{equipo}} = \text{FGA} + 0.44 \cdot \text{FTA} - 1.07 \cdot \left(\frac{\text{ORB}}{\text{ORB} + \text{DRB}_{\text{rival}}}\right) \cdot (\text{FGA} - \text{FGM}) + \text{TOV}$$
  $$\text{Posesiones\_Est} = 0.5 \cdot (\text{Poss}_{\text{local}} + \text{Poss}_{\text{visita}})$$
- **Four Factors y ratings:**
  - `eFG% = (FGM + 0.5 * 3PM) / FGA * 100`
  - `TS% = PTS / (2 * (FGA + 0.44 * FTA)) * 100`
  - `ORtg = PTS / Posesiones_Est * 100` · `DRtg = PTS_rival / Posesiones_Est * 100` · `NetRtg = ORtg - DRtg`
  - `TOV% = TOV / (FGA + 0.44 * FTA + TOV) * 100`
  - `ORB% = ORB / (ORB + DRB_rival) * 100` · `DRB% = DRB / (DRB + ORB_rival) * 100` · `FTr = FTA / FGA * 100`

### 5 Zonas FIBA oficiales (`14m × 15m`, aro a `1.575m`)
1. **Aro / Zona Restringida** (`dist <= 1.45 m`)
2. **Pintura No Restringida** (`xm <= 5.8 m`, `5.05 m <= ym <= 9.95 m`)
3. **Media Distancia** (resto de tiros de 2 puntos)
4. **Triple Esquina** (`3pt` con `xm <= 3.1 m` y `ym <= 1.5 m` o `ym >= 13.5 m`)
5. **Triple Frontal / 45°** (resto de triples)

### Guardas críticas de datos
- **Filtro de *garbage time*:** se excluyen jugadas de `Q4` con `|Ventaja| > 20` en quintetos y splits asistidos/creados.
- **Clutch:** `Periodo >= 4`, `Reloj <= 05:00` y `|Ventaja| <= 5`.
- **Resolución de nombres:** `shot_chart.csv` y `pbp.csv` usan formato abreviado (`J. HUDSON`), mientras `boxscore_jugadores.csv` usa nombre completo (`Ja'heim Hudson`); `lub_utils.py` resuelve siempre por `(Equipo, Camiseta, Apellido)` con respaldo `(Equipo, Inicial, Apellido)`.
- **Fechas `"DD.MM"`:** leer siempre con `dtype={"Fecha": str}` para evitar que `"19.10"` se convierta en el decimal `19.1`, y ordenar con `sort_fecha_key()` (temporada hemisferio sur `Oct → Jun`).
- **Sanciones administrativas FUBB (`SANCIONES_LUB_26_27`):** los cálculos deportivos no contemplan quitas del tribunal (`AGUADA: -2`, `LARRAÑAGA: -3`); los reportes lo aclaran explícitamente.

---

## Skills de IA y evolución a aplicación web Next.js

- **Skill de proyecto [`fubb-lub-analytics`](./.agents/skills/fubb-lub-analytics/SKILL.md)** (espejada en [`skills/fubb-lub-analytics/`](./skills/fubb-lub-analytics/SKILL.md)): documenta el pipeline canónico, las **5 capas de analítica avanzada** ([`analitica_avanzada.md`](./.agents/skills/fubb-lub-analytics/references/analitica_avanzada.md): defensa por zonas + matchup A vs B, On/Off sin garbage time, `xFG%`/`Shot Making`, splits contextuales y arquetipos tácticos deterministas) y el **Sistema de Diseño Editorial Pro** ([`design_system.md`](./.agents/skills/fubb-lub-analytics/references/design_system.md)).
- **Aplicación Web en Next.js (App Router):** el Mega-Prompt completo en lenguaje natural para construir la plataforma web independiente (Next.js App Router + PostgreSQL/Supabase + sincronización FIBA LiveStats + adaptador rápido CSV/JSON `salida_fubb/` + diseño Editorial Pro + panel admin) está en [`docs/prompts_nextjs_app.md`](./docs/prompts_nextjs_app.md).

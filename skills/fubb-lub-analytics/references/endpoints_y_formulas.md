# Endpoints, Esquemas de CSV y Fórmulas Base FIBA / LUB

Referencia técnica canónica de fuentes de datos, tablas generadas por el pipeline `01`–`03` y fórmulas base.

## 1. Endpoints directos FUBB / FIBA LiveStats (sin Playwright)

Las páginas `https://www.fubb.org.uy/partido/{ID_Partido}` consumen feeds JSON abiertos de Genius Sports / FIBA LiveStats:

- **Partido completo:** `https://fibalivestats.dcd.shared.geniussports.com/data/{ID_Partido}/data.json`
- **Competición LUB:** `https://fibalivestats.dcd.shared.geniussports.com/data/competition/{COMPETITION_ID}.json` (ej. `48785` para LUB)
- **Vistas web de referencia:** `/calendario`, `/posiciones`, `/estadisticas/lideres`, `/estadisticas/jugadores`, `/estadisticas/clubes`

Headers recomendados (`urllib.request`):
- `User-Agent`: navegador estándar
- `Accept`: `application/json`
- `Referer`: `https://www.fubb.org.uy/`

## 2. Esquemas de CSV generados por el pipeline (`salida_fubb/`)

### Paso 01 (`01_descargar_base.py`) — Tablas base
1. `partidos.csv`: `ID_Partido`, `Fecha` (`str` `"DD.MM"`), `Fase`, `Sede`, `Local`, `Cod_Local`, `PTS_Local`, `Visitante`, `Cod_Visitante`, `PTS_Visitante`, `DT_Local`, `DT_Visitante`, `Q1_Local`..`Q4_Visita`, `OT_Local`, `OT_Visita`, `En_OT`, `Cambios_Liderazgo`, `Empates`, `Arbitro_1`..`3`, `URL_Partido`.
2. `equipos_por_partido.csv`: boxscore colectivo, `PTS_Pintura`, `PTS_Tras_Perdida`, `PTS_2da_Oportunidad`, `PTS_Contraataque`, `PTS_Banco`, `Max_Ventaja`, `Max_Racha`, `Min_Ganando`, `Posesiones_Est`, `eFG%`, `TS%`, `ORtg`, `DRtg`, `EFF`.
3. `boxscore_jugadores.csv`: `ID_Partido`, `Fecha`, `Equipo`, `Jugador` (nombre completo), `Camiseta`, `Posicion`, `Titular`, `MIN`, tiros (`FGM/FGA`, `2PM/2PA`, `3PM/3PA`, `FTM/FTA`), rebotes (`RO/RD/REB`), `AST`, `TOV`, `ROB`, `TAP`, `FP`, `FR`, `PlusMinus`, `EFF`, `eFG%`, `TS%`.
4. `shot_chart.csv`: `ID_Partido`, `Fecha`, `Equipo`, `Jugador` (abreviado, ej. `J. HUDSON`), `Camiseta`, `Periodo`, `Tipo` (`2pt`/`3pt`), `Subtipo`, `Anotado` (`1`/`0`), `X`, `Y` (normalizadas `0..100`), `ActionNumber`.
5. `pbp.csv`: `ID_Partido`, `Periodo`, `Reloj` (`MM:SS`), `Score_Local`, `Score_Visita`, `Ventaja`, `Equipo`, `Jugador` (abreviado), `Camiseta`, `Accion`, `Subtipo`, `Exito`, `Qualifiers`, `ActionNumber`.

### Paso 02 (`02_analitica_pbp.py`) — Analítica de Play-by-Play
6. `quintetos.csv`: stints de 5 jugadores (sin garbage time por defecto), `Equipo`, `Quinteto`, `MIN`, `Poss_Est`, `ORtg`, `DRtg`, `NetRtg`, `DRB%`, `MIN_Clutch`, `PM_Clutch`.
7. `conexiones_asistencias.csv`: duplas `Equipo`, `Asistente`, `Anotador`, `Asistencias`, `2PT`, `3PT`.
8. `tendencias_pbp_equipo.csv`: `Equipo`, `ATO_Posesiones`, `ATO_Puntos`, `ATO_PPP`, `TOV_Totales`, `TOV_Pelota_Viva`, `TOV_Viva%`, `Clutch_MIN`, `Clutch_PM`, `2P_Asist%`, `3P_Asist%`.
9. `tiros_asistidos_jugador.csv`: `Equipo`, `Jugador`, `2P_Conv`, `2P_Asist`, `3P_Conv`, `3P_Asist`, `Tiros_GT_Excluidos` (sin garbage time).

### Paso 03 (`03_zonificacion_tiros.py`) — Zonificación espacial FIBA
10. `shot_chart_zonas.csv`: `shot_chart.csv` enriquecido con `Jugador_Completo`, `Zona`, `Dist_M`, `Puntos_Tiro`.
11. `zonas_liga_benchmark.csv`: `Zona`, `Intentos`, `Convertidos`, `Puntos`, `Frec_Liga%`, `FG_Liga%`, `PPS_Liga`.
12. `zonas_por_equipo.csv`: perfil ofensivo por `Equipo` y `Zona` (`Intentos`, `Convertidos`, `Frec%`, `FG%`, `PPS`, `Dif_FG%_vs_LUB`, benchmarks de liga).
13. `zonas_por_jugador.csv`: perfil ofensivo por `Equipo`, `Jugador` y `Zona` vs benchmark LUB.

## 3. Geometría canónica de las 5 zonas FIBA (`03_zonificacion_tiros.py` / `lub_utils.py`)

Cancha FIBA oficial: **28m × 15m** (media cancha **14m largo × 15m ancho**; aro a `1.575m` de la línea de fondo y `7.5m` del lateral).

Transformación desde coordenadas `(X, Y)` en `0..100`:
- Plegar a una única media cancha ofensiva: si `X > 50`, `xf = 100 - X` y `yf = 100 - Y`; si no, `xf = X`, `yf = Y`.
- Convertir a metros reales: `xm = (xf / 50) * 14.0`, `ym = (yf / 100) * 15.0`.
- Distancia al aro: `dist = hypot(xm - 1.575, ym - 7.5)`.

Clasificación determinista (en orden estricto):
1. Si `Tipo == "3pt"` o `dist >= 6.65`:
   - `xm <= 3.1` y (`ym <= 1.5` o `ym >= 13.5`) → **`Triple Esquina`**
   - Resto de triples → **`Triple Frontal / 45°`**
2. Si `dist <= 1.45` → **`Aro / Zona Restringida`**
3. Si `xm <= 5.8` y `5.05 <= ym <= 9.95` → **`Pintura No Restringida`**
4. Resto de tiros de 2 → **`Media Distancia`**

## 4. Fórmulas estándar FIBA / Dean Oliver

- **Posesiones estimadas (Oliver):**
  $$\text{Poss}_{\text{team}} = \text{FGA} + 0.44 \cdot \text{FTA} - 1.07 \cdot \frac{\text{ORB}}{\text{ORB} + \text{DRB}_{\text{opp}}} \cdot (\text{FGA} - \text{FGM}) + \text{TOV}$$
  $$\text{Posesiones\_Est} = 0.5 \cdot (\text{Poss}_{\text{local}} + \text{Poss}_{\text{visita}})$$
- **Four Factors y eficiencia:**
  - `eFG% = (FGM + 0.5 * 3PM) / FGA * 100`
  - `TS% = PTS / (2 * (FGA + 0.44 * FTA)) * 100`
  - `ORtg = PTS / Posesiones_Est * 100`, `DRtg = PTS_rival / Posesiones_Est * 100`, `NetRtg = ORtg - DRtg`
  - `TOV% = TOV / (FGA + 0.44 * FTA + TOV) * 100`
  - `ORB% = ORB / (ORB + DRB_opp) * 100`, `DRB% = DRB / (DRB + ORB_opp) * 100`
  - `FTr = FTA / FGA * 100`, `3PAr = 3PA / FGA * 100`
- **Eficiencia por tipo de tiro y valoración:**
  - `PPT = PTS / FGA`, `PP2P = (2PM * 2) / 2PA`, `PP3P = (3PM * 3) / 3PA`, `PPFT = FTM / FTA`
  - `EFF = (PTS + REB + AST + ROB + TAP) - ((FGA - FGM) + (FTA - FTM) + TOV)`
- **Filtros PBP canónicos:**
  - **Garbage time:** `Periodo == 4` y `abs(Ventaja) > 20` (excluido por defecto en quintetos, On/Off y splits de asistencia).
  - **Clutch:** `Periodo >= 4`, `Reloj <= 05:00` (`sec <= 300.0`) y `abs(Ventaja) <= 5`.
  - **Tiro asistido:** fila inmediatamente posterior en `pbp.csv` ordenado por `(ID_Partido, ActionNumber)` tiene `Accion == "assist"` del mismo `Equipo`.

## 5. Reglas administrativas y de calendario LUB 26/27 (`lub_utils.py`)

- **Quitas administrativas documentadas (`SANCIONES_LUB_26_27`):** `AGUADA: -2`, `LARRAÑAGA: -3`. Toda tabla de posiciones deportiva debe aclarar explícitamente esta nota.
- **Ordenamiento cronológico (`sort_fecha_key`):** temporada de hemisferio sur (`Oct -> Jun`). Los meses `01..07` suman `+12` para quedar posteriores a `12`. Si un CSV fue corrompido por Excel (`"19.1"` con 1 solo dígito tras el punto), se interpreta como mes `10` (`"19.10"`).
- **Resolución de nombres abreviados (`build_player_lookup`):** prioridad en 3 niveles: `(Equipo, Camiseta_int, Apellido)` → `(Equipo, INI:Inicial, Apellido)` → `(Equipo, -1, Apellido)`.

# Esquema Real, Muestras de Datos y Mapeos Canónicos (LUB 26/27)

Anexo técnico generado a partir de los archivos reales actuales de [`tallermchector/analizador_basket`](https://github.com/tallermchector/analizador_basket) (`salida_fubb/`, `raw_json/`, `01_descargar_base.py`, `02_analitica_pbp.py`, `03_zonificacion_tiros.py` y `lub_utils.py`).

Está diseñado para adjuntarse o consultarse junto a [`docs/prompts_nextjs_app.md`](./prompts_nextjs_app.md) al construir la aplicación web en Next.js App Router, eliminando cualquier ambigüedad sobre nombres de columnas, campos JSON de FIBA LiveStats, valores reales de Play-by-Play o fixtures de prueba.

---

## 1. Equipos LUB 2026/2027 y volúmenes reales verificados

Corte actual verificado en `salida_fubb/` (**71 partidos finalizados**, 3 programados en `partidos_lub_26_27.csv`):

- **12 equipos exactos (strings canónicos en CSV/JSON):**
  `AGUADA`, `ATENAS`, `BIGUA`, `D SPORTING`, `GOES`, `HEBRAICA Y MACABI`, `LARRAÑAGA`, `MALVIN`, `NACIONAL`, `PEÑAROL`, `UNION ATLETICA`, `URUNDAY UNIVERSITARIO`.
- **Sanciones administrativas documentadas (`SANCIONES_LUB_26_27` en `lub_utils.py`):**
  `AGUADA: -2`, `LARRAÑAGA: -3`.
- **Archivo maestro `partidos_lub_26_27.csv` (encabezado + 2 filas reales):**
  ```csv
  Fecha,Fase,ID_Partido,Local,Visitante,Resultado_o_Hora,Estado,Sede,URL_Partido
  19.10,Clasificatorio LUB 26/27,2919661,BIGUA,HEBRAICA Y MACABI,92:86,Finalizado,Bigua,https://www.fubb.org.uy/partido/2919661
  19.10,Clasificatorio LUB 26/27,2919657,D SPORTING,GOES,83:64,Finalizado,Welcome,https://www.fubb.org.uy/partido/2919657
  ```

---

## 2. Estructura real de `data.json` (FIBA LiveStats / Genius Sports)

Verificada directamente sobre `salida_fubb/raw_json/2919647.json` (`LARRAÑAGA 78 - 94 UNION ATLETICA`).

### Claves de nivel superior
`clock`, `period`, `periodLength`, `periodType`, `inOT`, `tm`, `pbp`, `leaddata`, `disableMatch`, `attendance`, `periodsMax`, `periodLengthREGULAR`, `periodLengthOVERTIME`, `timeline`, `scorers`, `totalTimeAdded`, `totallds`, `officials`, `othermatches`.

### Gotchas reales del payload JSON (críticos para el parser TypeScript)
1. **`data.pbp` llega en orden cronológico INVERSO** (`actionNumber: 839, 838, 836...` desde `Q4 00:00` hacia atrás). **Obligatorio** ordenar por `actionNumber` ascendente antes de reconstruir quintetos, ATO o `next_action === "assist"`.
2. **`s1` y `s2` en `pbp` son strings** (`"78"`, `"94"`), mientras `lead` es número (`-16`) y `tno` es `0` (evento de reloj/juego), `1` (local `tm["1"]`) o `2` (visitante `tm["2"]`).
3. **En `tm["1"].shot` y `tm["2"].shot`, el resultado acierto/fallo es la clave `"r"` (`1` o `0`)**, el período es `"per"`, las coordenadas normalizadas `0..100` son `"x"` y `"y"`, el tipo es `"actionType"` (`"2pt"` / `"3pt"`), y el jugador viene abreviado en `"player"` (`"D. MOORE"`).
4. **Activos visuales disponibles solo en JSON (no en los CSV):** `tm["1"]` incluye `logo`, `logoT`, `logoS`; cada jugador en `tm["1"].pl` incluye `photoT`, `photoS`. Si la app corre en modo `DATA_SOURCE=csv` o el campo viene vacío, omitir fotos/escudos limpiamente sin romper layout.
5. **Wrappers opcionales:** `load_game_data` en `01_descargar_base.py` soporta tanto JSON directo (`"tm" in payload`) como wrappers `{ api_responses: [{ url: "...data.json", data: { tm: ... } }] }`.

### Muestras reales truncadas de `2919647.json`

**Equipo (`tm["1"]` — claves principales usadas por `01_descargar_base.py`):**
```json
{
  "name": "LARRAÑAGA",
  "code": "LAR",
  "coach": "...",
  "score": 78,
  "p1_score": 20, "p2_score": 18, "p3_score": 22, "p4_score": 18,
  "tot_sFieldGoalsMade": 28, "tot_sFieldGoalsAttempted": 65,
  "tot_sTwoPointersMade": 18, "tot_sTwoPointersAttempted": 38,
  "tot_sThreePointersMade": 10, "tot_sThreePointersAttempted": 27,
  "tot_sFreeThrowsMade": 12, "tot_sFreeThrowsAttempted": 16,
  "tot_sReboundsOffensive": 10, "tot_sReboundsDefensive": 24, "tot_sReboundsTotal": 34, "tot_sReboundsTeam": 3,
  "tot_sAssists": 16, "tot_sTurnovers": 14, "tot_sSteals": 6, "tot_sBlocks": 2,
  "tot_sFoulsPersonal": 19, "tot_sFoulsOn": 17,
  "tot_sPointsInThePaint": 30, "tot_sPointsFromTurnovers": 14,
  "tot_sPointsSecondChance": 9, "tot_sPointsFastBreak": 11, "tot_sBenchPoints": 21,
  "tot_sBiggestLead": 7, "tot_sBiggestScoringRun": 8, "tot_sTimeLeading": 9.4,
  "tot_sLeadChanges": 5, "tot_sTimesScoresLevel": 4, "tot_eff_1": 81
}
```

**Jugador (`tm["1"].pl["<id>"]`):**
```json
{
  "firstName": "Joaquin",
  "familyName": "Osimani",
  "name": "J. Osimani",
  "shirtNumber": "0",
  "playingPosition": "PG",
  "starter": 1,
  "sMinutes": "28:34",
  "sPoints": 11,
  "sFieldGoalsMade": 4,
  "sFieldGoalsAttempted": 12,
  "sThreePointersMade": 3,
  "sThreePointersAttempted": 5,
  "sFreeThrowsMade": 0,
  "sFreeThrowsAttempted": 0,
  "sReboundsOffensive": 1,
  "sReboundsDefensive": 1,
  "sAssists": 5,
  "sTurnovers": 3,
  "sSteals": 1,
  "sBlocks": 0,
  "sPlusMinusPoints": -12
}
```

**Tiro (`tm["1"].shot[0]`):**
```json
{
  "r": 1,
  "x": 8.8900003433228,
  "y": 60.470001220703,
  "p": 12,
  "pno": 12,
  "tno": 1,
  "per": 1,
  "perType": "REGULAR",
  "actionType": "2pt",
  "actionNumber": 7,
  "previousAction": "",
  "subType": "layup",
  "player": "D. MOORE",
  "shirtNumber": "1"
}
```

**Evento Play-by-Play (`pbp[2]`):**
```json
{
  "gt": "00:01",
  "clock": "00:01:00",
  "s1": "78",
  "s2": "94",
  "lead": -16,
  "tno": 2,
  "period": 4,
  "periodType": "REGULAR",
  "pno": 2,
  "player": "M. ZUBIAURRE",
  "success": 1,
  "actionType": "2pt",
  "actionNumber": 836,
  "previousAction": "",
  "qualifier": ["2ndchance", "pointsinthepaint"],
  "subType": "fadeaway",
  "scoring": 1,
  "shirtNumber": "13",
  "firstName": "Mauro",
  "familyName": "Zubiaurre"
}
```

**Árbitros (`officials`):** `referee1.name`, `referee2.name`, `referee3.name` (ej. `"Gonzalo Salgueiro"`, `"Martin Fernandez"`, `"Cristian Barreiro"`).

---

## 3. Valores reales de `pbp.csv` y máquina de estados de `02_analitica_pbp.py`

### Enum real de `Accion` y `Subtipo` en los 40.179 eventos LUB 26/27
- **`Accion` (16 valores exactos):**
  `2pt`, `3pt`, `assist`, `block`, `foul`, `foulon`, `freethrow`, `game`, `headcoachchallenge`, `jumpball`, `period`, `rebound`, `steal`, `substitution`, `timeout`, `turnover`.
- **`Subtipo` relevantes por acción:**
  - `substitution`: `in`, `out`
  - `timeout`: `full`, `officials`
  - `rebound`: `defensive`, `offensive`
  - `freethrow`: `1of1`, `1of2`, `1of3`, `2of2`, `2of3`, `3of3`
  - `turnover`: `24sec`, `5sec`, `8sec`, `backcourt`, `badpass`, `ballhandling`, `doubledribble`, `offensive`, `other`, `outofbounds`, `travel`
  - `2pt`: `alleyoop`, `alleyoopdunk`, `drivinglayup`, `dunk`, `eurostep`, `fadeaway`, `floatingjumpshot`, `hookshot`, `jumpshot`, `layup`, `pullupjumpshot`, `reverselayup`, `stepbackjumpshot`, `tipindunk`, `tipinlayup`
  - `3pt`: `fadeaway`, `floatingjumpshot`, `jumpshot`, `pullupjumpshot`, `stepbackjumpshot`, `turnaroundjumpshot`

### Reglas exactas portadas desde `02_analitica_pbp.py` (para paridad 1:1 en TypeScript)
1. **Inicialización por partido:** ordenar `pbp` por `(ID_Partido, ActionNumber)` ascendente. Iniciar `onCourt[local]` y `onCourt[visit]` con los jugadores donde `Titular === 1` en `boxscore_jugadores`.
2. **Cambio de período:** si `period !== prevPeriod`, reiniciar `prevSec = period > 4 ? 300.0 : 600.0` y **reiniciar `atoActive = { local: false, visit: false }`** para no contaminar el período siguiente.
3. **Banderas temporales:**
   - `isClutch = period >= 4 && sec <= 300 && Math.abs(lead) <= 5`
   - `isGarbageTime = period === 4 && Math.abs(lead) > 20`
   - `dt = Math.max(0, prevSec - sec)` (acumula tiempo al quinteto solo si `onCourt[team].size === 5` y no es garbage time).
4. **Sustituciones:** cuando `Accion === "substitution"`, resolver nombre completo con `resolveFullName` y aplicar `Subtipo === "out"` (`delete`) o `Subtipo === "in"` (`add`).
5. **ATO (After Time Out):** cuando `Accion === "timeout"` de un equipo `tm`, marcar `atoActive[tm] = true`. Al producirse el siguiente `endPoss` del equipo `tm`, sumar `+1` a `ATO_Posesiones`, sumar `ptsScored` a `ATO_Puntos` y poner `atoActive[tm] = false`.
6. **Pérdida de pelota viva:** cuando `Accion === "turnover"`, sumar `+1` a `TOV_Totales`; si `evs[i + 1]?.Accion === "steal"`, sumar `+1` a `TOV_Pelota_Viva`.
7. **Fin de posesión (`endPoss`) y posesiones de quinteto:**
   - `endPoss = (Accion === "2pt" || Accion === "3pt" || Accion === "turnover" || (Accion === "freethrow" && /(1of1|2of2|3of3)/.test(Subtipo)))`.
   - En cada `endPoss` se suma `+1` a `Poss_Est` de ambos quintetos en cancha; al exportar, dividir entre 2 (`poss = Math.max(1.0, rawPoss / 2.0)`).
8. **Tiro asistido vs. creado solo:** en `2pt`/`3pt` convertidos (`Exito === 1`) fuera de garbage time, es asistido si `evs[i + 1]?.Accion === "assist" && evs[i + 1]?.Equipo === tm`. En ese caso sumar a la dupla `(tm, passer, scorer)` en `conexiones_asistencias`.

---

## 4. Esquemas exactos de los 13 CSVs en `salida_fubb/`

| Archivo | Cols | Columnas exactas (orden literal) |
| :--- | :---: | :--- |
| `partidos.csv` | 29 | `ID_Partido, Fecha, Fase, Sede, Local, Cod_Local, PTS_Local, Visitante, Cod_Visitante, PTS_Visitante, DT_Local, DT_Visitante, Q1_Local, Q1_Visita, Q2_Local, Q2_Visita, Q3_Local, Q3_Visita, Q4_Local, Q4_Visita, OT_Local, OT_Visita, En_OT, Cambios_Liderazgo, Empates, Arbitro_1, Arbitro_2, Arbitro_3, URL_Partido` |
| `equipos_por_partido.csv` | 53 | `ID_Partido, Fecha, Condicion, Equipo, Codigo, Rival, Gano, PTS, PTS_Rival, Dif, FGM, FGA, TC%, 2PM, 2PA, 2P%, 3PM, 3PA, 3P%, FTM, FTA, TL%, RO, RD, REB_Tot, REB_Equipo, AST, TOV, ROB, TAP, FP, FR, PTS_Pintura, PTS_Tras_Perdida, PTS_2da_Oportunidad, PTS_Contraataque, PTS_Banco, Max_Ventaja, Max_Racha, Min_Ganando, Posesiones_Est, eFG%, TS%, TOV%, ORB%, DRB%, FTr, 3PAr, AST%, ORtg, DRtg, NetRtg, EFF` |
| `boxscore_jugadores.csv` | 40 | `ID_Partido, Fecha, Equipo, Rival, Condicion, Jugador, Camiseta, Posicion, Titular, MIN, PTS, FGM, FGA, TC%, 2PM, 2PA, 2P%, 3PM, 3PA, 3P%, FTM, FTA, TL%, RO, RD, REB, AST, TOV, ROB, TAP, TAP_Rec, FP, FR, PTS_Pintura, PTS_2da_Op, PTS_Contraataque, PlusMinus, EFF, eFG%, TS%` |
| `shot_chart.csv` | 12 | `ID_Partido, Fecha, Equipo, Jugador, Camiseta, Periodo, Tipo, Subtipo, Anotado, X, Y, ActionNumber` |
| `pbp.csv` | 14 | `ID_Partido, Periodo, Reloj, Score_Local, Score_Visita, Ventaja, Equipo, Jugador, Camiseta, Accion, Subtipo, Exito, Qualifiers, ActionNumber` |
| `quintetos.csv` | 12 | `Equipo, Quinteto, MIN, PTS_Favor, PTS_Contra, PlusMinus, ORtg, DRtg, NetRtg, DRB%, MIN_Clutch, PM_Clutch` |
| `conexiones_asistencias.csv` | 6 | `Equipo, Asistente, Anotador, Asistencias, 2PT, 3PT` |
| `tendencias_pbp_equipo.csv` | 11 | `Equipo, ATO_Posesiones, ATO_Puntos, ATO_PPP, TOV_Totales, TOV_Pelota_Viva, TOV_Viva%, Clutch_MIN, Clutch_PM, 2P_Asist%, 3P_Asist%` |
| `tiros_asistidos_jugador.csv` | 9 | `Equipo, Jugador, 2P_Conv, 2P_Asist, 2P_Asist%, 3P_Conv, 3P_Asist, 3P_Asist%, Tiros_GT_Excluidos` |
| `shot_chart_zonas.csv` | 16 | `ID_Partido, Fecha, Equipo, Jugador, Camiseta, Periodo, Tipo, Subtipo, Anotado, X, Y, ActionNumber, Jugador_Completo, Zona, Dist_M, Puntos_Tiro` |
| `zonas_liga_benchmark.csv` | 7 | `Zona, Intentos, Convertidos, Puntos, Frec_Liga%, FG_Liga%, PPS_Liga` |
| `zonas_por_equipo.csv` | 13 | `Equipo, Zona, Intentos, Convertidos, Puntos, Tot_Equipo, Frec_Liga%, FG_Liga%, PPS_Liga, Frec%, FG%, PPS, Dif_FG%_vs_LUB` |
| `zonas_por_jugador.csv` | 14 | `Equipo, Jugador, Zona, Intentos, Convertidos, Puntos, Tot_Jugador, Frec_Liga%, FG_Liga%, PPS_Liga, Frec%, FG%, PPS, Dif_FG%_vs_LUB` |

> **Nota sobre `TOV%` en `01_descargar_base.py` vs fórmula Oliver estándar:** en `equipos_por_partido.csv` el script guarda `TOV% = TOV / Posesiones_Est * 100`, mientras en métricas individuales (`generar_ficha_jugador.py`) se usa `TOV / (FGA + 0.44 * FTA + TOV) * 100`. Mantener consistencia documentada en los tests unitarios de Next.js.

---

## 5. Fixtures Golden reales (para tests unitarios en `Vitest`)

### A. `zonas_liga_benchmark.csv` completo (9.955 tiros reales LUB 26/27)
```csv
Zona,Intentos,Convertidos,Puntos,Frec_Liga%,FG_Liga%,PPS_Liga
Aro / Zona Restringida,3198,2013,4026,32.1,62.9,1.26
Media Distancia,974,310,620,9.8,31.8,0.64
Pintura No Restringida,1736,694,1388,17.4,40.0,0.80
Triple Esquina,778,270,810,7.8,34.7,1.04
Triple Frontal / 45°,3269,1068,3204,32.8,32.7,0.98
```

### B. Partido real de validación (`ID_Partido = 2919661`, `Fecha = "19.10"`, `BIGUA 92 - 86 HEBRAICA Y MACABI`)
- **BIGUA (Local):** `PTS=92`, `FGM=32`, `FGA=73`, `2PM=25/44`, `3PM=7/29`, `FTM=21/22`, `RO=15`, `RD=29`, `AST=17`, `TOV=6`, `Posesiones_Est=72.15`, `eFG%=48.63`, `TS%=55.64`, `ORB%=37.5`, `DRB%=63.04`, `FTr=30.14`, `3PAr=39.73`, `ORtg=127.51`, `DRtg=119.2`, `NetRtg=+8.31`, `EFF=110`.
- **HEBRAICA Y MACABI (Visitante):** `PTS=86`, `FGM=33`, `FGA=77`, `2PM=25/52`, `3PM=8/25`, `FTM=12/17`, `RO=17`, `RD=25`, `AST=14`, `TOV=5`, `Posesiones_Est=72.15`, `eFG%=48.05`, `TS%=50.9`, `ORB%=36.96`, `DRB%=62.5`, `FTr=22.08`, `3PAr=32.47`, `ORtg=119.2`, `DRtg=127.51`, `NetRtg=-8.31`, `EFF=98`.

### C. Muestras reales de clasificación de zona, asistencias y tendencias
- **Tiro zonificado (`shot_chart_zonas.csv`):** `ID_Partido=2919661`, `Equipo=BIGUA`, `Jugador="T. RODRIGUEZ"`, `Camiseta=7`, `Tipo="3pt"`, `X=33.240001678467`, `Y=60.889999389648`, `Anotado=0` → `Jugador_Completo="Thiago Rodriguez"`, `Zona="Triple Frontal / 45°"`, `Dist_M=7.9`, `Puntos_Tiro=0`.
- **Tendencias PBP (`tendencias_pbp_equipo.csv`):**
  - `AGUADA`: `ATO_Posesiones=48`, `ATO_Puntos=37`, `ATO_PPP=0.77`, `TOV_Totales=155`, `TOV_Pelota_Viva=76`, `TOV_Viva%=49.0`, `Clutch_MIN=32.9`, `Clutch_PM=-3`, `2P_Asist%=52.8`, `3P_Asist%=72.7`.
  - `ATENAS`: `ATO_Posesiones=53`, `ATO_Puntos=33`, `ATO_PPP=0.62`, `TOV_Totales=185`, `TOV_Pelota_Viva=114`, `TOV_Viva%=61.6`, `Clutch_MIN=6.1`, `Clutch_PM=+6`, `2P_Asist%=42.0`, `3P_Asist%=77.4`.
- **Duplas (`conexiones_asistencias.csv`):** `AGUADA | Santiago Vidal → Demetrius Treadwell | 17 ast (17 2PT / 0 3PT)`; `AGUADA | Santiago Vidal → Jamil Wilson | 17 ast (9 2PT / 8 3PT)`.
- **Splits jugador (`tiros_asistidos_jugador.csv`):** `AGUADA | Agustin Da Costa | 2P: 15/21 (71.4%) | 3P: 10/11 (90.9%) | GT excluidos: 0`.

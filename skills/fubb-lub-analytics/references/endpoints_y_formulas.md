# Endpoints, esquemas y formulas FIBA LiveStats (FUBB / LUB)

## 1. Endpoints directos (sin Playwright)

Las paginas publicas `https://www.fubb.org.uy/partido/{ID_Partido}` consumen feeds JSON abiertos de Genius Sports / FIBA LiveStats:

- Partido completo: `https://fibalivestats.dcd.shared.geniussports.com/data/{ID_Partido}/data.json`
- Feed de competicion LUB: `https://fibalivestats.dcd.shared.geniussports.com/data/competition/{COMPETITION_ID}.json` (ej. `48785` para LUB)
- Vistas web FUBB: `/calendario`, `/posiciones`, `/estadisticas/lideres`, `/estadisticas/jugadores`, `/estadisticas/clubes`

Headers recomendados en Python (`urllib.request`):
- `User-Agent`: navegador estandar
- `Accept`: `application/json`
- `Referer`: `https://www.fubb.org.uy/`

## 2. Esquemas de CSV generados por `descargar_procesar.py`

- `partidos.csv`: `ID_Partido`, `Fecha`, `Fase`, `Sede`, `Local`, `Cod_Local`, `PTS_Local`, `Visitante`, `Cod_Visitante`, `PTS_Visitante`, `DT_Local`, `DT_Visitante`, `Q1_Local`..`Q4_Visita`, `OT_Local`, `OT_Visita`, `En_OT`, `Cambios_Liderazgo`, `Empates`, `Arbitro_1`..`3`, `URL_Partido`.
- `equipos_por_partido.csv`: boxscore colectivo, `PTS_Pintura`, `PTS_Tras_Perdida`, `PTS_2da_Oportunidad`, `PTS_Contraataque`, `PTS_Banco`, `Max_Ventaja`, `Max_Racha`, `Min_Ganando`, `Posesiones_Est`, `eFG%`, `TS%`, `ORtg`, `DRtg`, `EFF`.
- `boxscore_jugadores.csv`: `Camiseta`, `Posicion`, `Titular`, `MIN`, tiros (`FGM/FGA`, `2PM/2PA`, `3PM/3PA`, `FTM/FTA`), rebotes (`RO/RD/REB`), `AST`, `TOV`, `ROB`, `TAP`, `FP`, `FR`, `PlusMinus`, `EFF`, `eFG%`, `TS%`.
- `shot_chart.csv`: `ID_Partido`, `Fecha`, `Equipo`, `Jugador` (abreviado, ej. `J. HUDSON`), `Camiseta`, `Periodo`, `Tipo`, `Subtipo`, `Anotado` (`1`/`0`), `X`, `Y` (normalizadas `0..100`), `ActionNumber`.
- `pbp.csv`: `ID_Partido`, `Periodo`, `Reloj`, `Score_Local`, `Score_Visita`, `Ventaja`, `Equipo`, `Jugador` (abreviado), `Camiseta`, `Accion`, `Subtipo`, `Exito`, `Qualifiers`, `ActionNumber`.

## 3. Formulas estandar FIBA / Dean Oliver

- Posesiones estimadas (Oliver):
  `Poss_team = FGA + 0.44 * FTA - 1.07 * (ORB / (ORB + DRB_opp)) * (FGA - FGM) + TOV`
  `Posesiones_Est = 0.5 * (Poss_local + Poss_visita)`
- `eFG% = (FGM + 0.5 * 3PM) / FGA * 100`
- `TS% = PTS / (2 * (FGA + 0.44 * FTA)) * 100`
- `ORtg = PTS / Posesiones_Est * 100` y `DRtg = PTS_rival / Posesiones_Est * 100`
- `TOV% = TOV / (FGA + 0.44 * FTA + TOV) * 100`
- `ORB% = ORB / (ORB + DRB_opp) * 100` y `DRB% = DRB / (DRB + ORB_opp) * 100`
- `FTr = FTA / FGA * 100` y `3PAr = 3PA / FGA * 100`
- `PPT = PTS / FGA`, `PP2P = (2PM * 2) / 2PA`, `PP3P = (3PM * 3) / 3PA`, `PPFT = FTM / FTA`
- `EFF = (PTS + REB + AST + ROB + TAP) - ((FGA - FGM) + (FTA - FTM) + TOV)`

## 4. Referentes metodologicos de scouting

- **Basketmatica**: fichas PDF/HTML estructuradas por jugador con promedios, Per-40, ratios (`AST/BP`), avanzadas, records, FODA y perfiles similares.
- **3StepsBasket**: validacion de Play-by-Play para quintetos, eficiencia por posesion y mapas de calor.
- **Baskeroseno Scouting**: separacion estricta entre *self-scouting* y *scouting rival*, arquetipos y tendencias tacticas.
- **Cleaning the Glass**: filtrado de *garbage time* (`Q4` con `|Ventaja| > 20`) para limpiar porcentajes y ratings.
- **The F5**: visualizacion espacial y de eventos de Play-by-Play (ej. tiro asistido vs. creado solo, perdidas vivas).
- **Bibliografia base**: *Basketball on Paper* (Dean Oliver), *The Midrange Theory* (Seth Partnow) y *Advanced Basketball Data Science* (Paola Zuccolotto et al.).

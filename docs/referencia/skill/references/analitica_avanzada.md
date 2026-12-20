# Analítica Avanzada FUBB / LUB (5 Capas Estandarizadas)

Especificación exacta, reproducible y **100% calculable con los CSV reales** del pipeline (`partidos.csv`, `equipos_por_partido.csv`, `boxscore_jugadores.csv`, `pbp.csv`, `shot_chart_zonas.csv`, `zonas_liga_benchmark.csv`, `quintetos.csv`).

---

## Capa 1: Defensa por Zonas Concedida al Rival + Matchup Pre-Partido (A vs B)

Hoy `zonas_por_equipo.csv` mide solo el perfil ofensivo propio. Para evaluar qué concede cada defensa y construir el cruce pre-partido:

### 1.1. Zonas defensivas concedidas (`zonas_defensa_equipo`)
1. Cruzar `shot_chart_zonas.csv` con `partidos.csv` (`ID_Partido`, `Local`, `Visitante`) para asignar a cada tiro la columna `Equipo_Defensor` (el equipo rival de `Equipo` en ese `ID_Partido`).
2. *(Opcional recomendado)* Excluir tiros en *garbage time* cruzando `(ID_Partido, ActionNumber)` contra `pbp.csv` (`Periodo == 4` y `|Ventaja| > 20`).
3. Agrupar por `(Equipo_Defensor, Zona)` y calcular contra `zonas_liga_benchmark.csv`:
   - `OPP_Frec% = Intentos_Conc_Zona / Intentos_Conc_Total * 100`
   - `OPP_FG% = Convertidos_Conc_Zona / Intentos_Conc_Zona * 100`
   - `OPP_PPS = Puntos_Conc_Zona / Intentos_Conc_Zona`
   - `Dif_OPP_FG%_vs_LUB = OPP_FG% - FG_Liga%` (negativo = **buena defensa** en esa zona; positivo = **zona vulnerable**).
   - `Dif_OPP_Frec%_vs_LUB = OPP_Frec% - Frec_Liga%` (muestra si la defensa protege o regala volumen en esa zona).

### 1.2. Matriz de Matchup Pre-Partido (`Equipo A vs Rival B`)
Evaluar ambas direcciones (**Ataque A vs. Defensa B** y **Ataque B vs. Defensa A**) sobre:
- **5 zonas FIBA:**
  $$\text{Ventaja\_Zona}_{A \to B} = (\text{FG\%}_{A,z} - \text{FG\_Liga\%}_z) + (\text{OPP\_FG\%}_{B,z} - \text{FG\_Liga\%}_z)$$
  $$\text{Presión\_Volumen}_{A \to B} = (\text{Frec\%}_{A,z} - \text{Frec\_Liga\%}_z) + (\text{OPP\_Frec\%}_{B,z} - \text{Frec\_Liga\%}_z)$$
  - **Foco prioritario de ataque:** `Ventaja_Zona >= +3.0 pp` y `Intentos >= 20` en ambos equipos.
  - **Zona trampa / a evitar:** `Ventaja_Zona <= -3.0 pp` y `Intentos >= 20`.
- **Four Factors enfrentados (con polaridad correcta):**
  - Tiro: `eFG%_A` vs `OPP_eFG%_B`
  - Pérdidas / Presión: `TOV%_A` vs `OPP_TOV%_B` (complementar con `TOV_Viva%` de `tendencias_pbp_equipo.csv`)
  - Rebote en tablero ofensivo de A: `ORB%_A` vs `100 - DRB%_B`
  - Faltas / Tiros libres: `FTr_A` vs `OPP_FTr_B`
  - Ritmo esperado: `0.5 * (Pace_A + Pace_B)` + contraste de puntos en pintura, segunda oportunidad, tras pérdida y contraataque.

---

## Capa 2: Impacto On/Off por Jugador desde PBP (Sin Garbage Time)

Mide cómo rinde el equipo cuando el jugador está **en cancha (On)** frente a cuando está **en el banco (Off)** en los partidos donde el equipo jugó (o donde el jugador estuvo activo, declarando explícitamente el criterio):

### 2.1. Cálculo desde `pbp.csv` + `boxscore_jugadores.csv`
1. Reutilizar el rastreo de quintetos de 5 jugadores de `02_analitica_pbp.py` (titulares `Titular == 1` + sustituciones resueltas con `build_player_lookup`), **excluyendo `Periodo == 4` con `|Ventaja| > 20`**.
2. En cada intervalo válido con 5 jugadores identificados en pista del `Equipo`, acumular para cada jugador `p` del plantel en ese partido:
   - Si `p` está en `on_court[Equipo]`: sumar a bloque **On** (`Seg_On`, `Poss_On`, `PTS_F_On`, `PTS_C_On`, `FGM_On`, `3PM_On`, `FGA_On`, `TOV_On`, `RO_On`, `RD_On`, `OPP_RO_On`, `OPP_RD_On`).
   - Si `p` NO está en `on_court[Equipo]`: sumar al bloque **Off** (mismos contadores).
   - **Nota de rigor:** Calcular `On/Off` preferentemente sobre los **partidos donde `p` jugó (`MIN > 0`)** para no mezclar impacto real con lesiones/ausencias, e indicar aparte los partidos ausentes si los hubiera.
3. Calcular métricas agregadas (siempre con suma total antes de dividir):
   - `ORtg_On`, `DRtg_On`, `NetRtg_On = ORtg_On - DRtg_On`
   - `ORtg_Off`, `DRtg_Off`, `NetRtg_Off = ORtg_Off - DRtg_Off`
   - **Impacto On/Off:**
     - `Delta_ORtg = ORtg_On - ORtg_Off` (positivo = mejora el ataque)
     - `Delta_DRtg = DRtg_On - DRtg_Off` (negativo = mejora la defensa)
     - `Delta_NetRtg = NetRtg_On - NetRtg_Off` (positivo = impacto neto positivo)
   - Four Factors On/Off opcionales: `Delta_eFG%`, `Delta_TOV%`, `Delta_ORB%`, `Delta_DRB%`.

### 2.2. Guardas de validez On/Off
- **Muestra mínima:** exigir `Poss_On >= 100` **y** `Poss_Off >= 100` para reportar impacto concluyente en temporada completa. Si no alcanza, mostrar valores atenuados con badge `Muestra baja`.
- **Nunca usar On/Off en L5** como conclusión táctica (ruido muestral extremo).
- **Contraste obligatorio:** mencionar si el jugador comparte >75% de sus minutos con los titulares (efecto colinealidad de quinteto).

---

## Capa 3: Calidad de Tiro Esperada (`xFG%` / `xPPS`) y `Shot Making`

Separa **selección de tiro** (*qué tan buenos tiros genera*) de **ejecución / Shot Making** (*cuánto mejor o peor convierte que el promedio LUB desde esas mismas zonas*). Sin cajas negras ML: 100% auditable con `zonas_liga_benchmark.csv`.

### 3.1. Fórmulas exactas por equipo o jugador
Dado el vector de intentos por las 5 zonas FIBA ($z \in \{1..5\}$) y los benchmarks LUB (`FG_Liga%_z`, `PPS_Liga_z` de `zonas_liga_benchmark.csv`):

- **Calidad de tiro esperada (Shot Quality):**
  $$\text{xFG\%} = \frac{\sum_{z} \text{FGA}_z \cdot \text{FG\_Liga\%}_z}{\sum_{z} \text{FGA}_z}$$
  $$\text{xPPS} = \frac{\sum_{z} \text{FGA}_z \cdot \text{PPS\_Liga}_z}{\sum_{z} \text{FGA}_z}$$
  *(Equivalente en eFG%: $\text{xeFG\%} = \frac{\text{xPPS}}{2} \times 100$.)*
- **Ejecución sobre lo esperado (Shot Making):**
  $$\text{Shot\_Making\_FG} = \text{FG\%}_{\text{real}} - \text{xFG\%}$$
  $$\text{Shot\_Making\_PPS} = \text{PPS}_{\text{real}} - \text{xPPS} \quad (\text{y } \Delta\text{eFG\%} = \text{eFG\%}_{\text{real}} - \text{xeFG\%})$$
  $$\text{Puntos\_Sobre\_Esperado} = \sum_{z} (\text{Puntos}_z - \text{FGA}_z \cdot \text{PPS\_Liga}_z)$$

### 3.2. Lectura táctica en 4 cuadrantes (Equipo / Jugador)
- **Alta `xPPS` + Alto `Shot Making`:** Ofensiva de élite (buena dieta de tiros + gran ejecución).
- **Alta `xPPS` + Bajo `Shot Making`:** Genera tiros de alto valor (aro/esquinas) pero está frío → probable **regresión positiva**; vigilar no relajar defensa.
- **Baja `xPPS` + Alto `Shot Making`:** Vive de tiros difíciles (media distancia / triples contestados) → probable **regresión negativa** salvo anotador élite probado.
- **Baja `xPPS` + Bajo `Shot Making`:** Mala selección y baja ejecución → conceder esos tiros en el plan de partido.

---

## Capa 4: Splits Contextuales y Forma Reciente

Construidos sobre `partidos.csv` (`dtype={"Fecha": str}`, ordenado con `sort_fecha_key`) + `equipos_por_partido.csv`:

1. **Victorias vs. Derrotas (`V` vs `D`):** compara `ORtg`, `DRtg`, `NetRtg` y los 4 Four Factors entre partidos ganados y perdidos. Resalta automáticamente el factor con mayor brecha (`|V - D|`) para responder *"qué rompe a este equipo cuando pierde"*.
2. **Local vs. Visitante:** identifica dependencia de localía en `ORtg`, `DRtg`, `3P%` y `FTr`.
3. **vs. Top / Bottom de la tabla:** divide a los rivales en mitad superior (**Top 50%**) vs. mitad inferior (**Bottom 50%**) según récord deportivo o `NetRtg` acumulado (aclarando siempre `SANCIONES_LUB_26_27`). Evita confundir palizas a equipos de abajo con solidez competitiva real.
4. **Temporada vs. Últimos 5 PJ (`L5`):**
   - Calcular deltas `ΔORtg`, `ΔDRtg`, `ΔNetRtg`, `ΔeFG%`, `ΔTOV%`, `ΔORB%`, `ΔPace`.
   - **Alerta de cambio de tendencia:** disparar badge si `|ΔNetRtg| >= 4.0` o `|ΔPace| >= 3.0` con `>= 3 PJ` en la ventana.
   - **Alerta de cambio de rotación / recambio:** detectar jugadores cuyo `MIN_L5 - MIN_Temp >= +5.0` o `<= -5.0`, o recién incorporados (`PJ_Temp <= 5` con `MIN_L5 >= 15`).

---

## Capa 5: Arquetipos Tácticos Deterministas de Jugador

Rúbrica transparente y reproducible (evaluar solo sobre jugadores con **`PJ >= 5` y `MIN_tot >= 75`**; si no alcanza, asignar etiqueta `Muestra en desarrollo`).

Variables normalizadas desde `boxscore_jugadores.csv`, `tiros_asistidos_jugador.csv` y `zonas_por_jugador.csv`:
- `Uso_40 = (FGA + 0.44 * FTA + TOV) / MIN_tot * 40`
- `AST_40`, `REB_40`, `RO_40`, `TAP_40`, `ROB_40`
- `3PAr = 3PA / FGA * 100`, `FTr = FTA / FGA * 100`
- `Pct_Pintura = (FGA_Aro + FGA_PinturaNoRest) / FGA * 100`
- `Pct_Asist_Total = (2P_Asist + 3P_Asist) / (2P_Conv + 3P_Conv) * 100`
- `Pct_3P_Asist = 3P_Asist / 3P_Conv * 100`

### Matriz de asignación (orden de prioridad estricto; primer criterio que cumple)

| Prioridad | Arquetipo | Criterios objetivos | Lectura para el cuerpo técnico |
|---:|---|---|---|
| 1 | **Creador Primario** | `AST_40 >= 5.0` y (`Uso_40 >= 16.0` o `Pct_Asist_Total <= 45%`) | Inicia el ataque y genera ventajas con balón; definir cobertura de PnR (drop, hedge, blitz o cambio). |
| 2 | **Anotador con Balón** | `Uso_40 >= 18.0` y `Pct_Asist_Total <= 50%` y `AST_40 < 5.0` | Finalizador autónomo de alto volumen; cargar ayudas en su mano hábil y negar aclarados. |
| 3 | **Stretch Big** | (`REB_40 >= 7.0` o `Posicion` interior) y `3PAr >= 30%` | Abre la cancha desde el 4/5; no hundir al interno defensor en pick-and-pop. |
| 4 | **Interior Finalizador / Rim Runner** | `Pct_Pintura >= 65%` y `3PAr < 15%` y (`REB_40 >= 7.5` o `RO_40 >= 2.2`) | Vive del aro, continuaciones y rebote ofensivo; bloquear rebote y cortar pase lob/pocket. |
| 5 | **Tirador Especialista (C&S)** | `3PAr >= 50%` y (`Pct_3P_Asist >= 75%` o `Pct_Asist_Total >= 70%`) | Amenaza de catch-and-shoot; no ayudar desde su esquina ni darle closeouts cortos. |
| 6 | **3&D / Especialista Perimetral** | `3PAr >= 35%` y (`ROB_40 >= 1.5` o `Delta_DRtg <= -2.0`) y `Uso_40 < 16.0` | Complemento de espaciado y defensa en el punto de ataque; atacar en closeout si le falta bote. |
| 7 | **Conector / Rol Híbrido** | Resto de jugadores con muestra válida (`PJ >= 5` y `MIN_tot >= 75`) | Jugador de pegamento y lectura de ventajas secundarias; revisar su zona caliente individual. |

---

## Tabla Maestra de Muestras Mínimas y Alertas Estadísticas

| Métrica / Módulo | Umbral mínimo obligatorio | Comportamiento si NO se cumple |
|---|---|---|
| `3P%` (equipo o jugador) | `3PA >= 50` | Mostrar valor + alerta explícita `⚠ <50 3PA (regresión a la media)` |
| Zonas calientes / frías y `Shot Making` por zona | `FGA_zona >= 15` (jugador) / `>= 20` (equipo) | Mostrar dato atenuado; NO incluir la zona en "Claves tácticas" |
| Perfiles similares y Arquetipo consolidado | `PJ >= 5` y `MIN_tot >= 75` | Etiquetar `Muestra en desarrollo`; omitir "Perfiles similares" si `PJ < 5` |
| Impacto `On/Off` (sin garbage time) | `Poss_On >= 100` y `Poss_Off >= 100` | Atenuar delta con badge `Muestra baja`; prohibido concluir en `L5` |
| Quintetos (`quintetos.csv`) | `MIN >= 10` (temporada) / `>= 3` (referencia) | Señalar minutos exactos y posesiones en tabla |
| Splits contextuales (`V/D`, `L/V`, `Top/Bottom`) | `>= 3 PJ` por subgrupo | Reportar siempre `N PJ` y marcar `Muestra chica (<3 PJ)` |
| `ATO PPP` en claves tácticas | `ATO_Posesiones >= 10` | Mostrar en KPI pero no convertir en regla defensiva principal |

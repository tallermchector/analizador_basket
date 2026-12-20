# Sistema de Diseño Editorial Pro (FUBB / LUB Scouting)

Estándar visual **Cleaning the Glass / Basketmática Pro** para fichas colectivas, fichas individuales y paquetes pre-partido HTML/PDF/SVG.

## 1. Principios de Arquitectura Visual (No Negociables)

1. **Cero dependencias externas:** cada reporte es un archivo `.html` **100% autocontenido** (CSS + SVG inline embebidos). Prohibido cargar Google Fonts, Chart.js, Tailwind CDN o librerías JS externas. Debe abrirse offline en el banco y exportarse a PDF desde el navegador (`Ctrl+P` / Print-to-PDF) con fidelidad 1:1.
2. **Seguridad y limpieza HTML:** escapar **todo** texto proveniente de CSVs con `html.escape(str(val))`.
3. **Cero datos inventados ni huecos:** si un bloque no tiene datos reales en los CSV (ej. biografía, altura, historial, zonas sin correr paso `03`), **omitir el bloque entero** — nunca renderizar `"N/D"`, `"—"` masivos ni cajas vacías.
4. **Doble consumo (Tablet + Papel A4):** tema claro de alto contraste (evita reflejos bajo luces LED de gimnasio y ahorra tinta al imprimir en A4).

## 2. Tokens CSS Canónicos

```css
:root {
  /* Superficies e inks (alto contraste editorial) */
  --bg-page: #F1F5F9;
  --bg-sheet: #FFFFFF;
  --bg-subtle: #F8FAFC;
  --ink: #0F172A;
  --ink-2: #334155;
  --mute: #64748B;
  --hair: #DCE2EA;

  /* Identidad táctica */
  --accent: #0F3578;        /* Primario / Autoscouting */
  --accent-soft: #EFF6FF;
  --rival: #B91C1C;         /* Rival en Matchup */
  --rival-soft: #FEF2F2;

  /* Escala divergente de percentiles 0–99 (daltonismo-segura: azul/teal vs ámbar/rojo) */
  --pct-elite: #0F766E;     --pct-elite-bg: #CCFBF1;   /* P80–P99 */
  --pct-good:  #0369A1;     --pct-good-bg:  #E0F2FE;   /* P60–P79 */
  --pct-mid:   #64748B;     --pct-mid-bg:   #F1F5F9;   /* P40–P59 */
  --pct-low:   #B45309;     --pct-low-bg:   #FEF3C7;   /* P20–P39 */
  --pct-poor:  #B91C1C;     --pct-poor-bg:  #FEE2E2;   /* P0–P19  */
}
```

### Tipografía y alineación numérica
- Stack del sistema: `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`.
- **Obligatorio en toda celda y cifra numérica:** `font-variant-numeric: tabular-nums; white-space: nowrap; text-align: right;`.

## 3. Reglas de Percentiles Visuales (0–99)

1. **Polaridad consistente:** "verde/teal a la derecha (`P80+`) = **siempre bueno**". Invertir automáticamente (`100 - pct`) en métricas donde menor es mejor: `DRtg`, `TOV%`, `OPP_eFG%`, `OPP_ORB%`, `OPP_FTr`, `OPP_FG%` por zona y `FP/40`.
2. **Población válida:**
   - Equipos: rank `1..N` + percentil sobre los `N` equipos activos de la LUB.
   - Jugadores: calcular percentiles únicamente contra jugadores que cumplan `PJ >= 5` y `MIN_tot >= 75`. Si el jugador evaluado no alcanza el umbral, mostrar el valor bruto + badge `Muestra baja` y atenuar la barra (`opacity: 0.45`).
3. **Componente HTML/CSS puro de Barra de Percentil:**
   ```html
   <div class="pct-cell">
     <span class="pct-val">112.4</span>
     <span class="pct-track" aria-label="Percentil 84">
       <span class="pct-mid"></span>
       <span class="pct-fill elite" style="width: 84%;"></span>
     </span>
     <span class="pct-pill elite">P84</span>
   </div>
   ```
   - Track de `6px` de alto con línea vertical central al `50%` (referencia liga LUB) + pill compacto `P84` (o `#2`).

## 4. Componentes Obligatorios por Tipo de Reporte

### 4.1. Ficha Colectiva de Equipo (`scouting_equipo_<slug>.html` — 1 a 2 páginas A4)
1. **Header Táctico:** Nombre del club, récord (`PG-PP`, `PJ`), `Pace`, resumen Clutch y `% tiros asistidos`, más nota explícita si aplica sanción administrativa (`SANCIONES_LUB_26_27`).
2. **KPI Strip (4 tarjetas con delta L5):** `ORtg`, `DRtg`, `NetRtg`, `ATO PPP` (con `% pérdidas pelota viva`). Cada tarjeta muestra: cifra principal, ranking/percentil LUB (`#2 de 12 · P91`) y **badge delta L5** (`Ult. 5: +6.2 ▲`).
3. **Bloque Ejecutivo "Claves tácticas en 30 segundos":** caja destacada con borde izquierdo `--accent` (o `--rival`) y **3 a 4 bullets concretos** respaldados por cifras reales (zona caliente a negar, zona a conceder, conexión de asistencia principal, tendencia L5 o ATO).
4. **Fortalezas vs. Focos Vulnerables:** grid de 2 columnas con acento `--pct-elite` y `--pct-poor`.
5. **Four Factors + Splits Contextuales:** tabla comparativa (`Temporada + Rank/Percentil`, `Últimos 5 PJ`, `Victorias`, `Derrotas`, `Local/Visita`, `vs Top/Bottom` cuando existan) con barras de percentil inline.
6. **Perfil Espacial 5 Zonas FIBA (Ataque + Defensa Concedida):**
   - Dos SVGs lado a lado (o ataque + tabla comparativa con columna defensiva concedida) usando exactamente las 5 zonas FIBA de `lub_utils.py` coloreadas por `Dif_FG%_vs_LUB` / `Dif_OPP_FG%_vs_LUB` (con polaridad invertida en defensa).
   - Tabla con `xPPS`, `PPS real`, `Shot Making` y alerta si alguna zona tiene `< 20` intentos.
7. **Top Quintetos (sin garbage time):** `MIN`, `ORtg`, `DRtg`, `NetRtg`, `DRB%`, `Clutch`.
8. **Rotación Principal + Duplas de Asistencia:** tabla con enlace a la ficha individual de cada jugador, **badge de arquetipo táctico**, `MIN`, `PTS`, `REB`, `AST`, `TS%`, `On/Off ΔNet` (si cumple muestra mínima) y tabla de top duplas `Asistente → Anotador`.

### 4.2. Índice / Dossier de Matchup Pre-Partido (`index_scouting_<eq>_vs_<riv>.html` — 1 página A4)
Evolucionar el índice simple de 2 tarjetas a una **hoja ejecutiva cara a cara**:
1. **Header Matchup:** `Equipo A vs. Rival B` + enlaces directos a ambas fichas completas.
2. **Duelo de Four Factors (barras enfrentadas SVG/CSS):** `eFG% A` vs `OPP_eFG% B`, `TOV%`, `ORB%` vs `100-DRB%`, `FTr` y `Pace` esperado.
3. **Cruce de 5 Zonas FIBA (2 paneles):** *Dónde lastima A a B* (Ataque A vs Defensa B) y *Dónde lastima B a A* (Ataque B vs Defensa A), destacando las 2 zonas de mayor brecha.
4. **3 Claves del Partido:** síntesis táctica directa para la charla pre-partido.

### 4.3. Ficha Individual de Jugador (`ficha_<eq>_<jug>.html` — 1 página A4 exacta)
1. **Header:** Dorsal `#N`, Nombre completo, Equipo, Posición, `PJ`, `MIN/PJ` y **badge de Arquetipo Táctico** (o `Muestra en desarrollo`). Enlace `← Volver` marcado `.no-print`.
2. **KPI Strip (4–5 tarjetas con delta L5):** `PTS/40`, `REB/40`, `AST/40`, `TS%` (o `Shot Making ΔFG%`), `On/Off ΔNet` (si cumple `>=100` pos; si no, `EFF/PJ`).
3. **Tabla de Promedios + Barras de Percentiles:** Temporada, Últimos 5 PJ, Per-40 (y fila del partido destacado si modo `--partido`), junto a barras de percentil LUB (`eFG%`, `TS%`, `3PAr`, `FTr`, `TOV%`, `AST%`, `ORB%`, `DRB%`) y alerta `⚠ <50 3PA` cuando corresponda.
4. **Panel Espacial + Creación (2 columnas):**
   - **Izquierda:** SVG Media Cancha FIBA (`build_player_court_svg`) con tiros codificados por acierto/fallo y creación (`●` asistido / `◆` creado solo cuando aplique), más halo destacado en modo `--partido`.
   - **Derecha:** tabla de 5 zonas vs LUB (`xFG%` vs `FG%` + `Shot Making`), barra segmentada `% Asistidos vs. Creados Solos` (sin garbage time) y conexiones de asistencia (`Quién lo asiste` / `A quién asiste`).
5. **Pie Analítico Compacto:** Récords de temporada + FODA en 2×2 compacto + Perfiles similares LUB (omitir si `PJ < 5`).

## 5. Estándares de Gráficos SVG Inline

- **Media Cancha FIBA (`viewBox` proporcional `15m × 14m`):** líneas sobrias (`#94A3B8`, `stroke-width: 1.4`), fondo cancha `#FFFFFF` o `#F8FAFC`, aro destacado, etiquetas dentro de las 5 zonas con `FG%` en negrita y `Δ vs LUB` + `Frec%` debajo.
- **Escala de color de zonas (coherente con percentiles):**
  - Zona caliente (ataque `>= +3pp` o defensa `<= -3pp`): relleno `#CCFBF1`, texto `#0F766E`.
  - Zona neutra (`-3pp` a `+3pp`): relleno `#F1F5F9`, texto `#334155`.
  - Zona fría (ataque `<= -3pp` o defensa `>= +3pp`): relleno `#FEE2E2`, texto `#B91C1C`.
  - Zona con baja muestra (`< 15` jugador / `< 20` equipo): relleno `#F8FAFC` con borde punteado `stroke-dasharray="4 3"`.
- **Sparkline L5 (opcional en KPI o splits):** `<svg width="64" height="20" viewBox="0 0 64 20">` con polilínea fina (`--accent`) y punto final resaltado; cero ejes recargados.

## 6. Reglas Estrictas de Impresión A4 y Responsive Tablet

```css
@media screen and (max-width: 820px) {
  .kpis { grid-template-columns: repeat(2, 1fr); }
  .grid2, .zones-grid, .swot2, .two-col { grid-template-columns: 1fr; }
}

@media print {
  @page { size: A4 portrait; margin: 8mm 8mm; }
  * { -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
  body { background: #FFFFFF; padding: 0; max-width: none; font-size: 9.5pt; }
  .no-print { display: none !important; }
  h2 { break-after: avoid; page-break-after: avoid; margin-top: 14px; }
  .kpi, .tactical, .swot2, .zones-grid, .matchup-card, figure, table, tr {
    break-inside: avoid;
    page-break-inside: avoid;
  }
}
```

- **Presupuesto de páginas:** nunca dejar 2–3 líneas huérfanas en una página extra. En ficha de jugador ajustar espaciado para cerrar en **1 página A4**; en ficha colectiva usar `break-before: page` explícito solo si se divide intencionalmente en Página 1 (Ejecutivo + Four Factors + Zonas) y Página 2 (Quintetos + Rotación + Duplas).

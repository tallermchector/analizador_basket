---
name: fubb-lub-analytics
description: Descarga, procesa y analiza estadisticas oficiales de la FUBB / Liga Uruguaya de Basquetbol (LUB) desde el feed JSON directo de FIBA LiveStats, generando informes de scouting tactico y fichas HTML/PDF estilo Basketmatica por equipo o jugador. Usar cuando el usuario mencione FUBB, LUB, partidos de basquet uruguayo, fibalivestats, boxscore_jugadores.csv, shot_chart.csv, pbp.csv, Four Factors, scouting de equipos/jugadores o fichas estilo Basketmatica.
---
# fubb-lub-analytics

Pipeline completo para extraer partidos oficiales de la FUBB (FIBA LiveStats / Genius Sports) sin Playwright y producir scouting tactico moderno y fichas individuales HTML/PDF usando exclusivamente datos reales.

## When to Use

- Descargar o actualizar partidos finalizados de la LUB desde `fubb.org.uy/partido/{ID}` o el endpoint `data.json`.
- Analizar rendimiento colectivo mediante Four Factors, ritmo, mapa de tiros y split de victorias vs. derrotas.
- Realizar *self-scouting* o *scouting rival* separando muestra de temporada completa y ultimos 5 partidos.
- Generar fichas individuales de jugadores estilo Basketmatica (Per-40, avanzadas, tiro asistido vs. creado, filtro de *garbage time*, mapa de tiros SVG, records, FODA y perfiles similares).

## Steps

1. Consultar `references/endpoints_y_formulas.md` cuando necesites verificar endpoints, columnas de los CSV o formulas exactas.
2. **Descargar y procesar partidos:** Ejecutar `scripts/descargar_procesar.py --csv <maestro_partidos.csv> --out <carpeta_salida>`. El script consulta `https://fibalivestats.dcd.shared.geniussports.com/data/{ID_Partido}/data.json`, guarda cache reanudable en `raw_json/` y genera `partidos.csv`, `equipos_por_partido.csv`, `boxscore_jugadores.csv`, `shot_chart.csv`, `pbp.csv` y `lub_26_27_completo.xlsx`. Para reprocesar solo archivos locales, agregar `--only-local`.
3. **Analizar datos con estandar FIBA moderno:**
   - Priorizar metricas por 100 posesiones (`ORtg`, `DRtg`, `NetRtg`) y los Four Factors (`eFG%`, `OPP_eFG%`, `TOV%`, `ORB%`, `DRB%`, `FTr`).
   - Filtrar *garbage time* en `pbp.csv` excluyendo jugadas del cuarto periodo con `|Ventaja| > 20`.
   - Clasificar tiros en *asistidos* vs. *creados solos* verificando si la fila inmediatamente posterior (`ActionNumber` ordenado) es `assist` del mismo equipo.
   - Comparar siempre la temporada completa frente a los ultimos 5 partidos para detectar cambios de forma, rotacion o recambios.
   - Entregar cada informe en formato ejecutable para cuerpo tecnico: 1 pagina / 3 puntos accionables concretos respaldados por datos.
4. **Generar fichas de jugadores (100% datos reales):**
   - Ejecutar `scripts/generar_ficha_jugador.py --dir <carpeta_csv> --jugador "<Nombre>"` o `--equipo "<EQUIPO>"`.
   - Omitir bloques biograficos o historico de carrera si no existen en los CSV; no inventar ni dejar marcadores vacios.
   - Para testear o generar en bloque un unico partido, usar `scripts/test_fichas_partido.py --partido <ID_Partido>` (destaca los tiros del partido sobre el fondo de la temporada y genera un `index_partido_<ID>.html`).

## Gotchas

- **Nombres abreviados en `shot_chart.csv` y `pbp.csv`:** `boxscore_jugadores.csv` usa nombre completo (ej. `Ja'heim Hudson`), mientras que `shot_chart.csv` y `pbp.csv` usan inicial y apellido (ej. `J. HUDSON`). Cruzar siempre por camiseta + apellido (con respaldo por inicial + apellido), nunca por igualdad exacta de nombre completo.
- **Formato de `Fecha`:** Al leer los CSV con `pandas`, pasar siempre `dtype={"Fecha": str}` para evitar que fechas como `19.10` se conviertan en el decimal `19.1`.
- **Sanciones administrativas:** El calculo deportivo desde los resultados no contempla quitas de puntos del tribunal; aclararlo siempre que se arme una tabla de posiciones.
- **Muestra minima:** Advertir sobre posible regresion a la media en `3P%` con menos de 50 intentos y exigir minimo 5 partidos para comparaciones de perfiles similares.

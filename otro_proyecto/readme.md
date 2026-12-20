# LUB 2026/2027 — Pipeline de datos FUBB / FIBA LiveStats

Documentación técnica del flujo de extracción, procesamiento y análisis de partidos de la **Liga Uruguaya de Básquetbol (LUB) 2026/2027** a partir de la web oficial de la Federación Uruguaya de Basketball (`fubb.org.uy`) y los feeds JSON públicos de **FIBA LiveStats (Genius Sports)**.

---

## 1. Arquitectura de datos y endpoints automáticos

Las páginas de partido (`https://www.fubb.org.uy/partido/{ID_Partido}`) renderizan los datos del lado del cliente con JavaScript de Genius Sports, por lo que el HTML estático no contiene las tablas de estadísticas. Sin embargo, al inspeccionar el tráfico de red se identificaron los **endpoints JSON públicos y sin autenticación** que alimentan la web:

| Tipo | Endpoint / URL | Descripción |
| :--- | :--- | :--- |
| **JSON de partido** | `https://fibalivestats.dcd.shared.geniussports.com/data/{ID_Partido}/data.json` | Fuente autoritativa completa por partido: metadatos, parciales, boxscore colectivo e individual, entrenadores, árbitros, `shot chart` con coordenadas `(X, Y)` y `play-by-play` completo. |
| **JSON de torneo** | `https://fibalivestats.dcd.shared.geniussports.com/data/competition/48785.json` | Feed de la competición (`competition-id="48785"`, `league-slug="fubb"`). |
| **Ficha web del partido** | `https://www.fubb.org.uy/partido/{ID_Partido}` | Página pública del partido (para partidos futuros suele enlazar con `?prev=1`). |
| **Calendario / Tablas web** | `https://www.fubb.org.uy/calendario` · `/posiciones` · `/estadisticas/lideres` · `/estadisticas/jugadores` · `/estadisticas/clubes` | Vistas públicas del torneo en el sitio de la FUBB. |

### Headers recomendados para descargas directas

Al consultar `fibalivestats.dcd.shared.geniussports.com` desde Python (`urllib` / `requests`), conviene enviar headers estándar de navegador y `Referer`:

```python
import json
import urllib.request

def descargar_partido(game_id: str) -> dict:
    url = f"https://fibalivestats.dcd.shared.geniussports.com/data/{game_id}/data.json"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
            "Referer": "https://www.fubb.org.uy/",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))
```

> **Ventaja clave:** Al descargar `data.json` directamente, **no se necesita Playwright ni navegador headless** para obtener los datos de los partidos.

---

## 2. Estructura de archivos y volúmenes verificados

Con corte a los **71 partidos finalizados** procesados (de 74 únicos en `partidos_lub_26_27.csv`, con 3 programados al 20/12/2026):

### Scripts y archivos de entrada

| Archivo | Rol |
| :--- | :--- |
| `partidos_lub_26_27.csv` | Maestro de partidos del torneo (`ID_Partido`, `Fecha`, `Fase`, `Sede`, `Local`, `Visitante`, `Estado`, `URL_Partido`, etc.). Incluye 71 `Finalizado` y 3 `Programado`. |
| `descargar_procesar.py` | **Script principal.** Lee `partidos_lub_26_27.csv`, descarga cada `data.json` pendiente en `salida_fubb/raw_json/{id}.json` (reanudable), calcula métricas avanzadas y exporta todos los CSV y el Excel consolidado. Admite tanto JSON crudo de FIBA LiveStats como wrappers capturados previamente por Playwright. |
| `scrape_fubb_partidos.py` | *(Legado / respaldo)* Scraper original con Playwright. Ya no es necesario salvo que en el futuro cambie la estructura de URLs o se requiera descubrir nuevos endpoints de red. |

### Salidas principales (activas)

| Archivo | Tamaño aprox. | Filas × Cols | Contenido |
| :--- | :---: | :---: | :--- |
| `raw_json/{ID_Partido}.json` | \~800 KB c/u | 71 archivos | Caché local con el JSON crudo descargado de FIBA LiveStats. Evita re-descargar partidos ya obtenidos. |
| `partidos.csv` | 17 KB | 71 × 29 | Metadatos, resultado final, parciales Q1–Q4 y OT (`En_OT`), `Cambios_Liderazgo`, `Empates`, entrenadores (`DT_Local`, `DT_Visitante`), terna arbitral (`Arbitro_1`..`3`) y `URL_Partido`. |
| `equipos_por_partido.csv` | 27 KB | 142 × 46 | 2 filas por partido (Local y Visitante). Incluye boxscore completo, `PTS_Pintura`, `PTS_Tras_Perdida`, `PTS_2da_Oportunidad`, `PTS_Contraataque`, `PTS_Banco`, `Max_Ventaja`, `Max_Racha`, `Min_Ganando`, `Posesiones_Est`, `eFG%`, `TS%`, `ORtg`, `DRtg` y `EFF`. |
| `boxscore_jugadores.csv` | 259 KB | 1.700 × 40 | Estadísticas individuales por partido (203 combinaciones únicas jugador-equipo): `Camiseta`, `Posicion`, `Titular`, `MIN`, tiros (`FGM/FGA`, `2PM/2PA`, `3PM/3PA`, `FTM/FTA` y %), rebotes (`RO/RD/REB`), `AST`, `TOV`, `ROB`, `TAP`, `TAP_Rec`, `FP`, `FR`, `PTS_Pintura`, `PTS_2da_Op`, `PTS_Contraataque`, `PlusMinus`, `EFF`, `eFG%` y `TS%`. |
| `shot_chart.csv` | 946 KB | 9.955 × 12 | Todos los tiros registrados con `Periodo`, `Tipo`, `Subtipo`, `Anotado` (`1`/`0`), coordenadas `(X, Y)` de cancha y `ActionNumber`. |
| `pbp.csv` | 3,0 MB | 40.179 × 14 | Play-by-play completo acción por acción: `Periodo`, `Reloj`, marcador (`Score_Local`, `Score_Visita`, `Ventaja`), `Equipo`, `Jugador`, `Accion`, `Subtipo`, `Exito`, `Qualifiers` y `ActionNumber`. |
| `lub_26_27_completo.xlsx` | 885 KB | 4 hojas | Libro consolidado con las hojas `Partidos`, `Equipos`, `Jugadores` y `ShotChart`. *(El play-by-play queda solo en `pbp.csv` para no sobrecargar Excel.)* |

### Archivos de la prueba inicial (pueden descartarse)

Los siguientes archivos provienen de la corrida de diagnóstico inicial con Playwright (`--limit 2` sobre `2919657` y `2919661`) y no forman parte del dataset completo de 71 partidos:

* `resumen_extraccion_partidos.csv` (2 filas)
* `endpoints_api_detectados.csv` (4 filas, donde se descubrieron los endpoints `data.json` y `competition/48785.json`)
* `fubb_lub_26_27_partidos.xlsx` (hojas `Resumen` y `API_Endpoints`)

---

## 3. Lógica de cálculo y métricas derivadas

En `descargar_procesar.py` se calculan las siguientes métricas a partir de los totales de `tm["1"]` (local) y `tm["2"]` (visitante) dentro de cada `data.json`:

1. **Posesiones estimadas (`Posesiones_Est`)** — fórmula estándar de Oliver promediando ambos equipos:

   $$
   \text{Poss}_{\text{equipo}} = \text{FGA} + 0.44 \cdot \text{FTA} - 1.07 \cdot \left(\frac{\text{ORB}}{\text{ORB} + \text{DRB}_{\text{rival}}}\right) \cdot (\text{FGA} - \text{FGM}) + \text{TOV}
   $$

   $$
   \text{Posesiones\_Est} = 0.5 \cdot (\text{Poss}_{\text{local}} + \text{Poss}_{\text{visitante}})
   $$

2. **Porcentaje efectivo de campo (`eFG%`)**:

   $$
   \text{eFG\%} = \frac{\text{FGM} + 0.5 \cdot \text{3PM}}{\text{FGA}} \times 100
   $$

3. **True Shooting (`TS%`)**:

   $$
   \text{TS\%} = \frac{\text{PTS}}{2 \cdot (\text{FGA} + 0.44 \cdot \text{FTA})} \times 100
   $$

4. **Rating Ofensivo y Defensivo (`ORtg` / `DRtg`)**:

   $$
   \text{ORtg} = \frac{\text{PTS}}{\text{Posesiones\_Est}} \times 100, \qquad \text{DRtg} = \frac{\text{PTS}_{\text{rival}}}{\text{Posesiones\_Est}} \times 100
   $$

5. **Valoración (`EFF`)**:

   $$
   \text{EFF} = (\text{PTS} + \text{REB} + \text{AST} + \text{ROB} + \text{TAP}) - ((\text{FGA} - \text{FGM}) + (\text{FTA} - \text{FTM}) + \text{TOV})
   $$

---

## 4. Cómo ejecutar y actualizar automáticamente

### Requisitos

* **Python 3.10+** (la descarga y generación de CSV solo usa la librería estándar).
* Opcional para generar `lub_26_27_completo.xlsx`:

  ```powershell
  pip install pandas openpyxl
  ```

### Comandos desde `D:\repositorios\basketuy\`

Descarga los partidos faltantes (`Estado == "Finalizado"`), reutiliza la caché en `raw_json/` y genera todos los archivos:

```powershell
python descargar_procesar.py --csv .\partidos_lub_26_27.csv
```

Reprocesar únicamente los JSON ya descargados (sin conectarse a internet):

```powershell
python descargar_procesar.py --csv .\partidos_lub_26_27.csv --only-local
```

Cambiar la carpeta de salida o la pausa entre descargas (en segundos):

```powershell
python descargar_procesar.py --csv .\partidos_lub_26_27.csv --out .\salida_fubb --delay 0.5
```

### Argumentos disponibles

| Flag | Default | Descripción |
| :--- | :--- | :--- |
| `--csv` | `partidos_lub_26_27.csv` | Ruta al CSV maestro con `ID_Partido` y `Estado`. |
| `--out` | `salida_fubb` | Carpeta destino donde se guardan `raw_json/`, los CSV y el Excel. |
| `--only-local` | `False` | No realiza peticiones HTTP; procesa solo archivos existentes en `raw_json/`. |
| `--delay` | `0.25` | Pausa en segundos entre cada descarga para no saturar el servidor. |

---

## 5. Flujo para mantener actualizada la liga

1. Cuando finalicen nuevos partidos (por ejemplo, los 3 programados al 20/12/2026: `2919707` Hebraica y Macabi vs. Peñarol, `2919719` Nacional vs. Larrañaga y `2919724` Aguada vs. Malvín), actualizar su columna `Estado` a `Finalizado` en `partidos_lub_26_27.csv` (o agregar las filas nuevas con su `ID_Partido`).
2. Volver a ejecutar `python descargar_procesar.py --csv .\partidos_lub_26_27.csv`. El script **saltea automáticamente los 71 JSON ya guardados** y solo descarga y procesa los nuevos, regenerando los consolidados.

---

## 6. Consideraciones y detalles de calidad de datos

* **Formato de `Fecha`:** En los CSV/Excel, Excel y `pandas` pueden interpretar fechas `DD.MM` como números decimales (p. ej., `19.10` se guarda como `19.1`). Al leer los CSV para análisis o gráficos, conviene especificar `dtype={"Fecha": str}`.
* **Sanciones de tabla:** El cálculo de posiciones deportivas a partir de `equipos_por_partido.csv` no incluye quitas de puntos administrativas de la FUBB. En el Clasificatorio LUB 26/27 corresponden **Aguada (-2 pts)** y **Larrañaga (-3 pts)**.
* **Columnas de identidad:** Usar `Jugador` + `Equipo` como clave al agrupar estadísticas individuales para distinguir correctamente casos de jugadores que cambian de club durante la temporada.
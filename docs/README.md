# Kit Portable `docs/` — Generación de App Web Next.js (LUB 26/27)

Esta carpeta es **100% autocontenida (~6.2 MB)**. Podés copiar `docs/` entera dentro de un proyecto vacío nuevo y pedirle a cualquier agente de código IA que construya la aplicación web completa leyendo el Mega-Prompt, los scripts canónicos, las especificaciones de analítica/diseño y los datos reales incluidos.

## Qué contiene `docs/`

```text
docs/
├── README.md                                  # Esta guía rápida de uso
├── prompts_nextjs_app.md                      # Mega-Prompt maestro (Next.js App Router + Dual DB/CSV + Editorial Pro)
├── esquema_y_muestras_reales.md               # Esquemas literales de los 13 CSVs, JSON FIBA LiveStats y fixtures golden
└── referencia/
    ├── scripts/                               # Copias de referencia de los 7 scripts canónicos Python (01..05, generar_ficha_jugador.py, lub_utils.py)
    ├── skill/                                 # Skill fubb-lub-analytics (SKILL.md + 5 capas analíticas + Design System Editorial Pro)
    └── datos/
        ├── partidos_lub_26_27.csv             # Maestro de partidos LUB 26/27
        ├── salida_fubb/                       # Los 13 CSVs reales procesados (listos para DATA_SOURCE=csv)
        └── raw_json_muestra/2919661.json      # JSON crudo real de FIBA LiveStats (partido golden BIGUA 92-86 HEBRAICA)
```

## Cómo usar este kit en un proyecto nuevo (2 pasos)

1. Crea una carpeta nueva (ej. `lub-scouting-web`) y copia dentro esta carpeta `docs/`.
2. Abre tu agente IA (Antigravity, Claude Code, Cursor, Codex) en esa carpeta y envíale:

> Lee `docs/prompts_nextjs_app.md`, `docs/esquema_y_muestras_reales.md` y los archivos de referencia en `docs/referencia/` (`scripts/`, `skill/` y `datos/`). Ejecuta el plan completo del Mega-Prompt desde la inicialización oficial de Next.js App Router hasta dejar la app compilando, testeada con `Vitest` usando los datos reales de `docs/referencia/datos/` y funcionando localmente en modo `DATA_SOURCE=csv` (con soporte completo para `DATA_SOURCE=postgres`).

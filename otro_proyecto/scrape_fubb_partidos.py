#!/usr/bin/env python3
"""
Scraper de boxscores y parciales de la LUB 2026/2027 (fubb.org.uy/partido/<ID>).

Lee partidos_lub_26_27.csv, abre cada partido finalizado con Playwright,
intercepta las respuestas JSON del widget de Genius Sports y también extrae
tablas del DOM como respaldo. Guarda un JSON por partido (reanudable) y
genera CSVs consolidados + un Excel (.xlsx) si openpyxl está instalado.

Uso:
    python scrape_fubb_partidos.py --csv partidos_lub_26_27.csv --limit 2
    python scrape_fubb_partidos.py --csv partidos_lub_26_27.csv
"""

import argparse
import csv
import json
import re
import time
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def is_interesting_json_url(url: str) -> bool:
    u = url.lower()
    keywords = (
        "geniussports",
        "playbyplay",
        "boxscore",
        "fixture",
        "match",
        "game",
        "stats",
        "partido",
        "widget",
    )
    ignore_ext = (".png", ".jpg", ".jpeg", ".svg", ".webp", ".css", ".js", ".woff", ".woff2")
    if any(u.split("?")[0].endswith(ext) for ext in ignore_ext):
        return False
    return any(k in u for k in keywords)


def extract_dom_tables(page) -> list[dict[str, Any]]:
    """Extrae todas las tablas HTML visibles en la página del partido."""
    return page.evaluate(
        """() => {
            const tables = [];
            document.querySelectorAll('table').forEach((tbl, idx) => {
                const headers = Array.from(tbl.querySelectorAll('thead th, thead td'))
                    .map(el => el.innerText.trim());
                const rows = Array.from(tbl.querySelectorAll('tbody tr')).map(tr =>
                    Array.from(tr.querySelectorAll('th, td')).map(td => td.innerText.trim())
                );
                if (rows.length > 0) {
                    const caption = tbl.closest('section, .card, .boxscore, div')?.querySelector('h1,h2,h3,h4')?.innerText?.trim() || '';
                    tables.push({ index: idx, caption, headers, rows });
                }
            });
            return tables;
        }"""
    )


def extract_header_info(page) -> dict[str, Any]:
    """Intenta capturar título, parciales, árbitros y texto general de la cabecera."""
    return page.evaluate(
        """() => {
            const bodyText = document.body ? document.body.innerText : '';
            const scores = Array.from(document.querySelectorAll('[class*="quarter"], [class*="period"], [class*="score"]'))
                .map(el => el.innerText.trim())
                .filter(t => t && t.length < 120);
            return {
                title: document.title,
                h1: document.querySelector('h1')?.innerText?.trim() || '',
                score_fragments: Array.from(new Set(scores)).slice(0, 40),
                text_preview: bodyText.slice(0, 4000)
            };
        }"""
    )


def scrape_match(page, match_row: dict[str, str], out_raw_dir: Path, timeout_ms: int, wait_extra_s: float) -> dict[str, Any]:
    game_id = match_row["ID_Partido"]
    url = match_row["URL_Partido"].split("?")[0]
    raw_file = out_raw_dir / f"{game_id}.json"

    if raw_file.exists():
        print(f"  [SKIP] {game_id} ya existe en {raw_file.name}")
        with open(raw_file, "r", encoding="utf-8") as f:
            return json.load(f)

    captured_api: list[dict[str, Any]] = []

    def on_response(response):
        try:
            r_url = response.url
            if response.status != 200 or not is_interesting_json_url(r_url):
                return
            ctype = response.headers.get("content-type", "").lower()
            if "json" not in ctype and not r_url.lower().endswith(".json"):
                return
            data = response.json()
            captured_api.append({"url": r_url, "data": data})
        except Exception:
            pass

    page.on("response", on_response)
    error_msg = None
    dom_tables: list[dict[str, Any]] = []
    header_info: dict[str, Any] = {}

    try:
        print(f"  [GET] {url} ({match_row['Local']} vs {match_row['Visitante']})")
        page.goto(url, wait_until="networkidle", timeout=timeout_ms)
        time.sleep(wait_extra_s)
        # Esperar por si alguna tabla o widget tarda en hidratar
        try:
            page.wait_for_selector("table, [class*='boxscore'], [class*='game']", timeout=8000)
        except PlaywrightTimeoutError:
            pass
        dom_tables = extract_dom_tables(page)
        header_info = extract_header_info(page)
    except Exception as exc:
        error_msg = str(exc)
        print(f"  [ERR] {game_id}: {error_msg}")
    finally:
        page.remove_listener("response", on_response)

    payload = {
        "meta": match_row,
        "scraped_url": url,
        "error": error_msg,
        "api_responses_count": len(captured_api),
        "api_responses": captured_api,
        "dom_tables_count": len(dom_tables),
        "dom_tables": dom_tables,
        "header_info": header_info,
    }

    with open(raw_file, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"  [OK] {game_id}: {len(captured_api)} JSON API | {len(dom_tables)} tablas DOM")
    return payload


def build_exports(all_payloads: list[dict[str, Any]], out_dir: Path) -> None:
    summary_rows = []
    player_rows = []
    api_index_rows = []

    for p in all_payloads:
        meta = p.get("meta", {})
        game_id = meta.get("ID_Partido", "")
        summary_rows.append({
            "Fecha": meta.get("Fecha", ""),
            "ID_Partido": game_id,
            "Local": meta.get("Local", ""),
            "Visitante": meta.get("Visitante", ""),
            "Resultado": meta.get("Resultado_o_Hora", ""),
            "Sede": meta.get("Sede", ""),
            "URL_Partido": p.get("scraped_url", ""),
            "JSON_API_Capturados": p.get("api_responses_count", 0),
            "Tablas_DOM": p.get("dom_tables_count", 0),
            "Error": p.get("error") or "",
        })

        for idx, api_item in enumerate(p.get("api_responses", [])):
            api_index_rows.append({
                "ID_Partido": game_id,
                "Idx": idx,
                "API_URL": api_item.get("url", ""),
            })

        # Exportar filas de tablas DOM (respaldo universal si Genius cambia el esquema JSON)
        for tbl in p.get("dom_tables", []):
            headers = [clean_text(h) for h in tbl.get("headers", [])]
            caption = clean_text(tbl.get("caption", ""))
            for r_idx, row in enumerate(tbl.get("rows", [])):
                vals = [clean_text(v) for v in row]
                if not any(vals):
                    continue
                rec: dict[str, Any] = {
                    "ID_Partido": game_id,
                    "Fecha": meta.get("Fecha", ""),
                    "Local": meta.get("Local", ""),
                    "Visitante": meta.get("Visitante", ""),
                    "Tabla_Idx": tbl.get("index", 0),
                    "Tabla_Titulo": caption,
                    "Fila_Idx": r_idx,
                }
                for c_idx, val in enumerate(vals):
                    col_name = headers[c_idx] if c_idx < len(headers) and headers[c_idx] else f"Col_{c_idx + 1}"
                    # Evitar colisión de nombres duplicados
                    if col_name in rec:
                        col_name = f"{col_name}_{c_idx + 1}"
                    rec[col_name] = val
                player_rows.append(rec)

    def write_csv(filename: str, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        fieldnames: list[str] = []
        for r in rows:
            for k in r.keys():
                if k not in fieldnames:
                    fieldnames.append(k)
        path = out_dir / filename
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(rows)
        print(f"Escrito: {path} ({len(rows)} filas)")

    write_csv("resumen_extraccion_partidos.csv", summary_rows)
    write_csv("endpoints_api_detectados.csv", api_index_rows)
    write_csv("tablas_boxscore_dom.csv", player_rows)

    if HAS_PANDAS and summary_rows:
        xlsx_path = out_dir / "fubb_lub_26_27_partidos.xlsx"
        with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
            pd.DataFrame(summary_rows).to_excel(writer, sheet_name="Resumen", index=False)
            if api_index_rows:
                pd.DataFrame(api_index_rows).to_excel(writer, sheet_name="API_Endpoints", index=False)
            if player_rows:
                pd.DataFrame(player_rows).to_excel(writer, sheet_name="Tablas_DOM", index=False)
        print(f"Escrito: {xlsx_path}")


def main():
    parser = argparse.ArgumentParser(description="Extractor de partidos LUB 2026/2027 desde fubb.org.uy")
    parser.add_argument("--csv", default="partidos_lub_26_27.csv", help="Ruta al CSV con los links de partidos")
    parser.add_argument("--out", default="salida_fubb", help="Carpeta de salida")
    parser.add_argument("--limit", type=int, default=0, help="Límite de partidos a procesar (0 = todos)")
    parser.add_argument("--include-scheduled", action="store_true", help="Incluir partidos programados")
    parser.add_argument("--headed", action="store_true", help="Abrir ventana visible del navegador")
    parser.add_argument("--delay", type=float, default=1.5, help="Pausa en segundos entre partidos")
    parser.add_argument("--timeout", type=int, default=30000, help="Timeout de carga en milisegundos")
    args = parser.parse_args()

    csv_path = Path(args.csv)
    if not csv_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo CSV: {csv_path}")

    with open(csv_path, "r", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    if not args.include_scheduled:
        rows = [r for r in rows if r.get("Estado") == "Finalizado"]
    if args.limit > 0:
        rows = rows[: args.limit]

    out_dir = Path(args.out)
    out_raw_dir = out_dir / "raw_json"
    out_raw_dir.mkdir(parents=True, exist_ok=True)

    print(f"Partidos a procesar: {len(rows)} | Salida: {out_dir.resolve()}")
    all_payloads: list[dict[str, Any]] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not args.headed)
        context = browser.new_context(
            locale="es-UY",
            viewport={"width": 1366, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        for idx, row in enumerate(rows, 1):
            print(f"[{idx}/{len(rows)}] Partido {row['ID_Partido']}")
            payload = scrape_match(page, row, out_raw_dir, args.timeout, wait_extra_s=2.0)
            all_payloads.append(payload)
            if idx < len(rows):
                time.sleep(args.delay)

        browser.close()

    build_exports(all_payloads, out_dir)
    print("\nListo. Revisá raw_json/ para los JSON completos de cada partido y los CSV/XLSX consolidados.")


if __name__ == "__main__":
    main()
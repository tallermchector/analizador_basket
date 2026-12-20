#!/usr/bin/env python3
"""
Paso 5: Orquestador maestro del flujo completo de Scouting LUB 26/27.

Ejecuta en orden:
  1. 01_descargar_base.py      -> Descarga/actualiza JSON y CSVs base + Excel (salvo --skip-download)
  2. 02_analitica_pbp.py       -> Reconstruye quintetos (sin GT), clutch, ATO, duplas y splits asistidos
  3. 03_zonificacion_tiros.py  -> Clasifica tiros en 5 zonas FIBA y benchmarks LUB (equipos y jugadores)
  4. 04_reporte_scouting.py    -> Genera fichas colectivas con mapa de zonas SVG y claves tácticas
  5. generar_ficha_jugador.py  -> (Con --con-jugadores o --partido) Fichas individuales enriquecidas

Ejemplos de uso:
    # Actualizar liga y generar paquete pre-partido completo (autoscouting + rival + jugadores):
    python 05_ejecutar_pipeline.py --equipo "GOES" --rival "PEÑAROL" --con-jugadores

    # Reprocesar solo con JSON locales ya descargados (sin internet):
    python 05_ejecutar_pipeline.py --only-local --equipo "TODOS"

    # Regenerar analítica y reportes sin volver a correr el paso 01:
    python 05_ejecutar_pipeline.py --skip-download --equipo "GOES" --rival "PEÑAROL" --con-jugadores

    # Generar paquete post-partido para un ID_Partido puntual:
    python 05_ejecutar_pipeline.py --skip-download --partido 2919705
"""

import argparse
import html
import subprocess
import sys
from pathlib import Path

from lub_utils import slugify


def run_step(script_name: str, args_list: list[str], base_dir: Path) -> None:
    script_path = base_dir / script_name
    if not script_path.exists():
        raise FileNotFoundError(f"No se encontró el script requerido: {script_path}")

    cmd = [sys.executable, str(script_path)] + args_list
    print(f"\n{'=' * 68}\nEJECUTANDO: {' '.join(cmd)}\n{'=' * 68}")
    res = subprocess.run(cmd, check=False)
    if res.returncode != 0:
        raise SystemExit(f"[ERROR] Falló {script_name} con código de salida {res.returncode}")


def write_prematch_index(equipo: str, rival: str, out_dir: Path, with_players: bool) -> Path:
    eq_file = f"scouting_equipo_{slugify(equipo)}.html"
    rv_file = f"scouting_equipo_{slugify(rival)}.html"
    note_pl = (
        "Cada jugador de la tabla de rotación enlaza directamente a su ficha individual en <code>jugadores/</code>."
        if with_players
        else "Ejecutá con <code>--con-jugadores</code> para generar también las fichas individuales enlazadas."
    )
    doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Paquete Pre-Partido: {html.escape(equipo)} vs. {html.escape(rival)} — LUB 26/27</title>
<style>
body {{ font-family: system-ui, -apple-system, sans-serif; max-width: 820px; margin: 0 auto; padding: 36px 24px 60px; color: #111827; }}
h1 {{ font-size: 32px; margin: 0 0 6px; }}
p.sub {{ color: #475569; margin: 0 0 24px; border-bottom: 3px solid #0F3578; padding-bottom: 10px; }}
.cards {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
.card {{ display: block; border: 1px solid #DCE2EA; border-top: 4px solid #0F3578; background: #F8FAFC; padding: 18px 20px; text-decoration: none; color: inherit; }}
.card.rival {{ border-top-color: #B91C1C; }}
.card:hover {{ background: #EFF6FF; }}
.card .tag {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: #64748B; }}
.card .name {{ font-size: 22px; font-weight: 700; margin: 4px 0 6px; color: #0F3578; }}
.card.rival .name {{ color: #B91C1C; }}
.card p {{ margin: 0; font-size: 13.5px; color: #334155; }}
.note {{ font-size: 12.5px; color: #64748B; margin-top: 18px; }}
@media (max-width: 640px) {{ .cards {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
  <h1>Paquete Pre-Partido: {html.escape(equipo)} vs. {html.escape(rival)}</h1>
  <p class="sub">Liga Uruguaya de Básquetbol 2026/2027 · Scouting colectivo e individual</p>
  <div class="cards">
    <a class="card" href="{eq_file}">
      <div class="tag">Autoscouting</div>
      <div class="name">{html.escape(equipo)}</div>
      <p>Four Factors, zonas FIBA vs LUB, quintetos sin garbage time, ATO y rotación.</p>
    </a>
    <a class="card rival" href="{rv_file}">
      <div class="tag">Scouting del rival</div>
      <div class="name">{html.escape(rival)}</div>
      <p>Claves tácticas, zonas calientes/frías, quintetos más usados y duplas de asistencia.</p>
    </a>
  </div>
  <p class="note">{note_pl}</p>
</body>
</html>"""
    idx_path = out_dir / f"index_scouting_{slugify(equipo)}_vs_{slugify(rival)}.html"
    idx_path.write_text(doc, encoding="utf-8")
    print(f"[05] Índice pre-partido generado: {idx_path}")
    return idx_path


def main():
    parser = argparse.ArgumentParser(description="Orquestador completo del pipeline LUB 26/27")
    parser.add_argument("--csv", default="partidos_lub_26_27.csv", help="CSV maestro de partidos")
    parser.add_argument("--data-dir", default="salida_fubb", help="Carpeta de datos procesados")
    parser.add_argument("--out-dir", default="reportes_scouting", help="Carpeta de reportes HTML")
    parser.add_argument("--only-local", action="store_true", help="No descarga de internet; usa raw_json/")
    parser.add_argument("--skip-download", action="store_true", help="Saltea el Paso 01 y usa los CSV ya generados")
    parser.add_argument("--no-excel", action="store_true", help="No generar lub_26_27_completo.xlsx en el Paso 01")
    parser.add_argument("--equipo", default="TODOS", help="Tu equipo (o TODOS)")
    parser.add_argument("--rival", default=None, help="Próximo rival para generar su scouting")
    parser.add_argument("--con-jugadores", action="store_true", help="Genera también las fichas individuales enlazadas")
    parser.add_argument("--min-pj", type=int, default=1, help="Partidos mínimos para generar ficha individual")
    parser.add_argument("--partido", type=int, default=None, help="Modo post-partido: genera paquete para un ID_Partido")
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Descarga y tablas base
    if not args.skip_download:
        step1_args = ["--csv", args.csv, "--out", args.data_dir]
        if args.only_local:
            step1_args.append("--only-local")
        if args.no_excel:
            step1_args.append("--no-excel")
        run_step("01_descargar_base.py", step1_args, base_dir)

    # 2. Analítica Play-by-Play (Quintetos sin GT, Clutch, ATO, Asistencias, Splits)
    run_step("02_analitica_pbp.py", ["--dir", args.data_dir], base_dir)

    # 3. Zonificación espacial de tiros FIBA (Benchmark, Equipos y Jugadores)
    run_step("03_zonificacion_tiros.py", ["--dir", args.data_dir], base_dir)

    # Modo post-partido puntual (--partido <ID>)
    if args.partido is not None:
        post_dir = out_dir / f"partido_{args.partido}"
        run_step(
            "generar_ficha_jugador.py",
            ["--dir", args.data_dir, "--out", str(post_dir), "--partido", str(args.partido)],
            base_dir,
        )
        print(f"\n[OK] Paquete post-partido listo en: {post_dir.resolve()}")
        return

    # 4. Reportes colectivos de equipo (Autoscouting + Rival)
    targets = [args.equipo]
    if args.rival and args.rival.upper() != args.equipo.upper():
        targets.append(args.rival)

    for tm in targets:
        # 5. Si se pidieron fichas individuales, generarlas primero para validar los enlaces en la ficha colectiva
        if args.con_jugadores and (base_dir / "generar_ficha_jugador.py").exists():
            run_step(
                "generar_ficha_jugador.py",
                [
                    "--dir", args.data_dir,
                    "--out", str(out_dir / "jugadores"),
                    "--equipo", tm,
                    "--min-pj", str(args.min_pj),
                ],
                base_dir,
            )

        step4_args = ["--dir", args.data_dir, "--out", args.out_dir, "--equipo", tm]
        if args.con_jugadores:
            step4_args.append("--links-jugadores")
        run_step("04_reporte_scouting.py", step4_args, base_dir)

    if args.rival and args.equipo.upper() != "TODOS" and args.rival.upper() != args.equipo.upper():
        write_prematch_index(args.equipo, args.rival, out_dir, with_players=args.con_jugadores)

    print(f"\n[OK] Pipeline finalizado. Reportes disponibles en: {out_dir.resolve()}")


if __name__ == "__main__":
    main()

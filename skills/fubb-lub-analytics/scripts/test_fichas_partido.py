#!/usr/bin/env python3
"""
Script de testeo: genera la ficha HTML/PDF completa de cada jugador que disputó
el partido https://www.fubb.org.uy/partido/2919705 (GOES 102-91 D SPORTING, 14/12).

Es 100% independiente (no requiere otros .py) y detecta automáticamente si los CSV
están en la carpeta actual (.) o en ./salida_fubb.

Uso:
    python test_fichas_partido_2919705.py
    python test_fichas_partido_2919705.py --partido 2919705 --dir . --out test_2919705
"""

import argparse
import html
import re
from pathlib import Path

import numpy as np
import pandas as pd


def parse_min(v) -> float:
    if pd.isna(v):
        return 0.0
    s = str(v).strip()
    if ":" in s:
        a, b = s.split(":", 1)
        try:
            return float(a) + float(b) / 60.0
        except ValueError:
            return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def sort_fecha_key(fecha_str: str) -> tuple[int, int]:
    parts = str(fecha_str).strip().split(".")
    d = int(parts[0]) if parts and parts[0].isdigit() else 1
    m = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 10
    if m == 1:
        m = 10
    return (m, d)


def slugify(text: str) -> str:
    s = text.lower().strip()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ñ", "n")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def norm_last(full_name: str) -> str:
    parts = str(full_name).strip().upper().split()
    return parts[-1] if parts else ""


def match_player_rows(df: pd.DataFrame, team: str, player: str, cam_str: str) -> pd.DataFrame:
    """Cruza nombres completos de boxscore contra abreviados ('J. HUDSON') en shot_chart/pbp."""
    last = norm_last(player)
    ini = str(player).strip().upper()[:1]
    sub = df[df["Equipo"] == team].copy()
    j_up = sub["Jugador"].fillna("").str.upper()

    out = pd.DataFrame(columns=df.columns)
    if cam_str.isdigit():
        cam_int = int(cam_str)
        out = sub[(sub["Camiseta"].fillna(-1).astype(int) == cam_int) & j_up.str.endswith(last)]
    if out.empty:
        out = sub[j_up.str.startswith(ini + ".") & j_up.str.endswith(last)]
    if out.empty:
        out = sub[j_up.str.endswith(last)]
    return out.copy()


def build_court_svg(shots_season: pd.DataFrame, game_id: int) -> tuple[str, int, int, int]:
    cw, ch, cx0, cy0 = 490.0, 456.0, 115.0, 18.0

    def map_pt(x_val: float, y_val: float) -> tuple[float, float]:
        if x_val > 50:
            xf, yf = 100.0 - x_val, 100.0 - y_val
        else:
            xf, yf = x_val, y_val
        return cx0 + (yf / 100.0) * cw, cy0 + ch - (xf / 50.0) * ch

    def mx(ym: float) -> float:
        return cx0 + (ym / 15.0) * cw

    def my(xm: float) -> float:
        return cy0 + ch - (xm / 14.0) * ch

    bx, by = mx(7.5), my(1.575)
    r3x, r3y = (6.75 / 15.0) * cw, (6.75 / 14.0) * ch
    arc_y = my(2.99)
    cl, cr = mx(0.9), mx(14.1)
    px1, px2, pyt = mx(5.05), mx(9.95), my(5.8)
    rftx, rfty = (1.8 / 15.0) * cw, (1.8 / 14.0) * ch

    other_miss, other_make, game_marks = [], [], []
    made_tot, miss_tot, game_cnt = 0, 0, 0

    for _, r in shots_season.iterrows():
        sx, sy = map_pt(float(r["X"]), float(r["Y"]))
        sx = max(cx0 + 5, min(cx0 + cw - 5, sx))
        sy = max(cy0 + 5, min(cy0 + ch - 5, sy))
        is_game = int(r["ID_Partido"]) == int(game_id)
        is_make = int(r["Anotado"]) == 1
        if is_make:
            made_tot += 1
        else:
            miss_tot += 1

        if is_game:
            game_cnt += 1
            if is_make:
                game_marks.append(
                    f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="7.5" fill="#0F3578" stroke="#FACC15" stroke-width="2.2"/>'
                )
            else:
                game_marks.append(
                    f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="6.8" fill="#B91C1C" stroke="#0E1117" stroke-width="1.6"/>'
                )
        else:
            if is_make:
                other_make.append(
                    f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="4.0" fill="#0F3578" fill-opacity="0.38"/>'
                )
            else:
                other_miss.append(
                    f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="3.4" fill="#B91C1C" fill-opacity="0.18"/>'
                )

    svg = f"""<svg viewBox="0 0 720 520" width="100%" role="img" aria-label="Mapa de tiros del partido y temporada">
  <rect x="{cx0}" y="{cy0}" width="{cw}" height="{ch}" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.4"/>
  <rect x="{px1:.1f}" y="{pyt:.1f}" width="{px2-px1:.1f}" height="{cy0+ch-pyt:.1f}" fill="#EEF2F7" stroke="#94A3B8" stroke-width="1.2"/>
  <path d="M {bx-rftx:.1f} {pyt:.1f} A {rftx:.1f} {rfty:.1f} 0 0 1 {bx+rftx:.1f} {pyt:.1f}" fill="none" stroke="#94A3B8" stroke-width="1.2"/>
  <line x1="{cl:.1f}" y1="{cy0+ch:.1f}" x2="{cl:.1f}" y2="{arc_y:.1f}" stroke="#64748B" stroke-width="1.4"/>
  <line x1="{cr:.1f}" y1="{cy0+ch:.1f}" x2="{cr:.1f}" y2="{arc_y:.1f}" stroke="#64748B" stroke-width="1.4"/>
  <path d="M {cl:.1f} {arc_y:.1f} A {r3x:.1f} {r3y:.1f} 0 0 1 {cr:.1f} {arc_y:.1f}" fill="none" stroke="#64748B" stroke-width="1.4"/>
  <line x1="{bx-28:.1f}" y1="{my(1.2):.1f}" x2="{bx+28:.1f}" y2="{my(1.2):.1f}" stroke="#0E1117" stroke-width="2.4"/>
  <circle cx="{bx:.1f}" cy="{by:.1f}" r="7.5" fill="none" stroke="#B91C1C" stroke-width="2"/>
  {''.join(other_miss)}
  {''.join(other_make)}
  {''.join(game_marks)}
  <circle cx="130" cy="498" r="6" fill="#0F3578" stroke="#FACC15" stroke-width="2"/>
  <text x="142" y="503" font-family="Inter, sans-serif" font-size="12.5" fill="#0E1117">Convertido partido {game_id}</text>
  <circle cx="330" cy="498" r="5.5" fill="#B91C1C" stroke="#0E1117" stroke-width="1.4"/>
  <text x="342" y="503" font-family="Inter, sans-serif" font-size="12.5" fill="#0E1117">Errado partido {game_id}</text>
  <circle cx="510" cy="498" r="4" fill="#0F3578" fill-opacity="0.4"/>
  <text x="520" y="503" font-family="Inter, sans-serif" font-size="12.5" fill="#475569">Resto temp. ({made_tot}/{made_tot+miss_tot})</text>
</svg>"""
    return svg, made_tot, miss_tot, game_cnt


def resolve_data_dir(user_dir: str | None) -> Path:
    candidates = []
    if user_dir:
        candidates.append(Path(user_dir))
    candidates.extend([Path("."), Path("salida_fubb")])
    for c in candidates:
        if (c / "boxscore_jugadores.csv").exists() and (c / "shot_chart.csv").exists():
            return c
    raise FileNotFoundError(
        "No se encontraron los CSV (boxscore_jugadores.csv, shot_chart.csv, pbp.csv, equipos_por_partido.csv). "
        "Indicá la carpeta con --dir."
    )


def main():
    parser = argparse.ArgumentParser(description="Testeo: genera fichas completas de un solo partido LUB 26/27")
    parser.add_argument("--partido", type=int, default=2919705, help="ID_Partido (default: 2919705)")
    parser.add_argument("--dir", default=None, help="Carpeta con los CSV (autodetecta . o ./salida_fubb)")
    parser.add_argument("--out", default="test_partido_2919705", help="Carpeta de salida")
    args = parser.parse_args()

    data_dir = resolve_data_dir(args.dir)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"Usando datos desde: {data_dir.resolve()}")

    part = pd.read_csv(data_dir / "partidos.csv", dtype={"Fecha": str})
    jug = pd.read_csv(data_dir / "boxscore_jugadores.csv", dtype={"Fecha": str})
    eq = pd.read_csv(data_dir / "equipos_por_partido.csv", dtype={"Fecha": str})
    sc = pd.read_csv(data_dir / "shot_chart.csv", dtype={"Fecha": str})
    pbp = pd.read_csv(data_dir / "pbp.csv")

    p_meta = part[part["ID_Partido"] == args.partido]
    if p_meta.empty:
        raise SystemExit(f"No se encontró el partido {args.partido} en partidos.csv")
    pm = p_meta.iloc[0]
    match_title = f"{pm['Local']} {int(pm['PTS_Local'])} – {int(pm['PTS_Visitante'])} {pm['Visitante']}"

    jug["MIN_n"] = jug["MIN"].apply(parse_min)
    jug["sk"] = jug["Fecha"].apply(sort_fecha_key)

    pbp_s = pbp.sort_values(["ID_Partido", "ActionNumber"]).reset_index(drop=True)
    pbp_s["next_accion"] = pbp_s.groupby("ID_Partido")["Accion"].shift(-1)
    pbp_s["next_equipo"] = pbp_s.groupby("ID_Partido")["Equipo"].shift(-1)
    pbp_s["abs_v"] = pd.to_numeric(pbp_s["Ventaja"], errors="coerce").abs().fillna(0.0)
    pbp_s["is_gt"] = (pbp_s["Periodo"] == 4) & (pbp_s["abs_v"] > 20)

    # Filter players who actually played in this match
    game_players = jug[(jug["ID_Partido"] == args.partido) & (jug["MIN_n"] > 0)].copy()
    game_players = game_players.sort_values(["Equipo", "PTS"], ascending=[True, False])

    index_items = {pm["Local"]: [], pm["Visitante"]: []}

    for _, row_g in game_players.iterrows():
        player = str(row_g["Jugador"])
        team = str(row_g["Equipo"])
        cam_str = str(int(row_g["Camiseta"])) if pd.notna(row_g["Camiseta"]) else "—"
        pos_str = str(row_g["Posicion"]) if pd.notna(row_g["Posicion"]) else "—"

        grp = jug[(jug["Jugador"] == player) & (jug["Equipo"] == team) & (jug["MIN_n"] > 0)].sort_values("sk")
        pj = len(grp)
        tmin = grp["MIN_n"].sum()
        pts = int(grp["PTS"].sum())
        fgm, fga = int(grp["FGM"].sum()), int(grp["FGA"].sum())
        p2m, p2a = int(grp["2PM"].sum()), int(grp["2PA"].sum())
        p3m, p3a = int(grp["3PM"].sum()), int(grp["3PA"].sum())
        ftm, fta = int(grp["FTM"].sum()), int(grp["FTA"].sum())
        reb, ast, tov = int(grp["REB"].sum()), int(grp["AST"].sum()), int(grp["TOV"].sum())
        rob, tap, eff = int(grp["ROB"].sum()), int(grp["TAP"].sum()), int(grp["EFF"].sum())

        efg = (fgm + 0.5 * p3m) / fga * 100 if fga else 0.0
        ts = pts / (2 * (fga + 0.44 * fta)) * 100 if (fga + 0.44 * fta) else 0.0
        ftr = fta / fga * 100 if fga else 0.0
        tpar = p3a / fga * 100 if fga else 0.0
        tov_pct = tov / (fga + 0.44 * fta + tov) * 100 if (fga + 0.44 * fta + tov) else 0.0
        ppt = pts / fga if fga else 0.0
        ast_bp = ast / tov if tov else float(ast)

        l5 = grp.tail(5)
        l5_p2 = l5["2PM"].sum() / l5["2PA"].sum() * 100 if l5["2PA"].sum() else 0.0
        l5_p3 = l5["3PM"].sum() / l5["3PA"].sum() * 100 if l5["3PA"].sum() else 0.0
        l5_tl = l5["FTM"].sum() / l5["FTA"].sum() * 100 if l5["FTA"].sum() else 0.0

        # Shot chart matched properly (abbreviated names!)
        p_shots = match_player_rows(sc, team, player, cam_str)
        court_svg, made_tot, miss_tot, game_shot_cnt = build_court_svg(p_shots, args.partido)

        # Assisted vs unassisted (excluding Q4 garbage time |Ventaja|>20)
        p_pbp = match_player_rows(pbp_s[pbp_s["Accion"].isin(["2pt", "3pt"])], team, player, cam_str)
        p_pbp_clean = p_pbp[~p_pbp["is_gt"]]
        gt_excl = len(p_pbp) - len(p_pbp_clean)
        made_clean = p_pbp_clean[p_pbp_clean["Exito"] == 1]

        def as_split(acc):
            sub = made_clean[made_clean["Accion"] == acc]
            tot = len(sub)
            asist = int(((sub["next_accion"] == "assist") & (sub["next_equipo"] == team)).sum())
            return tot, asist, (asist / tot * 100 if tot else 0.0)

        m2_tot, m2_as, m2_pct = as_split("2pt")
        m3_tot, m3_as, m3_pct = as_split("3pt")

        # Records
        def rec(col):
            r = grp.loc[grp[col].idxmax()]
            return int(r[col]), str(r["Rival"])

        recs = [("Puntos", *rec("PTS")), ("Triples", *rec("3PM")), ("Rebotes", *rec("REB")), ("Asistencias", *rec("AST")), ("Valoración", *rec("EFF"))]

        fname = f"ficha_{slugify(team)}_{slugify(player)}.html"
        doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(player)} — Partido {args.partido}</title>
<style>
:root {{ --ink:#111827; --ink2:#334155; --mute:#475569; --hair:#DCE2EA; --accent:#0F3578; --accent2:#B91C1C; }}
body {{ font-family: system-ui, -apple-system, sans-serif; color: var(--ink); max-width: 900px; margin: 0 auto; padding: 36px 24px 64px; line-height: 1.5; }}
a.back {{ font-size: 13px; color: var(--accent); text-decoration: none; }}
h1 {{ font-size: 40px; margin: 8px 0 4px; letter-spacing: -0.02em; }}
.sub {{ color: var(--mute); font-size: 15px; margin: 0 0 16px; border-bottom: 3px solid var(--accent); padding-bottom: 12px; }}
h2 {{ font-size: 20px; margin: 32px 0 10px; border-bottom: 1px solid var(--hair); padding-bottom: 4px; }}
table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
th, td {{ padding: 8px 8px 8px 0; border-bottom: 1px solid var(--hair); text-align: left; }}
th.num, td.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
th {{ font-size: 12px; color: var(--mute); border-bottom: 2px solid var(--ink); }}
tr.hl td {{ background: #F1F5F9; font-weight: 600; }}
.grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 28px; }}
.note {{ font-size: 12.5px; color: var(--mute); margin-top: 6px; }}
@media (max-width: 700px) {{ .grid2 {{ grid-template-columns: 1fr; }} }}
@media print {{ a.back {{ display:none; }} body {{ padding: 10px; }} h2, figure, table {{ break-inside: avoid; }} }}
</style>
</head>
<body>
  <a class="back" href="index_partido_{args.partido}.html">← Volver al índice del partido {args.partido}</a>
  <h1>{html.escape(player)}</h1>
  <p class="sub">{html.escape(team)} · Pos: {html.escape(pos_str)} · Dorsal #{html.escape(cam_str)} · Partido {args.partido}: {html.escape(match_title)}</p>

  <h2>Este partido vs. Temporada vs. Últimos 5 y Per-40</h2>
  <table>
    <thead><tr><th>Tramo</th><th class="num">PJ</th><th class="num">MIN</th><th class="num">PTS</th><th class="num">2P%</th><th class="num">3P%</th><th class="num">TL%</th><th class="num">REB</th><th class="num">AST</th><th class="num">TOV</th><th class="num">EFF</th></tr></thead>
    <tbody>
      <tr class="hl">
        <td>Partido {args.partido}</td><td class="num">1</td><td class="num">{html.escape(str(row_g['MIN']))}</td><td class="num">{int(row_g['PTS'])}</td>
        <td class="num">{row_g['2PM']}/{row_g['2PA']}</td><td class="num">{row_g['3PM']}/{row_g['3PA']}</td><td class="num">{row_g['FTM']}/{row_g['FTA']}</td>
        <td class="num">{int(row_g['REB'])}</td><td class="num">{int(row_g['AST'])}</td><td class="num">{int(row_g['TOV'])}</td><td class="num">{int(row_g['EFF'])}</td>
      </tr>
      <tr>
        <td>Temporada</td><td class="num">{pj}</td><td class="num">{tmin/pj:.1f}</td><td class="num">{pts/pj:.1f}</td>
        <td class="num">{p2m/p2a*100 if p2a else 0:.1f}%</td><td class="num">{p3m/p3a*100 if p3a else 0:.1f}%</td><td class="num">{ftm/fta*100 if fta else 0:.1f}%</td>
        <td class="num">{reb/pj:.1f}</td><td class="num">{ast/pj:.1f}</td><td class="num">{tov/pj:.1f}</td><td class="num">{eff/pj:.1f}</td>
      </tr>
      <tr>
        <td>Últimos 5 PJ</td><td class="num">{len(l5)}</td><td class="num">{l5['MIN_n'].mean():.1f}</td><td class="num">{l5['PTS'].mean():.1f}</td>
        <td class="num">{l5_p2:.1f}%</td><td class="num">{l5_p3:.1f}%</td><td class="num">{l5_tl:.1f}%</td>
        <td class="num">{l5['REB'].mean():.1f}</td><td class="num">{l5['AST'].mean():.1f}</td><td class="num">{l5['TOV'].mean():.1f}</td><td class="num">{l5['EFF'].mean():.1f}</td>
      </tr>
      <tr>
        <td>Per-40 min</td><td class="num">—</td><td class="num">40,0</td><td class="num">{pts/tmin*40:.1f}</td>
        <td class="num">—</td><td class="num">—</td><td class="num">—</td>
        <td class="num">{reb/tmin*40:.1f}</td><td class="num">{ast/tmin*40:.1f}</td><td class="num">{tov/tmin*40:.1f}</td><td class="num">{eff/tmin*40:.1f}</td>
      </tr>
    </tbody>
  </table>

  <h2>Avanzadas, tiro asistido y récords</h2>
  <div class="grid2">
    <table>
      <thead><tr><th>Métrica temporada</th><th class="num">Valor</th></tr></thead>
      <tbody>
        <tr><td>eFG% / TS%</td><td class="num">{efg:.1f}% / {ts:.1f}%</td></tr>
        <tr><td>FTr / 3PAr</td><td class="num">{ftr:.1f} / {tpar:.1f}%</td></tr>
        <tr><td>TOV% / AST:BP</td><td class="num">{tov_pct:.1f}% / {ast_bp:.2f}</td></tr>
        <tr><td>PPT (pts por TC)</td><td class="num">{ppt:.2f}</td></tr>
        <tr><td>2P asistidos (sin GT)</td><td class="num">{m2_as}/{m2_tot} ({m2_pct:.1f}%)</td></tr>
        <tr><td>3P asistidos (sin GT)</td><td class="num">{m3_as}/{m3_tot} ({m3_pct:.1f}%)</td></tr>
      </tbody>
    </table>
    <table>
      <thead><tr><th>Récord en un partido</th><th class="num">Valor</th><th>Rival</th></tr></thead>
      <tbody>
        {''.join(f'<tr><td>{m}</td><td class="num">{v}</td><td>{html.escape(rv)}</td></tr>' for m, v, rv in recs)}
      </tbody>
    </table>
  </div>
  <p class="note">Filtro de <em>garbage time</em> (Q4 con |Ventaja| &gt; 20): {gt_excl} tiros excluidos del cálculo asistido/creado.</p>

  <h2>Mapa de tiros en media cancha FIBA</h2>
  <figure style="margin:0;">
    {court_svg}
    <figcaption class="note">Destacados: <strong>{game_shot_cnt} tiros</strong> en el partido {args.partido}. Fondo tenue: resto de la temporada ({made_tot} convertidos de {made_tot+miss_tot} intentos totales).</figcaption>
  </figure>
</body>
</html>"""
        (out_dir / fname).write_text(doc, encoding="utf-8")
        index_items.setdefault(team, []).append(
            (fname, cam_str, player, str(row_g["MIN"]), int(row_g["PTS"]), int(row_g["REB"]), int(row_g["AST"]), int(row_g["EFF"]), game_shot_cnt, made_tot + miss_tot)
        )
        print(f"OK | {team:11s} | #{cam_str:>2s} {player:22s} | tiros partido: {game_shot_cnt:2d} | tiros temp: {made_tot+miss_tot:3d} -> {fname}")

    # Write clean index page
    sec_html = ""
    for t_name, items in index_items.items():
        rows_h = "".join(
            f'<tr><td class="num">#{c}</td><td><a href="{fn}"><strong>{html.escape(pl)}</strong></a></td>'
            f'<td class="num">{mn}</td><td class="num">{pt}</td><td class="num">{rb}</td><td class="num">{as_}</td>'
            f'<td class="num">{ef}</td><td class="num">{gs}/{ts_}</td></tr>'
            for fn, c, pl, mn, pt, rb, as_, ef, gs, ts_ in items
        )
        sec_html += f"""<h2>{html.escape(t_name)}</h2>
        <table>
          <thead><tr><th class="num">#</th><th>Jugador</th><th class="num">MIN</th><th class="num">PTS</th><th class="num">REB</th><th class="num">AST</th><th class="num">EFF</th><th class="num">Tiros P/T</th></tr></thead>
          <tbody>{rows_h}</tbody>
        </table>"""

    idx_doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Fichas Partido {args.partido} — {html.escape(match_title)}</title>
<style>
body {{ font-family: system-ui, -apple-system, sans-serif; max-width: 860px; margin: 0 auto; padding: 36px 24px 64px; color: #111827; }}
h1 {{ font-size: 34px; margin: 0 0 6px; }}
p.sub {{ color: #475569; margin: 0 0 24px; border-bottom: 3px solid #0F3578; padding-bottom: 12px; }}
h2 {{ font-size: 20px; margin: 28px 0 8px; color: #0F3578; }}
table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
th, td {{ padding: 8px 8px 8px 0; border-bottom: 1px solid #DCE2EA; text-align: left; }}
th.num, td.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
a {{ color: #0F3578; text-decoration: none; }}
a:hover {{ text-decoration: underline; }}
</style>
</head>
<body>
  <h1>{html.escape(match_title)}</h1>
  <p class="sub">Partido {args.partido} · {html.escape(str(pm['Fecha']))} · Sede: {html.escape(str(pm['Sede']))} · {len(game_players)} fichas generadas</p>
  {sec_html}
</body>
</html>"""
    idx_path = out_dir / f"index_partido_{args.partido}.html"
    idx_path.write_text(idx_doc, encoding="utf-8")
    print(f"\nÍndice generado: {idx_path} ({len(game_players)} fichas de jugadores)")


if __name__ == "__main__":
    main()

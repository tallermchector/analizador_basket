#!/usr/bin/env python3
"""
Generador enriquecido de fichas individuales de scouting (100% datos reales LUB 26/27).

Combina el estilo editorial Basketmática con los resultados de los pasos 01–03:
  - Promedios Temporada, Últimos 5 PJ, Per-40 min (y fila destacada del partido en modo --partido)
  - Métricas avanzadas (eFG%, TS%, FTr, 3PAr, TOV%, AST/BP, PPT, PP2P/PP3P/PPFT, AST%, ORB%/DRB%/TRB%)
  - Splits de tiro asistido vs. creado solo (sin garbage time Q4 |Ventaja| > 20)
  - Perfil por 5 zonas FIBA vs. promedio de la LUB (desde zonas_por_jugador.csv)
  - Conexiones de asistencia: quién lo asiste y a quién asiste (desde conexiones_asistencias.csv)
  - Mapa de tiros SVG en media cancha FIBA (con opción de destacar un partido puntual)
  - Récords de temporada, FODA automático y perfiles similares en la LUB 26/27

Modos de uso:
    python generar_ficha_jugador.py --jugador "Ja'heim Hudson"
    python generar_ficha_jugador.py --equipo "GOES" --out reportes_scouting/jugadores
    python generar_ficha_jugador.py --partido 2919705 --out reportes_scouting/partido_2919705
"""

import argparse
import html
from pathlib import Path

import numpy as np
import pandas as pd

from lub_utils import (
    build_player_court_svg,
    match_player_rows,
    parse_min,
    player_card_filename,
    resolve_data_dir,
    slugify,
    sort_fecha_key,
)


def load_tables(data_dir: Path) -> dict[str, pd.DataFrame | None]:
    jug = pd.read_csv(data_dir / "boxscore_jugadores.csv", dtype={"Fecha": str})
    eq = pd.read_csv(data_dir / "equipos_por_partido.csv", dtype={"Fecha": str})
    sc = pd.read_csv(data_dir / "shot_chart.csv", dtype={"Fecha": str})
    pbp = pd.read_csv(data_dir / "pbp.csv") if (data_dir / "pbp.csv").exists() else pd.DataFrame()
    part = pd.read_csv(data_dir / "partidos.csv", dtype={"Fecha": str}) if (data_dir / "partidos.csv").exists() else pd.DataFrame()

    # Tablas opcionales enriquecidas generadas por pasos 02 y 03
    zonas_pl = pd.read_csv(data_dir / "zonas_por_jugador.csv") if (data_dir / "zonas_por_jugador.csv").exists() else None
    conex = pd.read_csv(data_dir / "conexiones_asistencias.csv") if (data_dir / "conexiones_asistencias.csv").exists() else None
    ast_pl = pd.read_csv(data_dir / "tiros_asistidos_jugador.csv") if (data_dir / "tiros_asistidos_jugador.csv").exists() else None

    jug["MIN_n"] = jug["MIN"].apply(parse_min)
    jug["sk"] = jug["Fecha"].apply(sort_fecha_key)

    pbp_s = pd.DataFrame()
    if ast_pl is None and not pbp.empty:
        pbp_s = pbp.sort_values(["ID_Partido", "ActionNumber"]).reset_index(drop=True)
        pbp_s["next_accion"] = pbp_s.groupby("ID_Partido")["Accion"].shift(-1)
        pbp_s["next_equipo"] = pbp_s.groupby("ID_Partido")["Equipo"].shift(-1)
        pbp_s["abs_v"] = pd.to_numeric(pbp_s["Ventaja"], errors="coerce").abs().fillna(0.0)
        pbp_s["is_gt"] = (pbp_s["Periodo"] == 4) & (pbp_s["abs_v"] > 20)

    # Tabla resumen de liga para similitud (mín. 3 PJ; si hay muestra amplia, >= 5 PJ)
    played = jug[jug["MIN_n"] > 0]
    max_pj = int(played.groupby(["Jugador", "Equipo"]).size().max()) if not played.empty else 0
    sim_min_pj = 5 if max_pj >= 8 else 1

    league_rows = []
    for (name, team), grp in played.groupby(["Jugador", "Equipo"]):
        pj = len(grp)
        if pj < sim_min_pj:
            continue
        tmin = grp["MIN_n"].sum()
        fga = grp["FGA"].sum()
        p2m, p2a = grp["2PM"].sum(), grp["2PA"].sum()
        p3m, p3a = grp["3PM"].sum(), grp["3PA"].sum()
        fta = grp["FTA"].sum()
        pts = grp["PTS"].sum()
        ast, tov = grp["AST"].sum(), grp["TOV"].sum()
        reb = grp["REB"].sum()
        eff = grp["EFF"].sum()
        league_rows.append({
            "Jugador": name,
            "Equipo": team,
            "PJ": pj,
            "MIN": tmin / pj,
            "PTS_40": pts / tmin * 40 if tmin else 0.0,
            "REB_40": reb / tmin * 40 if tmin else 0.0,
            "AST_40": ast / tmin * 40 if tmin else 0.0,
            "EFF_PJ": eff / pj,
            "3PAr": (p3a / fga * 100) if fga else 0.0,
            "FTr": (fta / fga * 100) if fga else 0.0,
            "TS%": (pts / (2 * (fga + 0.44 * fta)) * 100) if (fga + 0.44 * fta) else 0.0,
            "TOV%": (tov / (fga + 0.44 * fta + tov) * 100) if (fga + 0.44 * fta + tov) else 0.0,
            "2P%": (p2m / p2a * 100) if p2a else 0.0,
            "3P%": (p3m / p3a * 100) if p3a else 0.0,
        })
    league_df = pd.DataFrame(league_rows)

    return {
        "jug": jug,
        "eq": eq,
        "sc": sc,
        "pbp_s": pbp_s,
        "part": part,
        "league_df": league_df,
        "zonas_pl": zonas_pl,
        "conex": conex,
        "ast_pl": ast_pl,
    }


def find_similar(league_df: pd.DataFrame, player: str, team: str, top_k: int = 3) -> list[dict]:
    if league_df.empty:
        return []
    feats = ["PTS_40", "REB_40", "AST_40", "3PAr", "FTr", "TS%", "TOV%"]
    sub = league_df.copy()
    me = sub[(sub["Jugador"] == player) & (sub["Equipo"] == team)]
    if me.empty:
        return []
    mat = sub[feats].astype(float)
    z = (mat - mat.mean()) / (mat.std(ddof=0).replace(0, 1))
    me_z = z.loc[me.index[0]].values
    sub["dist"] = np.linalg.norm(z.values - me_z, axis=1)
    cand = sub[~((sub["Jugador"] == player) & (sub["Equipo"] == team))].sort_values("dist").head(top_k)
    return cand.to_dict(orient="records")


def generate_player_html(
    player: str,
    team: str,
    tables: dict[str, pd.DataFrame | None],
    out_dir: Path,
    highlight_game_id: int | None = None,
    match_title: str | None = None,
    back_href: str | None = None,
    back_label: str = "← Volver",
) -> tuple[Path, dict]:
    jug = tables["jug"]
    eq = tables["eq"]
    sc = tables["sc"]
    pbp_s = tables["pbp_s"]
    league_df = tables["league_df"]
    zonas_pl = tables["zonas_pl"]
    conex = tables["conex"]
    ast_pl = tables["ast_pl"]

    grp = jug[(jug["Jugador"] == player) & (jug["Equipo"] == team) & (jug["MIN_n"] > 0)].sort_values("sk")
    if grp.empty:
        raise ValueError(f"Sin partidos con minutos para {player} ({team})")

    opp_eq = eq[["ID_Partido", "Equipo", "RO", "RD"]].rename(
        columns={"Equipo": "OPP_Equipo", "RO": "OPP_RO", "RD": "OPP_RD"}
    )
    eq_m = eq[["ID_Partido", "Equipo", "FGM", "RO", "RD", "ROB", "TAP"]].merge(opp_eq, on="ID_Partido")
    eq_m = eq_m[eq_m["Equipo"] != eq_m["OPP_Equipo"]].drop(columns=["OPP_Equipo"])
    gm = grp.merge(eq_m, on=["ID_Partido", "Equipo"], suffixes=("", "_TM"))

    pj = len(gm)
    tmin = float(gm["MIN_n"].sum())
    pts = int(gm["PTS"].sum())
    fgm, fga = int(gm["FGM"].sum()), int(gm["FGA"].sum())
    p2m, p2a = int(gm["2PM"].sum()), int(gm["2PA"].sum())
    p3m, p3a = int(gm["3PM"].sum()), int(gm["3PA"].sum())
    ftm, fta = int(gm["FTM"].sum()), int(gm["FTA"].sum())
    ro, rd, reb = int(gm["RO"].sum()), int(gm["RD"].sum()), int(gm["REB"].sum())
    ast, tov, rob, tap = int(gm["AST"].sum()), int(gm["TOV"].sum()), int(gm["ROB"].sum()), int(gm["TAP"].sum())
    eff = int(gm["EFF"].sum())
    pm_avg = float(gm["PlusMinus"].mean())

    pos_vals = grp["Posicion"].dropna()
    cam_vals = grp["Camiseta"].dropna()
    pos_str = str(pos_vals.iloc[-1]).strip() if not pos_vals.empty else "—"
    cam_str = str(int(float(cam_vals.iloc[-1]))) if not cam_vals.empty and str(cam_vals.iloc[-1]).replace(".0", "").isdigit() else "—"

    efg = (fgm + 0.5 * p3m) / fga * 100 if fga else 0.0
    ts = pts / (2 * (fga + 0.44 * fta)) * 100 if (fga + 0.44 * fta) else 0.0
    ftr = fta / fga * 100 if fga else 0.0
    tpar = p3a / fga * 100 if fga else 0.0
    tov_pct = tov / (fga + 0.44 * fta + tov) * 100 if (fga + 0.44 * fta + tov) else 0.0
    ppt = pts / fga if fga else 0.0
    pp2 = (p2m * 2) / p2a if p2a else 0.0
    pp3 = (p3m * 3) / p3a if p3a else 0.0
    ppft = ftm / fta if fta else 0.0
    ast_bp = ast / tov if tov else float(ast)

    min_share = min(1.0, (tmin / (pj * 40.0))) if pj else 0.0
    tm_fgm_on = float(gm["FGM_TM"].sum()) * min_share
    ast_pct = (ast / (tm_fgm_on - fgm) * 100) if (tm_fgm_on - fgm) > 0 else 0.0
    orb_den = (float(gm["RO_TM"].sum()) + float(gm["OPP_RD"].sum())) * min_share
    drb_den = (float(gm["RD_TM"].sum()) + float(gm["OPP_RO"].sum())) * min_share
    trb_den = orb_den + drb_den
    orb_pct = (ro / orb_den * 100) if orb_den > 0 else 0.0
    drb_pct = (rd / drb_den * 100) if drb_den > 0 else 0.0
    trb_pct = (reb / trb_den * 100) if trb_den > 0 else 0.0

    l5 = gm.tail(5)
    l5_p2 = l5["2PM"].sum() / l5["2PA"].sum() * 100 if l5["2PA"].sum() else 0.0
    l5_p3 = l5["3PM"].sum() / l5["3PA"].sum() * 100 if l5["3PA"].sum() else 0.0
    l5_tl = l5["FTM"].sum() / l5["FTA"].sum() * 100 if l5["FTA"].sum() else 0.0

    # Mapa de tiros individual
    p_shots = match_player_rows(sc, team, player, cam_str)
    court_svg, made_tot, miss_tot, game_shot_cnt = build_player_court_svg(p_shots, highlight_game_id)

    # Splits de tiros asistidos vs creados (usa tabla precalculada de paso 02 o fallback a pbp.csv)
    m2_tot = m2_as = m3_tot = m3_as = gt_excluded = 0
    m2_pct = m3_pct = 0.0
    if ast_pl is not None and not ast_pl.empty:
        am = ast_pl[(ast_pl["Equipo"] == team) & (ast_pl["Jugador"] == player)]
        if not am.empty:
            r_a = am.iloc[0]
            m2_tot, m2_as, m2_pct = int(r_a["2P_Conv"]), int(r_a["2P_Asist"]), float(r_a["2P_Asist%"])
            m3_tot, m3_as, m3_pct = int(r_a["3P_Conv"]), int(r_a["3P_Asist"]), float(r_a["3P_Asist%"])
            gt_excluded = int(r_a["Tiros_GT_Excluidos"])
    elif not pbp_s.empty:
        p_pbp = match_player_rows(pbp_s[pbp_s["Accion"].isin(["2pt", "3pt"])], team, player, cam_str)
        p_pbp_clean = p_pbp[~p_pbp["is_gt"]]
        gt_excluded = len(p_pbp) - len(p_pbp_clean)
        made_clean = p_pbp_clean[p_pbp_clean["Exito"] == 1]
        for acc_code in ("2pt", "3pt"):
            sub_a = made_clean[made_clean["Accion"] == acc_code]
            tot_a = len(sub_a)
            as_a = int(((sub_a["next_accion"] == "assist") & (sub_a["next_equipo"] == team)).sum())
            pct_a = (as_a / tot_a * 100) if tot_a else 0.0
            if acc_code == "2pt":
                m2_tot, m2_as, m2_pct = tot_a, as_a, pct_a
            else:
                m3_tot, m3_as, m3_pct = tot_a, as_a, pct_a

    # Zonas FIBA del jugador vs benchmark LUB (Paso 03)
    z_html = ""
    if zonas_pl is not None and not zonas_pl.empty:
        pz = zonas_pl[(zonas_pl["Equipo"] == team) & (zonas_pl["Jugador"] == player)].sort_values("Intentos", ascending=False)
        if not pz.empty:
            z_rows = []
            for _, zr in pz.iterrows():
                diff = float(zr["Dif_FG%_vs_LUB"])
                col_s = "#166534" if diff >= 2.0 else ("#B91C1C" if diff <= -2.0 else "#334155")
                z_rows.append(
                    f"<tr><td>{html.escape(str(zr['Zona']))}</td>"
                    f"<td class='num'>{int(zr['Convertidos'])}/{int(zr['Intentos'])}</td>"
                    f"<td class='num'>{zr['Frec%']:.1f}% <span class='mute'>({zr['Frec_Liga%']:.1f}%)</span></td>"
                    f"<td class='num'><strong>{zr['FG%']:.1f}%</strong></td>"
                    f"<td class='num'>{zr['FG_Liga%']:.1f}%</td>"
                    f"<td class='num'>{zr['PPS']:.2f}</td>"
                    f"<td class='num' style='color:{col_s};font-weight:600;'>{diff:+.1f}%</td></tr>"
                )
            z_html = f"""
  <h2>Eficiencia de tiro por zona FIBA vs. media LUB</h2>
  <table>
    <thead><tr><th>Zona</th><th class="num">Conv/Int</th><th class="num">Frec% (LUB)</th><th class="num">FG% Jug.</th><th class="num">FG% LUB</th><th class="num">PPS</th><th class="num">Dif vs LUB</th></tr></thead>
    <tbody>{''.join(z_rows)}</tbody>
  </table>"""

    # Conexiones de asistencia del jugador (Paso 02)
    conex_html = ""
    if conex is not None and not conex.empty:
        c_tm = conex[conex["Equipo"] == team]
        recib = c_tm[c_tm["Anotador"] == player].head(4)
        dadas = c_tm[c_tm["Asistente"] == player].head(4)
        if not recib.empty or not dadas.empty:
            r_rows = "".join(
                f"<tr><td>{html.escape(str(r['Asistente']))}</td><td class='num'>{int(r['Asistencias'])}</td><td class='num'>{int(r['2PT'])} / {int(r['3PT'])}</td></tr>"
                for _, r in recib.iterrows()
            ) or "<tr><td colspan='3' class='mute'>Sin asistencias recibidas registradas.</td></tr>"
            d_rows = "".join(
                f"<tr><td>{html.escape(str(r['Anotador']))}</td><td class='num'>{int(r['Asistencias'])}</td><td class='num'>{int(r['2PT'])} / {int(r['3PT'])}</td></tr>"
                for _, r in dadas.iterrows()
            ) or "<tr><td colspan='3' class='mute'>Sin asistencias entregadas registradas.</td></tr>"
            conex_html = f"""
  <h2>Conexiones de asistencia</h2>
  <div class="two-col">
    <table>
      <thead><tr><th>Quién lo asiste</th><th class="num">AST</th><th class="num">2P / 3P</th></tr></thead>
      <tbody>{r_rows}</tbody>
    </table>
    <table>
      <thead><tr><th>A quién asiste</th><th class="num">AST</th><th class="num">2P / 3P</th></tr></thead>
      <tbody>{d_rows}</tbody>
    </table>
  </div>"""

    # Récords en un partido
    def rec(col):
        r = gm.loc[gm[col].idxmax()]
        return int(r[col]), str(r["Rival"])

    rec_rows = [
        ("Puntos", *rec("PTS")),
        ("Triples convertidos", *rec("3PM")),
        ("Rebotes", *rec("REB")),
        ("Asistencias", *rec("AST")),
        ("Recuperaciones", *rec("ROB")),
        ("Tapones", *rec("TAP")),
        ("Valoración (EFF)", *rec("EFF")),
    ]

    # FODA automático basado en datos
    fort, deb, opo, ame = [], [], [], []
    if ts >= 58:
        fort.append(f"Alta eficiencia real de tiro ({ts:.1f}% TS% · {ppt:.2f} PPT).")
    elif ts < 51 and fga >= 10:
        deb.append(f"Eficiencia real baja ({ts:.1f}% TS% · {ppt:.2f} PPT).")
    if p2a >= 15 and (p2m / p2a * 100) >= 55:
        fort.append(f"Gran definición de 2 puntos ({p2m / p2a * 100:.1f}% en {p2m}/{p2a}).")
    if p3a >= 20 and (p3m / p3a * 100) >= 36:
        fort.append(f"Amenaza exterior probada ({p3m / p3a * 100:.1f}% en {p3m}/{p3a} triples).")
    elif p3a >= 15 and (p3m / p3a * 100) < 30:
        deb.append(f"Bajo acierto exterior ({p3m / p3a * 100:.1f}% en {p3m}/{p3a} triples).")
        opo.append("Reducir intentos exteriores forzados y atacar más el aro.")
    if tov_pct <= 10 and (fga + tov) >= 15:
        fort.append(f"Excelente cuidado del balón ({tov_pct:.1f}% TOV% · AST/BP {ast_bp:.1f}).")
    elif tov_pct >= 16 and (fga + tov) >= 15:
        deb.append(f"Pérdidas elevadas ({tov_pct:.1f}% TOV% · AST/BP {ast_bp:.1f}).")
    if ast / pj >= 4.0:
        fort.append(f"Generación de juego destacada ({ast / pj:.1f} AST/PJ · {ast_pct:.1f}% AST%).")
    if reb / pj >= 6.5:
        fort.append(f"Sólida presencia en tableros ({reb / pj:.1f} REB/PJ · {drb_pct:.1f}% DRB%).")
    if fta >= 15 and (ftm / fta * 100) >= 80:
        fort.append(f"Fiabilidad en la línea de libres ({ftm / fta * 100:.1f}% TL%).")
    elif fta >= 15 and (ftm / fta * 100) < 62:
        deb.append(f"Margen de mejora en libres ({ftm / fta * 100:.1f}% TL% en {ftm}/{fta}).")
        opo.append("Capitalizar mejor los viajes a la línea para subir su TS%.")
    if pj >= 5 and l5["EFF"].mean() >= eff / pj + 2.5:
        opo.append(f"Forma reciente en alza: {l5['EFF'].mean():.1f} EFF en últimos 5 PJ vs. {eff / pj:.1f} en la temporada.")
    elif pj >= 5 and l5["EFF"].mean() <= eff / pj - 2.5:
        ame.append(f"Tendencia reciente a la baja: {l5['EFF'].mean():.1f} EFF en últimos 5 PJ vs. {eff / pj:.1f} en la temporada.")
    if 15 <= p3a < 50 and (p3m / p3a * 100) >= 42:
        ame.append(f"Muestra corta en triples ({p3a} intentos): probable regresión hacia la media.")
    if not opo:
        opo.append(f"Sostener el ritmo de producción ({pts / tmin * 40 if tmin else 0:.1f} PTS/40 min) en cierres exigentes.")
    if not ame:
        ame.append("Mantener eficiencia frente a defensas que ajusten ayudas específicas sobre su tiro.")
    if not fort:
        fort.append(f"Aporte consistente en rotación ({eff / pj:.1f} EFF/PJ en {tmin / pj:.1f} min).")
    if not deb:
        deb.append("Sin debilidades críticas visibles en la muestra actual.")

    sim = find_similar(league_df, player, team, top_k=3)
    sim_html = "".join(
        f'<li><strong>{html.escape(r["Jugador"])}</strong> ({html.escape(r["Equipo"])}): '
        f'{r["PTS_40"]:.1f} PTS/40 · {r["REB_40"]:.1f} REB/40 · {r["AST_40"]:.1f} AST/40 · '
        f'{r["TS%"]:.1f}% TS% · {r["3PAr"]:.1f}% 3PAr.</li>'
        for r in sim
    ) or "<li class='mute'>Muestra insuficiente para calcular comparables.</li>"

    # Fila destacada del partido puntual (si modo --partido)
    game_row_html = ""
    if highlight_game_id is not None:
        rg_sub = grp[grp["ID_Partido"] == int(highlight_game_id)]
        if not rg_sub.empty:
            rg = rg_sub.iloc[0]
            game_row_html = (
                f'<tr class="hl"><td><strong>Partido {highlight_game_id}</strong></td><td class="num">1</td>'
                f'<td class="num">{html.escape(str(rg["MIN"]))}</td><td class="num">{int(rg["PTS"])}</td>'
                f'<td class="num">{int(rg["2PM"])}/{int(rg["2PA"])}</td><td class="num">{int(rg["3PM"])}/{int(rg["3PA"])}</td>'
                f'<td class="num">{int(rg["FTM"])}/{int(rg["FTA"])}</td>'
                f'<td class="num">{int(rg["REB"])}</td><td class="num">{int(rg["AST"])}</td>'
                f'<td class="num">{int(rg["ROB"])}</td><td class="num">{int(rg["TAP"])}</td><td class="num">{int(rg["EFF"])}</td></tr>'
            )

    back_html = f'<a class="back" href="{html.escape(back_href)}">{html.escape(back_label)}</a>' if back_href else ""
    sub_extra = f" · Partido {highlight_game_id}: {html.escape(match_title)}" if highlight_game_id and match_title else " · LUB 2026/2027"
    fig_caption = (
        f"Destacados: <strong>{game_shot_cnt} tiros</strong> en el partido {highlight_game_id}. "
        f"Fondo tenue: resto de la temporada ({made_tot}/{made_tot + miss_tot} totales)."
        if highlight_game_id is not None
        else f"{made_tot + miss_tot} tiros de campo registrados en <code>shot_chart.csv</code> durante la temporada LUB 26/27."
    )

    def li_block(items):
        return "".join(f"<li>{html.escape(x)}</li>" for x in items)

    doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(player)} ({html.escape(team)}) — Ficha LUB 26/27</title>
<style>
:root {{
  --paper: #FFFFFF; --ink: #111827; --ink2: #334155; --mute: #475569;
  --hair: #DCE2EA; --accent: #0F3578; --accent-2: #B91C1C;
  --pad-x: clamp(20px, 6vw, 72px);
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 36px var(--pad-x) 64px; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; color: var(--ink); background: var(--paper); line-height: 1.5; max-width: 1000px; margin-inline: auto; }}
a.back {{ font-size: 13px; color: var(--accent); text-decoration: none; display: inline-block; margin-bottom: 8px; }}
a.back:hover {{ text-decoration: underline; }}
h1 {{ font-family: Georgia, "Times New Roman", serif; font-weight: 400; font-size: clamp(36px, 5vw, 54px); line-height: 1.05; margin: 0 0 6px; }}
.sub {{ font-size: 15px; color: var(--mute); margin: 0 0 14px; }}
.rule {{ border: 0; border-top: 2.5px solid var(--accent); margin: 0 0 26px; }}
h2 {{ font-family: Georgia, "Times New Roman", serif; font-weight: 400; font-size: 24px; margin: 34px 0 10px; border-bottom: 1.5px solid var(--accent); padding-bottom: 5px; }}
table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; margin-bottom: 8px; }}
thead th {{ text-align: left; font-size: 11.5px; color: var(--mute); border-bottom: 2px solid var(--ink); padding: 7px 8px 7px 0; text-transform: uppercase; }}
tbody td {{ border-bottom: 1px solid var(--hair); padding: 8px 8px 8px 0; color: var(--ink2); }}
th.num, td.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
tr.hl td {{ background: #EFF6FF; font-weight: 600; color: var(--ink); }}
.mute {{ color: var(--mute); font-size: 12px; }}
.note {{ font-size: 12.5px; color: var(--mute); margin: 6px 0 0; }}
.two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 26px; margin-top: 10px; }}
.swot {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px 32px; margin-top: 14px; }}
.swot-box {{ border-top: 3px solid var(--accent); padding-top: 8px; }}
.swot-box.warn {{ border-top-color: var(--accent-2); }}
.swot-box h3 {{ font-size: 12.5px; text-transform: uppercase; letter-spacing: 0.04em; margin: 0 0 6px; }}
.swot-box ul {{ margin: 0; padding-left: 18px; font-size: 13.5px; color: var(--ink2); }}
.swot-box li {{ margin-bottom: 4px; }}
figure {{ margin: 14px 0 0; }}
figcaption {{ font-size: 12.5px; color: var(--mute); margin-top: 6px; }}
.sim-list {{ padding-left: 18px; font-size: 14px; color: var(--ink2); }}
.sim-list li {{ margin-bottom: 5px; }}
@media screen and (max-width: 760px) {{ .two-col, .swot {{ grid-template-columns: 1fr; }} }}
@media print {{
  @page {{ size: A4; margin: 10mm 8mm; }}
  a.back {{ display: none; }}
  body {{ padding: 0 !important; max-width: none; }}
  h2 {{ margin-top: 20px !important; break-after: avoid; }}
  .swot, figure, table {{ break-inside: avoid; }}
}}
</style>
</head>
<body>
<main>
  {back_html}
  <h1>{html.escape(player)}</h1>
  <p class="sub">{html.escape(team)} · Posición: {html.escape(pos_str)} · Dorsal #{html.escape(cam_str)}{sub_extra}</p>
  <hr class="rule">

  <h2>Métricas de rendimiento y tendencia reciente</h2>
  <table>
    <thead>
      <tr>
        <th>Tramo</th><th class="num">PJ</th><th class="num">MIN</th><th class="num">PTS</th>
        <th class="num">2P%</th><th class="num">3P%</th><th class="num">TL%</th>
        <th class="num">REB</th><th class="num">AST</th><th class="num">ROB</th><th class="num">TAP</th><th class="num">EFF</th>
      </tr>
    </thead>
    <tbody>
      {game_row_html}
      <tr>
        <td><strong>Temporada</strong></td><td class="num">{pj}</td><td class="num">{tmin / pj:.1f}</td><td class="num">{pts / pj:.1f}</td>
        <td class="num">{p2m / p2a * 100 if p2a else 0:.1f}%</td><td class="num">{p3m / p3a * 100 if p3a else 0:.1f}%</td><td class="num">{ftm / fta * 100 if fta else 0:.1f}%</td>
        <td class="num">{reb / pj:.1f}</td><td class="num">{ast / pj:.1f}</td><td class="num">{rob / pj:.1f}</td><td class="num">{tap / pj:.1f}</td><td class="num">{eff / pj:.1f}</td>
      </tr>
      <tr>
        <td><strong>Últimos 5 PJ</strong></td><td class="num">{len(l5)}</td><td class="num">{l5['MIN_n'].mean():.1f}</td><td class="num">{l5['PTS'].mean():.1f}</td>
        <td class="num">{l5_p2:.1f}%</td><td class="num">{l5_p3:.1f}%</td><td class="num">{l5_tl:.1f}%</td>
        <td class="num">{l5['REB'].mean():.1f}</td><td class="num">{l5['AST'].mean():.1f}</td><td class="num">{l5['ROB'].mean():.1f}</td><td class="num">{l5['TAP'].mean():.1f}</td><td class="num">{l5['EFF'].mean():.1f}</td>
      </tr>
      <tr>
        <td><strong>Per-40 min</strong></td><td class="num">—</td><td class="num">40.0</td><td class="num">{pts / tmin * 40 if tmin else 0:.1f}</td>
        <td class="num">—</td><td class="num">—</td><td class="num">—</td>
        <td class="num">{reb / tmin * 40 if tmin else 0:.1f}</td><td class="num">{ast / tmin * 40 if tmin else 0:.1f}</td><td class="num">{rob / tmin * 40 if tmin else 0:.1f}</td><td class="num">{tap / tmin * 40 if tmin else 0:.1f}</td><td class="num">{eff / tmin * 40 if tmin else 0:.1f}</td>
      </tr>
    </tbody>
  </table>
  <p class="note">Plus/Minus promedio: {pm_avg:+.1f}. Volúmenes totales: {p2m}/{p2a} en 2P, {p3m}/{p3a} en 3P, {ftm}/{fta} en TL.</p>

  <h2>Estadísticas avanzadas, ratios y tiro asistido</h2>
  <div class="two-col">
    <table>
      <thead><tr><th>Métrica avanzada</th><th class="num">Valor</th></tr></thead>
      <tbody>
        <tr><td>eFG% (tiro efectivo)</td><td class="num">{efg:.1f}%</td></tr>
        <tr><td>TS% (tiro real)</td><td class="num">{ts:.1f}%</td></tr>
        <tr><td>FTr (TL intentados / TC)</td><td class="num">{ftr:.1f}</td></tr>
        <tr><td>3PAr (% intentos de triple)</td><td class="num">{tpar:.1f}%</td></tr>
        <tr><td>TOV% (% pérdidas por pos.)</td><td class="num">{tov_pct:.1f}%</td></tr>
        <tr><td>AST/BP (asist. por pérdida)</td><td class="num">{ast_bp:.2f}</td></tr>
      </tbody>
    </table>
    <table>
      <thead><tr><th>Eficiencia y participación</th><th class="num">Valor</th></tr></thead>
      <tbody>
        <tr><td>PPT (pts por tiro campo)</td><td class="num">{ppt:.2f}</td></tr>
        <tr><td>PP2P / PP3P / PPFT</td><td class="num">{pp2:.2f} / {pp3:.2f} / {ppft:.2f}</td></tr>
        <tr><td>AST% estimado en cancha</td><td class="num">{ast_pct:.1f}%</td></tr>
        <tr><td>ORB% / DRB% / TRB% est.</td><td class="num">{orb_pct:.1f}% / {drb_pct:.1f}% / {trb_pct:.1f}%</td></tr>
        <tr><td>2P asistidos (sin garbage time)</td><td class="num">{m2_as}/{m2_tot} ({m2_pct:.1f}%)</td></tr>
        <tr><td>3P asistidos (sin garbage time)</td><td class="num">{m3_as}/{m3_tot} ({m3_pct:.1f}%)</td></tr>
      </tbody>
    </table>
  </div>
  <p class="note">Filtro de <em>garbage time</em> (Q4 con |Ventaja| &gt; 20 pts): {gt_excluded} tiros excluidos de los splits asistidos/creados.</p>
  {z_html}
  {conex_html}

  <h2>Mapa de tiros en media cancha FIBA</h2>
  <figure>
    {court_svg}
    <figcaption>{fig_caption}</figcaption>
  </figure>

  <h2>Récords en un partido (LUB 26/27)</h2>
  <table>
    <thead><tr><th>Métrica</th><th class="num">Valor</th><th>Rival</th></tr></thead>
    <tbody>
      {''.join(f'<tr><td>{m}</td><td class="num">{v}</td><td>{html.escape(rv)}</td></tr>' for m, v, rv in rec_rows)}
    </tbody>
  </table>

  <h2>Análisis FODA basado en datos</h2>
  <div class="swot">
    <div class="swot-box"><h3>Fortalezas</h3><ul>{li_block(fort)}</ul></div>
    <div class="swot-box"><h3>Oportunidades</h3><ul>{li_block(opo)}</ul></div>
    <div class="swot-box warn"><h3>Debilidades</h3><ul>{li_block(deb)}</ul></div>
    <div class="swot-box warn"><h3>Amenazas</h3><ul>{li_block(ame)}</ul></div>
  </div>

  <h2>Perfiles estadísticamente similares en la LUB 26/27</h2>
  <ul class="sim-list">{sim_html}</ul>
  <p class="note">Distancia euclídea estandarizada sobre PTS/40, REB/40, AST/40, 3PAr, FTr, TS% y TOV%.</p>
</main>
</body>
</html>"""

    out_file = out_dir / player_card_filename(team, player)
    out_file.write_text(doc, encoding="utf-8")
    meta_out = {
        "file": out_file.name,
        "cam": cam_str,
        "player": player,
        "team": team,
        "pj": pj,
        "game_shots": game_shot_cnt,
        "season_shots": made_tot + miss_tot,
    }
    return out_file, meta_out


def build_match_packet(partido_id: int, tables: dict, out_dir: Path) -> Path:
    part = tables["part"]
    jug = tables["jug"]
    p_meta = part[part["ID_Partido"] == partido_id]
    if p_meta.empty:
        raise SystemExit(f"No se encontró el partido {partido_id} en partidos.csv")
    pm = p_meta.iloc[0]
    match_title = f"{pm['Local']} {int(pm['PTS_Local'])} – {int(pm['PTS_Visitante'])} {pm['Visitante']}"

    game_players = jug[(jug["ID_Partido"] == partido_id) & (jug["MIN_n"] > 0)].copy()
    game_players = game_players.sort_values(["Equipo", "PTS"], ascending=[True, False])

    idx_name = f"index_partido_{partido_id}.html"
    index_items: dict[str, list] = {str(pm["Local"]): [], str(pm["Visitante"]): []}

    for _, rg in game_players.iterrows():
        pl = str(rg["Jugador"])
        tm = str(rg["Equipo"])
        _, meta = generate_player_html(
            pl,
            tm,
            tables,
            out_dir,
            highlight_game_id=partido_id,
            match_title=match_title,
            back_href=idx_name,
            back_label=f"← Volver al índice del partido {partido_id}",
        )
        index_items.setdefault(tm, []).append((
            meta["file"], meta["cam"], pl, str(rg["MIN"]),
            int(rg["PTS"]), int(rg["REB"]), int(rg["AST"]), int(rg["EFF"]),
            meta["game_shots"], meta["season_shots"],
        ))
        print(f"[JUG] OK | {tm:12s} | #{meta['cam']:>2s} {pl:22s} | tiros P/T: {meta['game_shots']}/{meta['season_shots']}")

    sec_html = ""
    for t_name, items in index_items.items():
        rows_h = "".join(
            f'<tr><td class="num">#{html.escape(c)}</td><td><a href="{fn}"><strong>{html.escape(pl)}</strong></a></td>'
            f'<td class="num">{html.escape(mn)}</td><td class="num">{pt}</td><td class="num">{rb}</td><td class="num">{as_}</td>'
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
<title>Fichas Partido {partido_id} — {html.escape(match_title)}</title>
<style>
body {{ font-family: system-ui, -apple-system, sans-serif; max-width: 880px; margin: 0 auto; padding: 32px 24px 60px; color: #111827; }}
h1 {{ font-size: 32px; margin: 0 0 6px; }}
p.sub {{ color: #475569; margin: 0 0 22px; border-bottom: 3px solid #0F3578; padding-bottom: 10px; }}
h2 {{ font-size: 19px; margin: 26px 0 8px; color: #0F3578; }}
table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
th, td {{ padding: 8px 8px 8px 0; border-bottom: 1px solid #DCE2EA; text-align: left; }}
th.num, td.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
a {{ color: #0F3578; text-decoration: none; }}
a:hover {{ text-decoration: underline; }}
</style>
</head>
<body>
  <h1>{html.escape(match_title)}</h1>
  <p class="sub">Partido {partido_id} · {html.escape(str(pm['Fecha']))} · Sede: {html.escape(str(pm['Sede']))} · {len(game_players)} fichas generadas</p>
  {sec_html}
</body>
</html>"""
    idx_path = out_dir / idx_name
    idx_path.write_text(idx_doc, encoding="utf-8")
    print(f"[JUG] Índice post-partido generado: {idx_path}")
    return idx_path


def main():
    parser = argparse.ArgumentParser(description="Genera fichas individuales HTML/PDF enriquecidas LUB 26/27")
    parser.add_argument("--dir", default=None, help="Carpeta con CSVs (autodetecta salida_fubb o .)")
    parser.add_argument("--out", default="reportes_scouting/jugadores", help="Carpeta destino para fichas HTML")
    parser.add_argument("--jugador", help="Nombre exacto del jugador")
    parser.add_argument("--equipo", help="Genera fichas del plantel de un equipo (o 'TODOS')")
    parser.add_argument("--partido", type=int, help="Genera paquete post-partido para un ID_Partido")
    parser.add_argument("--min-pj", type=int, default=1, help="Partidos mínimos jugados en modo --equipo (default: 1)")
    parser.add_argument("--back-href", default=None, help="Enlace de retorno opcional (ej: ../scouting_equipo_goes.html)")
    args = parser.parse_args()

    data_dir = resolve_data_dir(args.dir, ("boxscore_jugadores.csv", "equipos_por_partido.csv", "shot_chart.csv"))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    tables = load_tables(data_dir)

    if args.partido:
        build_match_packet(args.partido, tables, out_dir)
        return

    jug = tables["jug"]
    played = jug[jug["MIN_n"] > 0]
    targets: list[tuple[str, str]] = []

    if args.jugador:
        m = played[played["Jugador"].str.lower() == args.jugador.lower()]
        if m.empty:
            raise SystemExit(f"No se encontró al jugador: {args.jugador}")
        for t in m["Equipo"].unique():
            targets.append((str(m["Jugador"].iloc[0]), str(t)))
    elif args.equipo:
        if args.equipo.upper() == "TODOS":
            sub = played
        else:
            sub = played[played["Equipo"].str.upper() == args.equipo.upper()]
        if sub.empty:
            raise SystemExit(f"No se encontró el equipo: {args.equipo}")
        counts = sub.groupby(["Jugador", "Equipo"]).size()
        for (pl, tm), cnt in counts.items():
            if cnt >= args.min_pj:
                targets.append((str(pl), str(tm)))
    else:
        raise SystemExit("Indicá --jugador, --equipo o --partido")

    for name, team in sorted(targets, key=lambda x: (x[1], x[0])):
        back_href = args.back_href or f"../scouting_equipo_{slugify(team)}.html"
        f, _ = generate_player_html(
            name,
            team,
            tables,
            out_dir,
            back_href=back_href,
            back_label=f"← Volver a ficha colectiva de {team}",
        )
        print(f"[JUG] Generada: {f}")


if __name__ == "__main__":
    main()

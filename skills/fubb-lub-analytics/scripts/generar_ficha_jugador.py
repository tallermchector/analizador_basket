#!/usr/bin/env python3
"""
Generador automático de fichas de scouting estilo Basketmática (100% datos reales LUB 26/27).

Sin campos biográficos ni histórico inventados: usa únicamente lo que contienen los CSV
descargados por descargar_procesar.py:
  - boxscore_jugadores.csv
  - equipos_por_partido.csv
  - shot_chart.csv
  - pbp.csv

Incluye:
  - Promedios por partido (Temporada completa y Últimos 5 partidos)
  - Per-40 minutos (calculado)
  - Ratios y avanzadas (AST/BP, eFG%, TS%, FTr, 3PAr, TOV%, PPT, PP2P, PP3P, PPFT, AST%, ORB%, DRB%)
  - Tiro asistido vs. creado solo (cruzado desde pbp.csv)
  - Filtro de Garbage Time (Q4 con |Ventaja| > 20, estilo Cleaning the Glass)
  - Mapa de tiros individual en media cancha FIBA (SVG estático)
  - Récords en un partido de la temporada
  - Análisis de desempeño y FODA automático basado en percentiles reales de la liga
  - Perfiles similares reales dentro de la propia LUB 26/27

Uso:
    python generar_ficha_jugador.py --dir . --jugador "Ja'heim Hudson"
    python generar_ficha_jugador.py --dir . --equipo "GOES"
"""

import argparse
import html
import math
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


def norm_pbp_name(full_name: str) -> str:
    """Convierte 'Ja'heim Hudson' -> 'HUDSON' para cruzar contra nombres abreviados en PBP ('J. HUDSON')."""
    parts = str(full_name).strip().upper().split()
    return parts[-1] if parts else ""


def build_court_svg(shots_df: pd.DataFrame) -> str:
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

    miss_svg, make_svg = [], []
    made_cnt = 0
    for _, r in shots_df.iterrows():
        sx, sy = map_pt(float(r["X"]), float(r["Y"]))
        sx = max(cx0 + 5, min(cx0 + cw - 5, sx))
        sy = max(cy0 + 5, min(cy0 + ch - 5, sy))
        if int(r["Anotado"]) == 1:
            made_cnt += 1
            make_svg.append(
                f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="5.5" fill="#0F3578" fill-opacity="0.82" stroke="#FFFFFF" stroke-width="0.9"/>'
            )
        else:
            miss_svg.append(
                f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="4.8" fill="#B91C1C" fill-opacity="0.40"/>'
            )

    miss_cnt = len(shots_df) - made_cnt
    return f"""<svg viewBox="0 0 720 510" width="100%" role="img" aria-label="Mapa de tiros en media cancha FIBA">
  <rect x="{cx0}" y="{cy0}" width="{cw}" height="{ch}" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.4"/>
  <rect x="{px1:.1f}" y="{pyt:.1f}" width="{px2-px1:.1f}" height="{cy0+ch-pyt:.1f}" fill="#EEF2F7" stroke="#94A3B8" stroke-width="1.2"/>
  <path d="M {bx-rftx:.1f} {pyt:.1f} A {rftx:.1f} {rfty:.1f} 0 0 1 {bx+rftx:.1f} {pyt:.1f}" fill="none" stroke="#94A3B8" stroke-width="1.2"/>
  <line x1="{cl:.1f}" y1="{cy0+ch:.1f}" x2="{cl:.1f}" y2="{arc_y:.1f}" stroke="#64748B" stroke-width="1.4"/>
  <line x1="{cr:.1f}" y1="{cy0+ch:.1f}" x2="{cr:.1f}" y2="{arc_y:.1f}" stroke="#64748B" stroke-width="1.4"/>
  <path d="M {cl:.1f} {arc_y:.1f} A {r3x:.1f} {r3y:.1f} 0 0 1 {cr:.1f} {arc_y:.1f}" fill="none" stroke="#64748B" stroke-width="1.4"/>
  <line x1="{bx-28:.1f}" y1="{my(1.2):.1f}" x2="{bx+28:.1f}" y2="{my(1.2):.1f}" stroke="#0E1117" stroke-width="2.4"/>
  <circle cx="{bx:.1f}" cy="{by:.1f}" r="7.5" fill="none" stroke="#B91C1C" stroke-width="2"/>
  {''.join(miss_svg)}
  {''.join(make_svg)}
  <circle cx="210" cy="495" r="5" fill="#0F3578" fill-opacity="0.88"/>
  <text x="222" y="500" font-family="Inter, sans-serif" font-size="13" fill="#0E1117">Convertidos ({made_cnt})</text>
  <circle cx="395" cy="495" r="5" fill="#B91C1C" fill-opacity="0.5"/>
  <text x="407" y="500" font-family="Inter, sans-serif" font-size="13" fill="#0E1117">Errados ({miss_cnt})</text>
</svg>"""


def load_tables(data_dir: Path):
    jug = pd.read_csv(data_dir / "boxscore_jugadores.csv", dtype={"Fecha": str})
    eq = pd.read_csv(data_dir / "equipos_por_partido.csv", dtype={"Fecha": str})
    sc = pd.read_csv(data_dir / "shot_chart.csv", dtype={"Fecha": str})
    pbp = pd.read_csv(data_dir / "pbp.csv")

    jug["MIN_n"] = jug["MIN"].apply(parse_min)
    jug["sk"] = jug["Fecha"].apply(sort_fecha_key)

    # Precompute assisted vs unassisted and garbage-time shot stats from PBP
    pbp_s = pbp.sort_values(["ID_Partido", "ActionNumber"]).reset_index(drop=True)
    pbp_s["next_accion"] = pbp_s.groupby("ID_Partido")["Accion"].shift(-1)
    pbp_s["next_equipo"] = pbp_s.groupby("ID_Partido")["Equipo"].shift(-1)
    pbp_s["abs_v"] = pd.to_numeric(pbp_s["Ventaja"], errors="coerce").abs().fillna(0.0)
    pbp_s["is_gt"] = (pbp_s["Periodo"] == 4) & (pbp_s["abs_v"] > 20)

    # Build league summary table for similarity and percentiles (min 5 PJ)
    opp_eq = eq[["ID_Partido", "Equipo", "RO", "RD"]].rename(
        columns={"Equipo": "OPP_Equipo", "RO": "OPP_RO", "RD": "OPP_RD"}
    )
    eq_m = eq[["ID_Partido", "Equipo", "FGM", "RO", "RD"]].merge(opp_eq, on="ID_Partido")
    eq_m = eq_m[eq_m["Equipo"] != eq_m["OPP_Equipo"]].drop(columns=["OPP_Equipo"])

    played = jug[jug["MIN_n"] > 0].merge(eq_m, on=["ID_Partido", "Equipo"], suffixes=("", "_TM"))
    league_rows = []
    for (name, team), grp in played.groupby(["Jugador", "Equipo"]):
        pj = len(grp)
        if pj < 5:
            continue
        tmin = grp["MIN_n"].sum()
        fgm, fga = grp["FGM"].sum(), grp["FGA"].sum()
        p2m, p2a = grp["2PM"].sum(), grp["2PA"].sum()
        p3m, p3a = grp["3PM"].sum(), grp["3PA"].sum()
        ftm, fta = grp["FTM"].sum(), grp["FTA"].sum()
        pts = grp["PTS"].sum()
        ast, tov = grp["AST"].sum(), grp["TOV"].sum()
        reb = grp["REB"].sum()
        eff = grp["EFF"].sum()
        league_rows.append(
            {
                "Jugador": name,
                "Equipo": team,
                "PJ": pj,
                "MIN": tmin / pj,
                "PTS_40": pts / tmin * 40 if tmin else 0,
                "REB_40": reb / tmin * 40 if tmin else 0,
                "AST_40": ast / tmin * 40 if tmin else 0,
                "EFF_PJ": eff / pj,
                "3PAr": (p3a / fga * 100) if fga else 0,
                "FTr": (fta / fga * 100) if fga else 0,
                "TS%": (pts / (2 * (fga + 0.44 * fta)) * 100) if (fga + 0.44 * fta) else 0,
                "TOV%": (tov / (fga + 0.44 * fta + tov) * 100) if (fga + 0.44 * fta + tov) else 0,
                "2P%": (p2m / p2a * 100) if p2a else 0,
                "3P%": (p3m / p3a * 100) if p3a else 0,
            }
        )
    league_df = pd.DataFrame(league_rows)
    return jug, eq, sc, pbp_s, league_df


def find_similar(league_df: pd.DataFrame, player: str, team: str, top_k: int = 3) -> list[dict]:
    feats = ["PTS_40", "REB_40", "AST_40", "3PAr", "FTr", "TS%", "TOV%"]
    sub = league_df.copy()
    me = sub[(sub["Jugador"] == player) & (sub["Equipo"] == team)]
    if me.empty:
        return []
    mat = sub[feats].astype(float)
    z = (mat - mat.mean()) / (mat.std(ddof=0).replace(0, 1))
    me_z = z.loc[me.index[0]].values
    dists = np.linalg.norm(z.values - me_z, axis=1)
    sub["dist"] = dists
    cand = sub[~((sub["Jugador"] == player) & (sub["Equipo"] == team))].sort_values("dist").head(top_k)
    return cand.to_dict(orient="records")


def generate_player_html(player: str, team: str, jug: pd.DataFrame, eq: pd.DataFrame, sc: pd.DataFrame, pbp_s: pd.DataFrame, league_df: pd.DataFrame, out_dir: Path) -> Path:
    grp = jug[(jug["Jugador"] == player) & (jug["Equipo"] == team) & (jug["MIN_n"] > 0)].sort_values("sk")
    if grp.empty:
        raise ValueError(f"Sin partidos con minutos para {player} ({team})")

    # Team context for share stats
    opp_eq = eq[["ID_Partido", "Equipo", "RO", "RD"]].rename(
        columns={"Equipo": "OPP_Equipo", "RO": "OPP_RO", "RD": "OPP_RD"}
    )
    eq_m = eq[["ID_Partido", "Equipo", "FGM", "RO", "RD", "ROB", "TAP"]].merge(opp_eq, on="ID_Partido")
    eq_m = eq_m[eq_m["Equipo"] != eq_m["OPP_Equipo"]].drop(columns=["OPP_Equipo"])
    gm = grp.merge(eq_m, on=["ID_Partido", "Equipo"], suffixes=("", "_TM"))

    pj = len(gm)
    tmin = gm["MIN_n"].sum()
    pts = int(gm["PTS"].sum())
    fgm, fga = int(gm["FGM"].sum()), int(gm["FGA"].sum())
    p2m, p2a = int(gm["2PM"].sum()), int(gm["2PA"].sum())
    p3m, p3a = int(gm["3PM"].sum()), int(gm["3PA"].sum())
    ftm, fta = int(gm["FTM"].sum()), int(gm["FTA"].sum())
    ro, rd, reb = int(gm["RO"].sum()), int(gm["RD"].sum()), int(gm["REB"].sum())
    ast, tov, rob, tap = int(gm["AST"].sum()), int(gm["TOV"].sum()), int(gm["ROB"].sum()), int(gm["TAP"].sum())
    eff = int(gm["EFF"].sum())
    pm_avg = float(gm["PlusMinus"].mean())

    pos_str = str(grp["Posicion"].dropna().iloc[-1]) if grp["Posicion"].notna().any() else "—"
    cam_str = str(int(grp["Camiseta"].dropna().iloc[-1])) if grp["Camiseta"].notna().any() else "—"

    # Advanced metrics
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

    # Team share rates while on court (approx using minute fraction * 5)
    min_share = min(1.0, (tmin / (pj * 40.0))) if pj else 0.0
    tm_fgm_on = gm["FGM_TM"].sum() * min_share
    ast_pct = (ast / (tm_fgm_on - fgm) * 100) if (tm_fgm_on - fgm) > 0 else 0.0
    orb_pct = (ro / ((gm["RO_TM"].sum() + gm["OPP_RD"].sum()) * min_share) * 100) if min_share else 0.0
    drb_pct = (rd / ((gm["RD_TM"].sum() + gm["OPP_RO"].sum()) * min_share) * 100) if min_share else 0.0
    trb_pct = (reb / ((gm["RO_TM"].sum() + gm["RD_TM"].sum() + gm["OPP_RO"].sum() + gm["OPP_RD"].sum()) * min_share) * 100) if min_share else 0.0

    # Last 5 games
    l5 = gm.tail(5)
    l5_p2 = l5["2PM"].sum() / l5["2PA"].sum() * 100 if l5["2PA"].sum() else 0.0
    l5_p3 = l5["3PM"].sum() / l5["3PA"].sum() * 100 if l5["3PA"].sum() else 0.0
    l5_tl = l5["FTM"].sum() / l5["FTA"].sum() * 100 if l5["FTA"].sum() else 0.0

    # Shot chart (match por inicial + apellido o camiseta, ya que shot_chart usa 'J. HUDSON' y boxscore usa 'Ja'heim Hudson')
    pbp_last = norm_pbp_name(player)
    p_first_ini = str(player).strip().upper()[:1]
    sc_team = sc[sc["Equipo"] == team].copy()
    sc_j_up = sc_team["Jugador"].fillna("").str.upper()
    if cam_str.isdigit():
        cam_int = int(cam_str)
        p_shots = sc_team[
            (sc_team["Camiseta"].fillna(-1).astype(int) == cam_int)
            & sc_j_up.str.endswith(pbp_last)
        ].copy()
    else:
        p_shots = pd.DataFrame(columns=sc.columns)
    if p_shots.empty:
        p_shots = sc_team[
            sc_j_up.str.startswith(p_first_ini + ".") & sc_j_up.str.endswith(pbp_last)
        ].copy()
    if p_shots.empty:
        p_shots = sc_team[sc_j_up.str.endswith(pbp_last)].copy()
    p_pbp_shots = pbp_s[
        (pbp_s["Equipo"] == team)
        & (pbp_s["Accion"].isin(["2pt", "3pt"]))
        & (pbp_s["Jugador"].fillna("").str.upper().str.endswith(pbp_last))
    ].copy()
    p_pbp_clean = p_pbp_shots[~p_pbp_shots["is_gt"]]
    gt_excluded = len(p_pbp_shots) - len(p_pbp_clean)
    made_clean = p_pbp_clean[p_pbp_clean["Exito"] == 1]

    def assist_split(df_m, acc):
        sub = df_m[df_m["Accion"] == acc]
        tot = len(sub)
        asist = int(((sub["next_accion"] == "assist") & (sub["next_equipo"] == team)).sum())
        pct = (asist / tot * 100) if tot else 0.0
        return tot, asist, tot - asist, pct

    m2_tot, m2_as, m2_solo, m2_pct = assist_split(made_clean, "2pt")
    m3_tot, m3_as, m3_solo, m3_pct = assist_split(made_clean, "3pt")

    # Single-game records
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

    # Automatic SWOT / FODA grounded in real numbers
    fort, deb, opo, ame = [], [], [], []
    if ts >= 58:
        fort.append(f"Alta eficiencia real de tiro ({ts:.1f}% TS% · {ppt:.2f} PPT).")
    elif ts < 51:
        deb.append(f"Eficiencia real baja ({ts:.1f}% TS% · {ppt:.2f} PPT).")
    if p2a >= 15 and (p2m / p2a * 100) >= 55:
        fort.append(f"Gran definición de 2 puntos ({p2m/p2a*100:.1f}% en {p2m}/{p2a}).")
    if p3a >= 20 and (p3m / p3a * 100) >= 36:
        fort.append(f"Amenaza exterior probada ({p3m/p3a*100:.1f}% en {p3m}/{p3a} triples).")
    elif p3a >= 15 and (p3m / p3a * 100) < 30:
        deb.append(f"Bajo acierto exterior ({p3m/p3a*100:.1f}% en {p3m}/{p3a} triples).")
        opo.append("Reducir intentos exteriores forzados y atacar más el aro.")
    if tov_pct <= 10:
        fort.append(f"Excelente cuidado del balón ({tov_pct:.1f}% TOV% · AST/BP {ast_bp:.1f}).")
    elif tov_pct >= 16:
        deb.append(f"Pérdidas elevadas ({tov_pct:.1f}% TOV% · AST/BP {ast_bp:.1f}).")
    if ast / pj >= 4.0:
        fort.append(f"Generación de juego destacada ({ast/pj:.1f} AST/PJ · {ast_pct:.1f}% AST%).")
    if reb / pj >= 6.5:
        fort.append(f"Sólida presencia en tableros ({reb/pj:.1f} REB/PJ · {drb_pct:.1f}% DRB%).")
    if fta >= 15 and (ftm / fta * 100) >= 80:
        fort.append(f"Fiabilidad en la línea de libres ({ftm/fta*100:.1f}% TL%).")
    elif fta >= 15 and (ftm / fta * 100) < 62:
        deb.append(f"Margen de mejora en libres ({ftm/fta*100:.1f}% TL% en {ftm}/{fta}).")
        opo.append("Capitalizar mejor los viajes a la línea para subir su TS%.")
    if l5["EFF"].mean() >= eff / pj + 2.5:
        opo.append(f"Forma reciente en alza: {l5['EFF'].mean():.1f} EFF en los últimos 5 PJ vs. {eff/pj:.1f} en la temporada.")
    elif l5["EFF"].mean() <= eff / pj - 2.5:
        ame.append(f"Tendencia reciente a la baja: {l5['EFF'].mean():.1f} EFF en los últimos 5 PJ vs. {eff/pj:.1f} en la temporada.")
    if p3a < 50 and p3a >= 15 and (p3m / p3a * 100) >= 42:
        ame.append(f"Muestra corta en triples ({p3a} intentos): probable regresión hacia la media.")
    if not opo:
        opo.append(f"Sostener el ritmo actual de producción ({pts/tmin*40:.1f} PTS/40 min) en cierres exigentes.")
    if not ame:
        ame.append("Mantener la eficiencia frente a defensas que ajusten ayudas específicas sobre su tiro.")
    if not fort:
        fort.append(f"Aporte consistente en rotación ({eff/pj:.1f} EFF/PJ en {tmin/pj:.1f} min).")
    if not deb:
        deb.append("Sin debilidades críticas visibles en la muestra actual.")

    sim = find_similar(league_df, player, team, top_k=3)
    sim_html = "".join(
        f'<li><strong>{html.escape(r["Jugador"])}</strong> ({html.escape(r["Equipo"])}): {r["PTS_40"]:.1f} PTS/40 · {r["REB_40"]:.1f} REB/40 · {r["AST_40"]:.1f} AST/40 · {r["TS%"]:.1f}% TS% · {r["3PAr"]:.1f}% 3PAr.</li>'
        for r in sim
    )

    court_svg = build_court_svg(p_shots)

    def li_block(items):
        return "".join(f"<li>{html.escape(x)}</li>" for x in items)

    doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(player)} — Ficha de Scouting LUB 26/27</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&display=swap" rel="stylesheet">
<style>
:root {{
  --paper: #FFFFFF;
  --ink: #111827;
  --ink2: #334155;
  --mute: #475569;
  --hair: #DCE2EA;
  --accent: #0F3578;
  --accent-2: #B91C1C;
  --pad-x: clamp(24px, 8vw, 88px);
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 48px var(--pad-x) 72px; font-family: "Inter", sans-serif; color: var(--ink); background: var(--paper); line-height: 1.55; }}
h1 {{ font-family: "Instrument Serif", serif; font-weight: 400; font-size: clamp(44px, 6vw, 68px); line-height: 1.02; margin: 0 0 8px; color: var(--ink); }}
.sub {{ font-size: 16px; color: var(--mute); margin: 0 0 18px; }}
.rule {{ border: 0; border-top: 2px solid var(--accent); margin: 0 0 32px; }}
h2 {{ font-family: "Instrument Serif", serif; font-weight: 400; font-size: 30px; margin: 44px 0 12px; border-bottom: 1.5px solid var(--accent); padding-bottom: 6px; color: var(--ink); }}
table {{ width: 100%; border-collapse: collapse; font-size: 14px; margin-bottom: 8px; }}
thead th {{ text-align: left; font-family: "JetBrains Mono", monospace; font-size: 12px; color: var(--mute); border-bottom: 2px solid var(--ink); padding: 8px 10px 8px 0; }}
tbody td {{ border-bottom: 1px solid var(--hair); padding: 9px 10px 9px 0; color: var(--ink2); }}
th.num, td.num {{ text-align: right; font-family: "JetBrains Mono", monospace; white-space: nowrap; }}
.note {{ font-size: 12.5px; color: var(--mute); margin: 6px 0 0; }}
.two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 28px; margin-top: 12px; }}
.swot {{ display: grid; grid-template-columns: 1fr 1fr; gap: 24px 36px; margin-top: 16px; }}
.swot-box {{ border-top: 3px solid var(--accent); padding-top: 10px; }}
.swot-box.warn {{ border-top-color: var(--accent-2); }}
.swot-box h3 {{ font-size: 13px; text-transform: uppercase; letter-spacing: 0.04em; margin: 0 0 8px; color: var(--ink); }}
.swot-box ul {{ margin: 0; padding-left: 18px; font-size: 14px; color: var(--ink2); }}
.swot-box li {{ margin-bottom: 5px; }}
figure {{ margin: 18px 0 0; }}
figcaption {{ font-size: 12.5px; color: var(--mute); margin-top: 8px; }}
.sim-list {{ padding-left: 18px; font-size: 14.5px; color: var(--ink2); }}
.sim-list li {{ margin-bottom: 6px; }}
@media screen and (max-width: 760px) {{ .two-col, .swot {{ grid-template-columns: 1fr; }} }}
@media print {{
  @page {{ size: A4; margin: 12mm 8mm; }}
  :root {{ --pad-x: 4mm; }}
  body {{ padding: 0 var(--pad-x) !important; }}
  h2 {{ margin-top: 24px !important; break-after: avoid; }}
  .swot, figure, table {{ break-inside: avoid; }}
}}
</style>
</head>
<body>
<main>
  <h1>{html.escape(player)}</h1>
  <p class="sub">{html.escape(team)} · Posición: {html.escape(pos_str)} · Dorsal {html.escape(cam_str)} · LUB 2026/2027</p>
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
      <tr>
        <td><strong>Temporada</strong></td><td class="num">{pj}</td><td class="num">{tmin/pj:.1f}</td><td class="num">{pts/pj:.1f}</td>
        <td class="num">{p2m/p2a*100 if p2a else 0:.1f}%</td><td class="num">{p3m/p3a*100 if p3a else 0:.1f}%</td><td class="num">{ftm/fta*100 if fta else 0:.1f}%</td>
        <td class="num">{reb/pj:.1f}</td><td class="num">{ast/pj:.1f}</td><td class="num">{rob/pj:.1f}</td><td class="num">{tap/pj:.1f}</td><td class="num">{eff/pj:.1f}</td>
      </tr>
      <tr>
        <td><strong>Últimos 5 PJ</strong></td><td class="num">{len(l5)}</td><td class="num">{l5['MIN_n'].mean():.1f}</td><td class="num">{l5['PTS'].mean():.1f}</td>
        <td class="num">{l5_p2:.1f}%</td><td class="num">{l5_p3:.1f}%</td><td class="num">{l5_tl:.1f}%</td>
        <td class="num">{l5['REB'].mean():.1f}</td><td class="num">{l5['AST'].mean():.1f}</td><td class="num">{l5['ROB'].mean():.1f}</td><td class="num">{l5['TAP'].mean():.1f}</td><td class="num">{l5['EFF'].mean():.1f}</td>
      </tr>
      <tr>
        <td><strong>Per-40 min</strong></td><td class="num">—</td><td class="num">40,0</td><td class="num">{pts/tmin*40:.1f}</td>
        <td class="num">—</td><td class="num">—</td><td class="num">—</td>
        <td class="num">{reb/tmin*40:.1f}</td><td class="num">{ast/tmin*40:.1f}</td><td class="num">{rob/tmin*40:.1f}</td><td class="num">{tap/tmin*40:.1f}</td><td class="num">{eff/tmin*40:.1f}</td>
      </tr>
    </tbody>
  </table>
  <p class="note">Plus/Minus promedio: {pm_avg:+.1f}. Volúmenes totales de tiro: {p2m}/{p2a} en 2P, {p3m}/{p3a} en 3P, {ftm}/{fta} en TL.</p>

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
  <p class="note">Filtro de <em>garbage time</em> (Q4 con |Ventaja| &gt; 20 pts): {gt_excluded} tiros excluidos de los splits asistidos vs. creados (fuente: <code>pbp.csv</code>).</p>

  <h2>Mapa de tiros en media cancha FIBA</h2>
  <figure>
    {court_svg}
    <figcaption>{len(p_shots)} tiros de campo registrados en <code>shot_chart.csv</code> durante la temporada LUB 26/27 (replegados a una sola media cancha).</figcaption>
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
  <p class="note">Calculado por distancia euclídea estandarizada sobre PTS/40, REB/40, AST/40, 3PAr, FTr, TS% y TOV% (mín. 5 PJ).</p>
</main>
</body>
</html>"""

    out_file = out_dir / f"ficha_{slugify(player)}.html"
    out_file.write_text(doc, encoding="utf-8")
    return out_file


def main():
    parser = argparse.ArgumentParser(description="Genera fichas HTML/PDF estilo Basketmática usando solo datos reales LUB 26/27")
    parser.add_argument("--dir", default="salida_fubb", help="Carpeta con boxscore_jugadores.csv, equipos_por_partido.csv, shot_chart.csv y pbp.csv")
    parser.add_argument("--out", default="fichas_jugadores", help="Carpeta destino para las fichas HTML")
    parser.add_argument("--jugador", help="Nombre exacto del jugador")
    parser.add_argument("--equipo", help="Genera fichas de todos los jugadores del equipo con >= 5 PJ")
    args = parser.parse_args()

    data_dir = Path(args.dir)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    jug, eq, sc, pbp_s, league_df = load_tables(data_dir)

    targets = []
    if args.jugador:
        m = jug[jug["Jugador"].str.lower() == args.jugador.lower()]
        if m.empty:
            raise SystemExit(f"No se encontró al jugador: {args.jugador}")
        for t in m["Equipo"].unique():
            targets.append((m["Jugador"].iloc[0], t))
    elif args.equipo:
        m = league_df[league_df["Equipo"].str.upper() == args.equipo.upper()]
        if m.empty:
            raise SystemExit(f"No se encontró el equipo: {args.equipo}")
        targets = list(zip(m["Jugador"], m["Equipo"]))
    else:
        raise SystemExit("Indicá --jugador o --equipo")

    for name, team in targets:
        f = generate_player_html(name, team, jug, eq, sc, pbp_s, league_df, out_dir)
        print(f"Generada: {f}")


if __name__ == "__main__":
    main()

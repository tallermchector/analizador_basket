#!/usr/bin/env python3
"""
Paso 4: Generador de Ficha Colectiva de Scouting de Equipo (LUB 26/27).

Incluye:
  - KPIs ejecutivos con ranking en la LUB (Temporada vs Últimos 5 PJ) y ATO / Pelota Viva / Clutch
  - Resumen ejecutivo automático de Claves Tácticas para el cuerpo técnico
  - Four Factors completos (Temporada + Rank LUB vs Últimos 5 PJ)
  - Mapa visual SVG de media cancha FIBA con las 5 zonas coloreadas vs promedio LUB + tabla de zonas
  - Top Quintetos (ORtg, DRtg, NetRtg, DRB% y Clutch, sin garbage time)
  - Rotación principal (con TS% ponderado real y enlaces a fichas individuales) + Duplas de asistencia
"""

import argparse
import html
from pathlib import Path

import pandas as pd

from lub_utils import (
    SANCIONES_LUB_26_27,
    build_zone_court_svg,
    parse_min,
    player_card_filename,
    resolve_data_dir,
    slugify,
    sort_fecha_key,
)


def _build_tactical_keys(
    exact_team: str,
    rk: pd.Series,
    n_teams: int,
    l5: pd.DataFrame,
    t_row: pd.Series | None,
    z_tm: pd.DataFrame,
    a_tm: pd.DataFrame,
) -> tuple[list[str], list[str], list[str]]:
    """Genera claves tácticas ejecutivas, fortalezas y focos vulnerables a partir de datos reales."""
    keys: list[str] = []
    fort: list[str] = []
    vuln: list[str] = []

    top_cut = max(2, int(round(n_teams * 0.30)))
    bot_cut = max(top_cut + 1, int(round(n_teams * 0.70)))

    # 1. Identidad ofensiva / defensiva y ritmo
    if rk["rk_ORtg"] <= top_cut and rk["rk_DRtg"] <= top_cut:
        fort.append(f"Equipo balanceado de élite: #{rk['rk_ORtg']} en ataque ({rk['ORtg']:.1f} ORtg) y #{rk['rk_DRtg']} en defensa ({rk['DRtg']:.1f} DRtg).")
    else:
        if rk["rk_ORtg"] <= top_cut:
            fort.append(f"Ataque de alto volumen/eficiencia: #{rk['rk_ORtg']} de {n_teams} en ORtg ({rk['ORtg']:.1f}) con {rk['eFG']:.1f}% eFG%.")
        elif rk["rk_ORtg"] >= bot_cut:
            vuln.append(f"Ofensiva contenida: #{rk['rk_ORtg']} de {n_teams} en ORtg ({rk['ORtg']:.1f}) y {rk['eFG']:.1f}% eFG%.")
        if rk["rk_DRtg"] <= top_cut:
            fort.append(f"Defensa sólida: #{rk['rk_DRtg']} de {n_teams} en DRtg ({rk['DRtg']:.1f}).")
        elif rk["rk_DRtg"] >= bot_cut:
            vuln.append(f"Vulnerabilidad defensiva: #{rk['rk_DRtg']} de {n_teams} en DRtg ({rk['DRtg']:.1f} pts/100 pos).")

    # 2. Four Factors diferenciales
    if rk["rk_ORB"] <= top_cut:
        fort.append(f"Dominio en rebote ofensivo: {rk['ORB']:.1f}% ORB% (#{rk['rk_ORB']}). Exige bloquear el rebote con los 5 jugadores.")
    if rk["rk_DRB"] >= bot_cut:
        vuln.append(f"Cede segundas oportunidades: {rk['DRB']:.1f}% DRB% (#{rk['rk_DRB']}). Atacar el rebote ofensivo es rentable.")
    if rk["rk_TOV"] >= bot_cut:
        vuln.append(f"Tendencia a pérdidas: {rk['TOV']:.1f}% TOV% (#{rk['rk_TOV']}). Presionar primera línea de pase.")
    elif rk["rk_TOV"] <= top_cut:
        fort.append(f"Cuida bien la pelota: apenas {rk['TOV']:.1f}% TOV% (#{rk['rk_TOV']}).")
    if rk["rk_FTr"] <= top_cut:
        fort.append(f"Genera muchas faltas: FTr de {rk['FTr']:.1f} (#{rk['rk_FTr']}). Defender vertical sin regalar bonus temprano.")

    # 3. Zonas calientes y frías
    if not z_tm.empty:
        z_valid = z_tm[z_tm["Intentos"] >= 15]
        if not z_valid.empty:
            hot = z_valid.sort_values("Dif_FG%_vs_LUB", ascending=False).iloc[0]
            cold = z_valid.sort_values("Dif_FG%_vs_LUB", ascending=True).iloc[0]
            if float(hot["Dif_FG%_vs_LUB"]) >= 1.5:
                keys.append(
                    f"Zona caliente a negar — {hot['Zona']}: tiran {hot['FG%']:.1f}% "
                    f"({hot['Dif_FG%_vs_LUB']:+.1f}% vs media LUB, {hot['Frec%']:.1f}% de sus tiros)."
                )
            if float(cold["Dif_FG%_vs_LUB"]) <= -1.5:
                keys.append(
                    f"Zona a conceder — {cold['Zona']}: solo {cold['FG%']:.1f}% "
                    f"({cold['Dif_FG%_vs_LUB']:+.1f}% vs media LUB en {int(cold['Intentos'])} intentos)."
                )

    # 4. PBP: ATO, pérdidas de pelota viva y dupla principal
    if t_row is not None:
        ato_ppp = float(t_row["ATO_PPP"])
        live_pct = float(t_row["TOV_Viva%"])
        if int(t_row["ATO_Posesiones"]) >= 10:
            if ato_ppp >= 1.05:
                keys.append(
                    f"Peligro tras Tiempo Muerto (ATO): producen {ato_ppp:.2f} PPP "
                    f"({int(t_row['ATO_Puntos'])} pts en {int(t_row['ATO_Posesiones'])} pos). Cambiar o negar la primera acción."
                )
            elif ato_ppp <= 0.75:
                vuln.append(f"Baja ejecución tras Tiempo Muerto: {ato_ppp:.2f} PPP en {int(t_row['ATO_Posesiones'])} posesiones ATO.")
        if live_pct >= 52.0:
            keys.append(
                f"Transición tras pérdida rival: {live_pct:.1f}% de sus pérdidas son de pelota viva (robos), "
                f"lo que abre ataques rápidos al presionar líneas de pase."
            )

    if not a_tm.empty:
        top_duo = a_tm.iloc[0]
        keys.append(
            f"Conexión principal a cortar: {top_duo['Asistente']} → {top_duo['Anotador']} "
            f"({int(top_duo['Asistencias'])} asistencias: {int(top_duo['2PT'])} de 2P / {int(top_duo['3PT'])} de 3P)."
        )

    # 5. Tendencia Últimos 5 PJ
    l5_net = float(l5["NetRtg"].mean())
    diff_net = l5_net - float(rk["NetRtg"])
    if abs(diff_net) >= 4.0 and len(l5) >= 3:
        trend = "alza" if diff_net > 0 else "baja"
        keys.append(
            f"Momento reciente a la {trend}: Net Rating de {l5_net:+.1f} en los últimos {len(l5)} PJ "
            f"(vs {rk['NetRtg']:+.1f} en la temporada)."
        )

    if not fort:
        fort.append(f"Perfil equilibrado en {int(rk['PJ'])} partidos ({int(rk['PG'])}-{int(rk['PJ'] - rk['PG'])}, {rk['Pace']:.1f} pos/PJ).")
    if not vuln:
        vuln.append("Sin debilidades estadísticas extremas en la muestra actual; priorizar ejecución en cierre.")
    if not keys:
        keys.append(f"Controlar el ritmo ({rk['Pace']:.1f} pos/PJ) y el volumen de triples ({rk['P3Ar']:.1f}% 3PAr).")

    return keys[:4], fort[:3], vuln[:3]


def build_team_report(
    team: str,
    data_dir: Path,
    out_dir: Path,
    link_players: bool = False,
    players_rel_dir: str = "jugadores",
) -> Path:
    eq = pd.read_csv(data_dir / "equipos_por_partido.csv", dtype={"Fecha": str})
    eq["sk"] = eq["Fecha"].apply(sort_fecha_key)

    # Rankings en la liga (1 = mejor)
    agg = eq.groupby("Equipo", as_index=False).agg(
        PJ=("ID_Partido", "count"),
        PG=("Gano", "sum"),
        ORtg=("ORtg", "mean"),
        DRtg=("DRtg", "mean"),
        NetRtg=("NetRtg", "mean"),
        Pace=("Posesiones_Est", "mean"),
        eFG=("eFG%", "mean"),
        TOV=("TOV%", "mean"),
        ORB=("ORB%", "mean"),
        DRB=("DRB%", "mean"),
        FTr=("FTr", "mean"),
        P3Ar=("3PAr", "mean"),
        AST=("AST%", "mean"),
    )
    n_teams = len(agg)
    agg["rk_ORtg"] = agg["ORtg"].rank(ascending=False, method="min").astype(int)
    agg["rk_DRtg"] = agg["DRtg"].rank(ascending=True, method="min").astype(int)
    agg["rk_Net"] = agg["NetRtg"].rank(ascending=False, method="min").astype(int)
    agg["rk_eFG"] = agg["eFG"].rank(ascending=False, method="min").astype(int)
    agg["rk_TOV"] = agg["TOV"].rank(ascending=True, method="min").astype(int)
    agg["rk_ORB"] = agg["ORB"].rank(ascending=False, method="min").astype(int)
    agg["rk_DRB"] = agg["DRB"].rank(ascending=False, method="min").astype(int)
    agg["rk_FTr"] = agg["FTr"].rank(ascending=False, method="min").astype(int)

    row_rk = agg[agg["Equipo"].str.upper() == team.upper()]
    if row_rk.empty:
        raise ValueError(f"No se encontró el equipo: {team}")
    rk = row_rk.iloc[0]
    exact_team = str(rk["Equipo"])

    tm_games = eq[eq["Equipo"] == exact_team].sort_values("sk")
    l5 = tm_games.tail(5)

    # Tendencias PBP (ATO, Pelota viva, Clutch, Asist%)
    tpbp_path = data_dir / "tendencias_pbp_equipo.csv"
    t_row = None
    if tpbp_path.exists():
        tpbp = pd.read_csv(tpbp_path)
        t_match = tpbp[tpbp["Equipo"] == exact_team]
        if not t_match.empty:
            t_row = t_match.iloc[0]

    # Zonas de tiro
    zonas_path = data_dir / "zonas_por_equipo.csv"
    z_tm = pd.DataFrame()
    if zonas_path.exists():
        zonas = pd.read_csv(zonas_path)
        z_tm = zonas[zonas["Equipo"] == exact_team].sort_values("Intentos", ascending=False)

    # Top Quintetos (prioriza >= 12 min; si no hay, cae a >= 3 min para torneos con pocos partidos)
    quint_path = data_dir / "quintetos.csv"
    q_tm = pd.DataFrame()
    q_min_label = "Mín. 12 min juntos"
    if quint_path.exists():
        quint = pd.read_csv(quint_path)
        q_all = quint[quint["Equipo"] == exact_team]
        q_tm = q_all[q_all["MIN"] >= 12.0].head(5)
        if q_tm.empty and not q_all.empty:
            q_tm = q_all.head(5)
            q_min_label = "Top 5 por minutos juntos"

    # Top duplas asistencia
    asist_path = data_dir / "conexiones_asistencias.csv"
    a_tm = pd.DataFrame()
    if asist_path.exists():
        asist = pd.read_csv(asist_path)
        a_tm = asist[asist["Equipo"] == exact_team].head(6)

    # Rotación principal: agrupar por Jugador (no por Camiseta/Posicion) + TS% ponderado por volumen
    jug = pd.read_csv(data_dir / "boxscore_jugadores.csv", dtype={"Fecha": str})
    jug["MIN_n"] = jug["MIN"].apply(parse_min)
    jug["sk"] = jug["Fecha"].apply(sort_fecha_key)
    j_sub = jug[(jug["Equipo"] == exact_team) & (jug["MIN_n"] > 0)].sort_values("sk")

    j_rows = []
    for pl_name, grp in j_sub.groupby("Jugador"):
        pj = len(grp)
        pts_sum = float(grp["PTS"].sum())
        fga_sum = float(grp["FGA"].sum())
        fta_sum = float(grp["FTA"].sum())
        ts_w = (pts_sum / (2.0 * (fga_sum + 0.44 * fta_sum)) * 100.0) if (fga_sum + 0.44 * fta_sum) else 0.0
        cam_vals = grp["Camiseta"].dropna()
        pos_vals = grp["Posicion"].dropna()
        cam_str = str(int(float(cam_vals.iloc[-1]))) if not cam_vals.empty and str(cam_vals.iloc[-1]).replace(".0", "").isdigit() else "—"
        pos_str = str(pos_vals.iloc[-1]).strip() if not pos_vals.empty else "—"
        j_rows.append({
            "Jugador": str(pl_name),
            "Camiseta": cam_str,
            "Posicion": pos_str or "—",
            "PJ": pj,
            "MIN": float(grp["MIN_n"].mean()),
            "PTS": pts_sum / pj,
            "REB": float(grp["REB"].mean()),
            "AST": float(grp["AST"].mean()),
            "TS": ts_w,
            "EFF": float(grp["EFF"].mean()),
        })
    j_tm = pd.DataFrame(j_rows).sort_values("MIN", ascending=False).head(10) if j_rows else pd.DataFrame()

    # Claves tácticas y FODA
    tactical_keys, fort_list, vuln_list = _build_tactical_keys(exact_team, rk, n_teams, l5, t_row, z_tm, a_tm)

    # Diagrama SVG de las 5 zonas FIBA
    court_zones_svg = build_zone_court_svg(z_tm, exact_team)

    z_rows_html = ""
    for _, zr in z_tm.iterrows():
        diff = float(zr["Dif_FG%_vs_LUB"])
        badge = f'<span style="color:#166534;font-weight:700;">{diff:+.1f}%</span>' if diff >= 1.2 else (
            f'<span style="color:#B91C1C;font-weight:700;">{diff:+.1f}%</span>' if diff <= -1.2 else f"{diff:+.1f}%"
        )
        pps_val = f"{zr['PPS']:.2f}" if "PPS" in zr else "—"
        z_rows_html += (
            f"<tr><td>{html.escape(str(zr['Zona']))}</td>"
            f"<td class='num'>{int(zr['Convertidos'])}/{int(zr['Intentos'])}</td>"
            f"<td class='num'>{zr['Frec%']:.1f}% <span class='mute'>({zr['Frec_Liga%']:.1f}%)</span></td>"
            f"<td class='num'><strong>{zr['FG%']:.1f}%</strong></td>"
            f"<td class='num'>{zr['FG_Liga%']:.1f}%</td>"
            f"<td class='num'>{pps_val}</td>"
            f"<td class='num'>{badge}</td></tr>"
        )
    if not z_rows_html:
        z_rows_html = "<tr><td colspan='7' class='mute'>Sin datos de zonas disponibles. Ejecutá 03_zonificacion_tiros.py.</td></tr>"

    q_rows_html = ""
    for _, qr in q_tm.iterrows():
        net = float(qr["NetRtg"])
        net_s = f"<strong style='color:{'#0F3578' if net >= 0 else '#B91C1C'};'>{net:+.1f}</strong>"
        q_rows_html += (
            f"<tr><td style='font-size:12px;'>{html.escape(str(qr['Quinteto']))}</td>"
            f"<td class='num'>{qr['MIN']:.1f}</td>"
            f"<td class='num'>{qr['ORtg']:.1f}</td>"
            f"<td class='num'>{qr['DRtg']:.1f}</td>"
            f"<td class='num'>{net_s}</td>"
            f"<td class='num'>{qr['DRB%']:.1f}%</td>"
            f"<td class='num'>{qr['MIN_Clutch']:.1f} ({int(qr['PM_Clutch']):+d})</td></tr>"
        )
    if not q_rows_html:
        q_rows_html = "<tr><td colspan='7' class='mute'>Sin quintetos con el mínimo de minutos requerido.</td></tr>"

    j_rows_html = ""
    for _, jr in j_tm.iterrows():
        pl_escaped = html.escape(str(jr["Jugador"]))
        card_fname = player_card_filename(exact_team, str(jr["Jugador"]))
        card_exists = (out_dir / players_rel_dir / card_fname).exists()
        if link_players or card_exists:
            pl_cell = f'<a class="pl-link" href="{players_rel_dir}/{card_fname}"><strong>{pl_escaped}</strong></a>'
        else:
            pl_cell = f"<strong>{pl_escaped}</strong>"
        j_rows_html += (
            f"<tr><td class='num'>#{html.escape(str(jr['Camiseta']))}</td>"
            f"<td>{pl_cell} <span class='mute'>({html.escape(str(jr['Posicion']))})</span></td>"
            f"<td class='num'>{int(jr['PJ'])}</td><td class='num'>{jr['MIN']:.1f}</td>"
            f"<td class='num'>{jr['PTS']:.1f}</td><td class='num'>{jr['REB']:.1f}</td>"
            f"<td class='num'>{jr['AST']:.1f}</td><td class='num'>{jr['TS']:.1f}%</td><td class='num'>{jr['EFF']:.1f}</td></tr>"
        )

    a_rows_html = "".join(
        f"<tr><td>{html.escape(str(ar['Asistente']))} &rarr; <strong>{html.escape(str(ar['Anotador']))}</strong></td>"
        f"<td class='num'>{int(ar['Asistencias'])}</td><td class='num'>{int(ar['2PT'])} / {int(ar['3PT'])}</td></tr>"
        for _, ar in a_tm.iterrows()
    )
    if not a_rows_html:
        a_rows_html = "<tr><td colspan='3' class='mute'>Sin registros de duplas de asistencia.</td></tr>"

    if t_row is not None:
        ato_val = f"{float(t_row['ATO_PPP']):.2f} PPP"
        ato_sub = (
            f"{int(t_row['ATO_Puntos'])} pts en {int(t_row['ATO_Posesiones'])} pos · "
            f"Pelota viva: {float(t_row['TOV_Viva%']):.1f}%"
        )
        clutch_txt = f"Clutch: {float(t_row['Clutch_MIN']):.1f} min ({int(t_row['Clutch_PM']):+d})"
        ast_splits_txt = (
            f" · 2P asist.: {float(t_row['2P_Asist%']):.1f}% · 3P asist.: {float(t_row['3P_Asist%']):.1f}%"
            if "2P_Asist%" in t_row
            else ""
        )
    else:
        ato_val = "—"
        ato_sub = "Ejecutar 02_analitica_pbp.py"
        clutch_txt = ""
        ast_splits_txt = ""

    sanction = SANCIONES_LUB_26_27.get(exact_team.upper())
    sanction_note = (
        f" · <em>Nota FUBB: quita administrativa de {sanction} pts en tabla clasificatoria.</em>"
        if sanction
        else ""
    )

    keys_html = "".join(f"<li>{html.escape(k)}</li>" for k in tactical_keys)
    fort_html = "".join(f"<li>{html.escape(f)}</li>" for f in fort_list)
    vuln_html = "".join(f"<li>{html.escape(v)}</li>" for v in vuln_list)

    doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Scouting Colectivo: {html.escape(exact_team)} — LUB 26/27</title>
<style>
:root {{ --ink:#111827; --ink2:#334155; --mute:#64748B; --hair:#DCE2EA; --accent:#0F3578; --warn:#B91C1C; --ok:#166534; }}
* {{ box-sizing: border-box; }}
body {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif; color: var(--ink); max-width: 1020px; margin: 0 auto; padding: 28px 26px 56px; line-height: 1.45; background: #fff; }}
h1 {{ font-size: 34px; margin: 0 0 4px; letter-spacing: -0.02em; }}
.sub {{ color: var(--mute); font-size: 14px; margin: 0 0 18px; border-bottom: 3px solid var(--accent); padding-bottom: 10px; }}
h2 {{ font-size: 16px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--accent); margin: 26px 0 8px; border-bottom: 1px solid var(--hair); padding-bottom: 4px; }}
.kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px; }}
.kpi {{ background: #F8FAFC; border: 1px solid var(--hair); border-top: 3px solid var(--accent); padding: 10px 12px; }}
.kpi .lbl {{ font-size: 11px; color: var(--mute); text-transform: uppercase; letter-spacing: 0.03em; }}
.kpi .val {{ font-size: 22px; font-weight: 700; margin-top: 2px; }}
.kpi .rk {{ font-size: 11.5px; color: var(--ink2); margin-top: 2px; }}
.tactical {{ background: #F8FAFC; border: 1px solid var(--hair); border-left: 4px solid var(--accent); padding: 12px 16px; margin-bottom: 14px; }}
.tactical h3 {{ margin: 0 0 6px; font-size: 13px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--accent); }}
.tactical ul {{ margin: 0; padding-left: 18px; font-size: 13.5px; color: var(--ink2); }}
.tactical li {{ margin-bottom: 4px; }}
.swot2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-bottom: 10px; }}
.box {{ border-top: 2.5px solid var(--ok); padding-top: 8px; }}
.box.warn {{ border-top-color: var(--warn); }}
.box h3 {{ font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; margin: 0 0 6px; }}
.box ul {{ margin: 0; padding-left: 18px; font-size: 13px; color: var(--ink2); }}
.box li {{ margin-bottom: 4px; }}
table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
th, td {{ padding: 6.5px 8px 6.5px 0; border-bottom: 1px solid var(--hair); text-align: left; }}
th.num, td.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
th {{ font-size: 11px; color: var(--mute); border-bottom: 2px solid var(--ink); text-transform: uppercase; }}
.mute {{ color: var(--mute); font-size: 11.5px; }}
.note {{ font-size: 12px; color: var(--mute); margin: 6px 0 0; }}
.grid2 {{ display: grid; grid-template-columns: 1.35fr 1fr; gap: 24px; align-items: start; }}
.zones-grid {{ display: grid; grid-template-columns: 1fr 1.15fr; gap: 20px; align-items: center; }}
a.pl-link {{ color: var(--accent); text-decoration: none; }}
a.pl-link:hover {{ text-decoration: underline; }}
@media screen and (max-width: 820px) {{
  .kpis {{ grid-template-columns: repeat(2, 1fr); }}
  .grid2, .zones-grid, .swot2 {{ grid-template-columns: 1fr; }}
}}
@media print {{
  @page {{ size: A4; margin: 10mm 8mm; }}
  body {{ padding: 0; max-width: none; }}
  h2 {{ break-after: avoid; margin-top: 18px; }}
  .tactical, .swot2, .zones-grid, table {{ break-inside: avoid; }}
}}
</style>
</head>
<body>
  <h1>Scouting Colectivo: {html.escape(exact_team)}</h1>
  <p class="sub">LUB 2026/2027 · Récord: {int(rk['PG'])}-{int(rk['PJ'] - rk['PG'])} ({int(rk['PJ'])} PJ) · Ritmo: {rk['Pace']:.1f} pos/PJ{(' · ' + clutch_txt) if clutch_txt else ''}{ast_splits_txt}{sanction_note}</p>

  <div class="kpis">
    <div class="kpi"><div class="lbl">Rating Ofensivo</div><div class="val">{rk['ORtg']:.1f}</div><div class="rk">#{rk['rk_ORtg']} de {n_teams} en LUB (Ult.5: {l5['ORtg'].mean():.1f})</div></div>
    <div class="kpi"><div class="lbl">Rating Defensivo</div><div class="val">{rk['DRtg']:.1f}</div><div class="rk">#{rk['rk_DRtg']} de {n_teams} en LUB (Ult.5: {l5['DRtg'].mean():.1f})</div></div>
    <div class="kpi"><div class="lbl">Net Rating</div><div class="val">{rk['NetRtg']:+.1f}</div><div class="rk">#{rk['rk_Net']} de {n_teams} en LUB (Ult.5: {l5['NetRtg'].mean():+.1f})</div></div>
    <div class="kpi"><div class="lbl">Tras Tiempo Muerto (ATO)</div><div class="val">{ato_val}</div><div class="rk">{ato_sub}</div></div>
  </div>

  <div class="tactical">
    <h3>Claves tácticas en 30 segundos</h3>
    <ul>{keys_html}</ul>
  </div>

  <div class="swot2">
    <div class="box"><h3>Fortalezas del equipo</h3><ul>{fort_html}</ul></div>
    <div class="box warn"><h3>Focos vulnerables</h3><ul>{vuln_html}</ul></div>
  </div>

  <h2>Four Factors y Perfil de Juego (Temporada vs. Últimos 5 PJ)</h2>
  <table>
    <thead><tr><th>Tramo</th><th class="num">eFG%</th><th class="num">TOV%</th><th class="num">ORB%</th><th class="num">DRB%</th><th class="num">FTr</th><th class="num">3PAr</th><th class="num">AST%</th><th class="num">Pace</th></tr></thead>
    <tbody>
      <tr>
        <td><strong>Temporada</strong> <span class="mute">(Rank LUB)</span></td>
        <td class="num">{rk['eFG']:.1f}% <span class="mute">(#{rk['rk_eFG']})</span></td>
        <td class="num">{rk['TOV']:.1f}% <span class="mute">(#{rk['rk_TOV']})</span></td>
        <td class="num">{rk['ORB']:.1f}% <span class="mute">(#{rk['rk_ORB']})</span></td>
        <td class="num">{rk['DRB']:.1f}% <span class="mute">(#{rk['rk_DRB']})</span></td>
        <td class="num">{rk['FTr']:.1f} <span class="mute">(#{rk['rk_FTr']})</span></td>
        <td class="num">{rk['P3Ar']:.1f}%</td>
        <td class="num">{rk['AST']:.1f}%</td>
        <td class="num">{rk['Pace']:.1f}</td>
      </tr>
      <tr>
        <td><strong>Últimos 5 PJ</strong></td>
        <td class="num">{l5['eFG%'].mean():.1f}%</td>
        <td class="num">{l5['TOV%'].mean():.1f}%</td>
        <td class="num">{l5['ORB%'].mean():.1f}%</td>
        <td class="num">{l5['DRB%'].mean():.1f}%</td>
        <td class="num">{l5['FTr'].mean():.1f}</td>
        <td class="num">{l5['3PAr'].mean():.1f}%</td>
        <td class="num">{l5['AST%'].mean():.1f}%</td>
        <td class="num">{l5['Posesiones_Est'].mean():.1f}</td>
      </tr>
    </tbody>
  </table>

  <h2>Distribución y Eficiencia de Tiro por Zona FIBA</h2>
  <div class="zones-grid">
    <div>{court_zones_svg}</div>
    <div>
      <table>
        <thead><tr><th>Zona</th><th class="num">Conv/Int</th><th class="num">Frec% (LUB)</th><th class="num">FG% Eq</th><th class="num">FG% LUB</th><th class="num">PPS</th><th class="num">Dif vs LUB</th></tr></thead>
        <tbody>{z_rows_html}</tbody>
      </table>
      <p class="note">Colores en cancha según diferencia de FG% respecto al promedio general de la LUB 26/27 en cada zona.</p>
    </div>
  </div>

  <h2>Quintetos Más Utilizados ({q_min_label} · sin garbage time)</h2>
  <table>
    <thead><tr><th>Quinteto en cancha</th><th class="num">MIN</th><th class="num">ORtg</th><th class="num">DRtg</th><th class="num">NetRtg</th><th class="num">DRB%</th><th class="num">Clutch (MIN / +/-)</th></tr></thead>
    <tbody>{q_rows_html}</tbody>
  </table>

  <h2>Rotación Principal y Conexiones de Asistencia</h2>
  <div class="grid2">
    <table>
      <thead><tr><th class="num">#</th><th>Jugador</th><th class="num">PJ</th><th class="num">MIN</th><th class="num">PTS</th><th class="num">REB</th><th class="num">AST</th><th class="num">TS%</th><th class="num">EFF</th></tr></thead>
      <tbody>{j_rows_html}</tbody>
    </table>
    <table>
      <thead><tr><th>Dupla (Asistente &rarr; Anotador)</th><th class="num">AST</th><th class="num">2P / 3P</th></tr></thead>
      <tbody>{a_rows_html}</tbody>
    </table>
  </div>
  <p class="note">TS% de rotación calculado ponderado sobre el volumen total de la temporada (PTS / 2*(FGA + 0.44*FTA)).</p>
</body>
</html>
"""
    out_path = out_dir / f"scouting_equipo_{slugify(exact_team)}.html"
    out_path.write_text(doc, encoding="utf-8")
    print(f"[04] Generada ficha colectiva: {out_path}")
    return out_path


def main():
    parser = argparse.ArgumentParser(description="Paso 4: Genera reporte de scouting colectivo de equipo")
    parser.add_argument("--dir", default=None, help="Carpeta con CSVs (autodetecta salida_fubb o .)")
    parser.add_argument("--out", default="reportes_scouting", help="Carpeta de salida de reportes HTML")
    parser.add_argument("--equipo", required=True, help="Nombre del equipo o 'TODOS'")
    parser.add_argument(
        "--links-jugadores",
        action="store_true",
        help="Enlaza cada jugador de la rotación a jugadores/ficha_{equipo}_{jugador}.html",
    )
    args = parser.parse_args()

    data_dir = resolve_data_dir(args.dir, ("equipos_por_partido.csv", "boxscore_jugadores.csv"))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    eq = pd.read_csv(data_dir / "equipos_por_partido.csv", dtype={"Fecha": str})
    teams = sorted(eq["Equipo"].unique()) if args.equipo.upper() == "TODOS" else [args.equipo]
    for tm in teams:
        build_team_report(tm, data_dir, out_dir, link_players=args.links_jugadores)


if __name__ == "__main__":
    main()

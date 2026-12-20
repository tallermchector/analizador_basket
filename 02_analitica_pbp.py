#!/usr/bin/env python3
"""
Paso 2: Analítica avanzada sobre Play-by-Play (Quintetos, Clutch, ATO, Asistencias y Garbage Time).

Genera en salida_fubb/:
  - quintetos.csv                 (stints de 5 jugadores, filtrando garbage time por defecto)
  - conexiones_asistencias.csv    (duplas Asistente -> Anotador, 2PT / 3PT)
  - tendencias_pbp_equipo.csv     (ATO PPP, pérdidas de pelota viva, Clutch y % tiros asistidos)
  - tiros_asistidos_jugador.csv   (splits 2P/3P asistidos vs creados por jugador, sin garbage time)
"""

import argparse
from collections import defaultdict
from pathlib import Path

import pandas as pd

from lub_utils import build_player_lookup, resolve_data_dir, resolve_full_name


def clock_to_sec(gt: str) -> float:
    s = str(gt).strip()
    if ":" not in s:
        return 0.0
    parts = s.split(":")
    try:
        return float(parts[0]) * 60.0 + float(parts[1])
    except ValueError:
        return 0.0


def main():
    parser = argparse.ArgumentParser(description="Paso 2: Analítica de Quintetos, Clutch, ATO y Asistencias")
    parser.add_argument("--dir", default=None, help="Carpeta con CSVs (autodetecta salida_fubb o .)")
    parser.add_argument("--min-min-quinteto", type=float, default=3.0, help="Minutos mínimos para exportar un quinteto")
    parser.add_argument(
        "--include-garbage-time",
        action="store_true",
        help="No filtrar garbage time (Q4 con |Ventaja| > 20) en quintetos",
    )
    args = parser.parse_args()

    data_dir = resolve_data_dir(args.dir, ("pbp.csv", "boxscore_jugadores.csv", "partidos.csv"))
    pbp = pd.read_csv(data_dir / "pbp.csv")
    jug = pd.read_csv(data_dir / "boxscore_jugadores.csv", dtype={"Fecha": str})
    part = pd.read_csv(data_dir / "partidos.csv", dtype={"Fecha": str})

    name_lookup = build_player_lookup(jug)
    pbp = pbp.sort_values(["ID_Partido", "ActionNumber"]).reset_index(drop=True)

    lineup_stats = defaultdict(lambda: {
        "Segundos": 0.0, "PTS_Favor": 0, "PTS_Contra": 0,
        "Poss_Est": 0.0, "RO": 0, "RD": 0, "OPP_RO": 0, "OPP_RD": 0,
        "Seg_Clutch": 0.0, "PTS_Favor_Clutch": 0, "PTS_Contra_Clutch": 0,
    })
    assist_pairs = defaultdict(lambda: {"Asistencias": 0, "2PT": 0, "3PT": 0})
    team_pbp = defaultdict(lambda: {
        "ATO_Posesiones": 0, "ATO_Puntos": 0,
        "TOV_Totales": 0, "TOV_Pelota_Viva": 0,
        "Clutch_Segundos": 0.0, "Clutch_PTS_Favor": 0, "Clutch_PTS_Contra": 0,
        "2P_Conv": 0, "2P_Asist": 0, "3P_Conv": 0, "3P_Asist": 0,
    })
    player_ast_splits = defaultdict(lambda: {
        "2P_Conv": 0, "2P_Asist": 0,
        "3P_Conv": 0, "3P_Asist": 0,
        "Tiros_GT_Excluidos": 0,
    })

    teams_by_game = {
        int(r["ID_Partido"]): (str(r["Local"]), str(r["Visitante"]))
        for _, r in part.iterrows()
    }

    for gid, g_pbp in pbp.groupby("ID_Partido"):
        gid_int = int(gid)
        if gid_int not in teams_by_game:
            continue
        local_tm, visit_tm = teams_by_game[gid_int]
        g_jug = jug[jug["ID_Partido"] == gid_int]

        # Inicializar quintetos con titulares
        on_court = {local_tm: set(), visit_tm: set()}
        for _, r in g_jug[g_jug["Titular"] == 1].iterrows():
            on_court[str(r["Equipo"])].add(str(r["Jugador"]).strip())

        evs = g_pbp.to_dict(orient="records")
        prev_per = 1
        prev_sec = 600.0
        ato_active = {local_tm: False, visit_tm: False}

        for i, ev in enumerate(evs):
            per = int(ev["Periodo"]) if pd.notna(ev["Periodo"]) else prev_per
            sec = clock_to_sec(ev["Reloj"])
            tm = str(ev["Equipo"]) if pd.notna(ev["Equipo"]) else ""
            acc = str(ev["Accion"]) if pd.notna(ev["Accion"]) else ""
            sub = str(ev["Subtipo"]) if pd.notna(ev["Subtipo"]) else ""
            exito_raw = str(ev["Exito"]).replace(".0", "").strip() if pd.notna(ev["Exito"]) else "0"
            exito = int(exito_raw) if exito_raw.isdigit() else 0
            try:
                lead = float(ev["Ventaja"]) if pd.notna(ev["Ventaja"]) else 0.0
            except (ValueError, TypeError):
                lead = 0.0

            if per != prev_per:
                prev_per = per
                prev_sec = 300.0 if per > 4 else 600.0
                # Reiniciar banderas ATO al cambiar de cuarto para no contaminar el siguiente periodo
                ato_active = {local_tm: False, visit_tm: False}

            dt = max(0.0, prev_sec - sec)
            is_clutch = (per >= 4) and (sec <= 300.0) and (abs(lead) <= 5.0)
            is_gt = (per == 4) and (abs(lead) > 20.0)
            count_lineup = args.include_garbage_time or (not is_gt)

            # Acumular tiempo en cancha para quintetos completos (5 jugadores)
            if dt > 0:
                for t_cur in (local_tm, visit_tm):
                    if count_lineup and len(on_court[t_cur]) == 5:
                        key = (t_cur, " | ".join(sorted(on_court[t_cur])))
                        lineup_stats[key]["Segundos"] += dt
                        if is_clutch:
                            lineup_stats[key]["Seg_Clutch"] += dt
                    if is_clutch:
                        team_pbp[t_cur]["Clutch_Segundos"] += dt

            prev_sec = sec

            # Sustituciones
            if acc == "substitution" and tm in on_court:
                full_p = resolve_full_name(tm, ev["Jugador"], ev["Camiseta"], name_lookup)
                if sub == "out":
                    on_court[tm].discard(full_p)
                elif sub == "in":
                    on_court[tm].add(full_p)
                continue

            # Tiempo muerto (activa bandera ATO para ese equipo)
            if acc == "timeout" and tm in ato_active:
                ato_active[tm] = True
                continue

            # Puntos
            pts_scored = 0
            if acc == "2pt" and exito == 1:
                pts_scored = 2
            elif acc == "3pt" and exito == 1:
                pts_scored = 3
            elif acc == "freethrow" and exito == 1:
                pts_scored = 1

            if pts_scored > 0 and tm in (local_tm, visit_tm):
                opp = visit_tm if tm == local_tm else local_tm
                if count_lineup and len(on_court[tm]) == 5:
                    lineup_stats[(tm, " | ".join(sorted(on_court[tm])))]["PTS_Favor"] += pts_scored
                    if is_clutch:
                        lineup_stats[(tm, " | ".join(sorted(on_court[tm])))]["PTS_Favor_Clutch"] += pts_scored
                if count_lineup and len(on_court[opp]) == 5:
                    lineup_stats[(opp, " | ".join(sorted(on_court[opp])))]["PTS_Contra"] += pts_scored
                    if is_clutch:
                        lineup_stats[(opp, " | ".join(sorted(on_court[opp])))]["PTS_Contra_Clutch"] += pts_scored
                if is_clutch:
                    team_pbp[tm]["Clutch_PTS_Favor"] += pts_scored
                    team_pbp[opp]["Clutch_PTS_Contra"] += pts_scored

            # Fin de posesión (tiro de campo, último libre o pérdida)
            end_poss = False
            if acc in ("2pt", "3pt"):
                end_poss = True
            elif acc == "turnover":
                end_poss = True
                if tm in team_pbp:
                    team_pbp[tm]["TOV_Totales"] += 1
                    if i + 1 < len(evs) and str(evs[i + 1].get("Accion")) == "steal":
                        team_pbp[tm]["TOV_Pelota_Viva"] += 1
            elif acc == "freethrow" and ("1of1" in sub or "2of2" in sub or "3of3" in sub):
                end_poss = True

            if end_poss and tm in (local_tm, visit_tm):
                opp = visit_tm if tm == local_tm else local_tm
                if count_lineup and len(on_court[tm]) == 5:
                    lineup_stats[(tm, " | ".join(sorted(on_court[tm])))]["Poss_Est"] += 1.0
                if count_lineup and len(on_court[opp]) == 5:
                    lineup_stats[(opp, " | ".join(sorted(on_court[opp])))]["Poss_Est"] += 1.0

                if ato_active[tm]:
                    team_pbp[tm]["ATO_Posesiones"] += 1
                    team_pbp[tm]["ATO_Puntos"] += pts_scored
                    ato_active[tm] = False

            # Rebotes por quinteto
            if acc == "rebound" and tm in (local_tm, visit_tm) and count_lineup:
                opp = visit_tm if tm == local_tm else local_tm
                if sub == "offensive":
                    if len(on_court[tm]) == 5:
                        lineup_stats[(tm, " | ".join(sorted(on_court[tm])))]["RO"] += 1
                    if len(on_court[opp]) == 5:
                        lineup_stats[(opp, " | ".join(sorted(on_court[opp])))]["OPP_RO"] += 1
                elif sub == "defensive":
                    if len(on_court[tm]) == 5:
                        lineup_stats[(tm, " | ".join(sorted(on_court[tm])))]["RD"] += 1
                    if len(on_court[opp]) == 5:
                        lineup_stats[(opp, " | ".join(sorted(on_court[opp])))]["OPP_RD"] += 1

            # Splits asistidos vs creados (excluyendo garbage time) y duplas de asistencia
            if acc in ("2pt", "3pt") and tm in (local_tm, visit_tm):
                scorer = resolve_full_name(tm, ev["Jugador"], ev["Camiseta"], name_lookup)
                if is_gt:
                    if scorer:
                        player_ast_splits[(tm, scorer)]["Tiros_GT_Excluidos"] += 1
                elif exito == 1:
                    has_assist = (
                        i + 1 < len(evs)
                        and str(evs[i + 1].get("Accion")) == "assist"
                        and str(evs[i + 1].get("Equipo")) == tm
                    )
                    if acc == "2pt":
                        team_pbp[tm]["2P_Conv"] += 1
                        if scorer:
                            player_ast_splits[(tm, scorer)]["2P_Conv"] += 1
                    else:
                        team_pbp[tm]["3P_Conv"] += 1
                        if scorer:
                            player_ast_splits[(tm, scorer)]["3P_Conv"] += 1

                    if has_assist:
                        nxt = evs[i + 1]
                        passer = resolve_full_name(tm, nxt["Jugador"], nxt["Camiseta"], name_lookup)
                        assist_pairs[(tm, passer, scorer)]["Asistencias"] += 1
                        if acc == "2pt":
                            assist_pairs[(tm, passer, scorer)]["2PT"] += 1
                            team_pbp[tm]["2P_Asist"] += 1
                            if scorer:
                                player_ast_splits[(tm, scorer)]["2P_Asist"] += 1
                        else:
                            assist_pairs[(tm, passer, scorer)]["3PT"] += 1
                            team_pbp[tm]["3P_Asist"] += 1
                            if scorer:
                                player_ast_splits[(tm, scorer)]["3P_Asist"] += 1

    # 1. Exportar quintetos.csv
    q_cols = [
        "Equipo", "Quinteto", "MIN", "PTS_Favor", "PTS_Contra", "PlusMinus",
        "ORtg", "DRtg", "NetRtg", "DRB%", "MIN_Clutch", "PM_Clutch",
    ]
    q_rows = []
    for (tm, lineup), st in lineup_stats.items():
        mins = st["Segundos"] / 60.0
        if mins < args.min_min_quinteto:
            continue
        poss = max(1.0, st["Poss_Est"] / 2.0)
        ortg = st["PTS_Favor"] / poss * 100.0
        drtg = st["PTS_Contra"] / poss * 100.0
        drb_pct = (st["RD"] / (st["RD"] + st["OPP_RO"]) * 100.0) if (st["RD"] + st["OPP_RO"]) else 0.0
        q_rows.append({
            "Equipo": tm,
            "Quinteto": lineup,
            "MIN": round(mins, 1),
            "PTS_Favor": st["PTS_Favor"],
            "PTS_Contra": st["PTS_Contra"],
            "PlusMinus": st["PTS_Favor"] - st["PTS_Contra"],
            "ORtg": round(ortg, 1),
            "DRtg": round(drtg, 1),
            "NetRtg": round(ortg - drtg, 1),
            "DRB%": round(drb_pct, 1),
            "MIN_Clutch": round(st["Seg_Clutch"] / 60.0, 1),
            "PM_Clutch": st["PTS_Favor_Clutch"] - st["PTS_Contra_Clutch"],
        })
    q_df = pd.DataFrame(q_rows, columns=q_cols)
    if not q_df.empty:
        q_df = q_df.sort_values(["Equipo", "MIN"], ascending=[True, False])
    q_df.to_csv(data_dir / "quintetos.csv", index=False, encoding="utf-8-sig")
    print(f"[02] Escrito: {data_dir / 'quintetos.csv'} ({len(q_df)} quintetos)")

    # 2. Exportar conexiones_asistencias.csv
    a_cols = ["Equipo", "Asistente", "Anotador", "Asistencias", "2PT", "3PT"]
    a_rows = [
        {"Equipo": tm, "Asistente": p, "Anotador": s, **v}
        for (tm, p, s), v in assist_pairs.items()
    ]
    a_df = pd.DataFrame(a_rows, columns=a_cols)
    if not a_df.empty:
        a_df = a_df.sort_values(["Equipo", "Asistencias"], ascending=[True, False])
    a_df.to_csv(data_dir / "conexiones_asistencias.csv", index=False, encoding="utf-8-sig")
    print(f"[02] Escrito: {data_dir / 'conexiones_asistencias.csv'} ({len(a_df)} duplas)")

    # 3. Exportar tendencias_pbp_equipo.csv
    t_cols = [
        "Equipo", "ATO_Posesiones", "ATO_Puntos", "ATO_PPP",
        "TOV_Totales", "TOV_Pelota_Viva", "TOV_Viva%",
        "Clutch_MIN", "Clutch_PM", "2P_Asist%", "3P_Asist%",
    ]
    t_rows = []
    for tm, v in team_pbp.items():
        ato_ppp = v["ATO_Puntos"] / v["ATO_Posesiones"] if v["ATO_Posesiones"] else 0.0
        live_pct = v["TOV_Pelota_Viva"] / v["TOV_Totales"] * 100.0 if v["TOV_Totales"] else 0.0
        p2_as_pct = v["2P_Asist"] / v["2P_Conv"] * 100.0 if v["2P_Conv"] else 0.0
        p3_as_pct = v["3P_Asist"] / v["3P_Conv"] * 100.0 if v["3P_Conv"] else 0.0
        t_rows.append({
            "Equipo": tm,
            "ATO_Posesiones": v["ATO_Posesiones"],
            "ATO_Puntos": v["ATO_Puntos"],
            "ATO_PPP": round(ato_ppp, 2),
            "TOV_Totales": v["TOV_Totales"],
            "TOV_Pelota_Viva": v["TOV_Pelota_Viva"],
            "TOV_Viva%": round(live_pct, 1),
            "Clutch_MIN": round(v["Clutch_Segundos"] / 60.0, 1),
            "Clutch_PM": v["Clutch_PTS_Favor"] - v["Clutch_PTS_Contra"],
            "2P_Asist%": round(p2_as_pct, 1),
            "3P_Asist%": round(p3_as_pct, 1),
        })
    t_df = pd.DataFrame(t_rows, columns=t_cols)
    if not t_df.empty:
        t_df = t_df.sort_values("Equipo")
    t_df.to_csv(data_dir / "tendencias_pbp_equipo.csv", index=False, encoding="utf-8-sig")
    print(f"[02] Escrito: {data_dir / 'tendencias_pbp_equipo.csv'} ({len(t_df)} equipos)")

    # 4. Exportar tiros_asistidos_jugador.csv
    pa_cols = [
        "Equipo", "Jugador", "2P_Conv", "2P_Asist", "2P_Asist%",
        "3P_Conv", "3P_Asist", "3P_Asist%", "Tiros_GT_Excluidos",
    ]
    pa_rows = []
    for (tm, pl), v in player_ast_splits.items():
        pa_rows.append({
            "Equipo": tm,
            "Jugador": pl,
            "2P_Conv": v["2P_Conv"],
            "2P_Asist": v["2P_Asist"],
            "2P_Asist%": round(v["2P_Asist"] / v["2P_Conv"] * 100.0, 1) if v["2P_Conv"] else 0.0,
            "3P_Conv": v["3P_Conv"],
            "3P_Asist": v["3P_Asist"],
            "3P_Asist%": round(v["3P_Asist"] / v["3P_Conv"] * 100.0, 1) if v["3P_Conv"] else 0.0,
            "Tiros_GT_Excluidos": v["Tiros_GT_Excluidos"],
        })
    pa_df = pd.DataFrame(pa_rows, columns=pa_cols)
    if not pa_df.empty:
        pa_df = pa_df.sort_values(["Equipo", "Jugador"])
    pa_df.to_csv(data_dir / "tiros_asistidos_jugador.csv", index=False, encoding="utf-8-sig")
    print(f"[02] Escrito: {data_dir / 'tiros_asistidos_jugador.csv'} ({len(pa_df)} jugadores)")


if __name__ == "__main__":
    main()

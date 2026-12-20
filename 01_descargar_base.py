#!/usr/bin/env python3
"""
Paso 1: Descarga feeds JSON de FIBA LiveStats (LUB 26/27) y genera tablas base + Four Factors.

Endpoint verificado:
    https://fibalivestats.dcd.shared.geniussports.com/data/{ID_Partido}/data.json

Genera en salida_fubb/:
  - raw_json/{id}.json           (caché reanudable del JSON crudo)
  - partidos.csv                 (metadatos, parciales Q1-Q4/OT, DTs, terna arbitral)
  - equipos_por_partido.csv      (boxscore + Four Factors completos + ORtg/DRtg/NetRtg)
  - boxscore_jugadores.csv       (boxscore individual + +/- + EFF + eFG%/TS%)
  - shot_chart.csv               (coordenadas X, Y de cada tiro)
  - pbp.csv                      (play-by-play acción por acción)
  - lub_26_27_completo.xlsx      (si pandas y openpyxl están instalados, salvo --no-excel)
"""

import argparse
import csv
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False

BASE_JSON_URL = "https://fibalivestats.dcd.shared.geniussports.com/data/{game_id}/data.json"
COMPETITION_JSON_URL = "https://fibalivestats.dcd.shared.geniussports.com/data/competition/48785.json"


def safe_div(num: float, den: float, mult: float = 1.0) -> float:
    return round((num / den) * mult, 2) if den else 0.0


def load_game_data(raw_payload: dict[str, Any]) -> dict[str, Any] | None:
    """Admite tanto el JSON crudo de FIBA LiveStats como wrappers capturados por Playwright."""
    if "tm" in raw_payload:
        return raw_payload
    for item in raw_payload.get("api_responses", []):
        if "data.json" in item.get("url", "") and isinstance(item.get("data"), dict) and "tm" in item["data"]:
            return item["data"]
    return None


def download_json(game_id: str, out_raw_dir: Path, timeout: int = 20) -> tuple[dict[str, Any] | None, bool]:
    """Devuelve (payload, from_cache). Si existe en raw_json/, evita el request HTTP."""
    raw_file = out_raw_dir / f"{game_id}.json"
    if raw_file.exists():
        with open(raw_file, "r", encoding="utf-8") as f:
            return json.load(f), True

    url = BASE_JSON_URL.format(game_id=game_id)
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
            "Referer": "https://www.fubb.org.uy/",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        with open(raw_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        return data, False
    except urllib.error.HTTPError as e:
        print(f"  [HTTP {e.code}] {game_id}: {url}")
    except Exception as e:
        print(f"  [ERR] {game_id}: {e}")
    return None, False


def est_possessions(tm: dict[str, Any], opp: dict[str, Any]) -> float:
    """Fórmula estándar de posesiones FIBA/NBA (Oliver) promediando ambos equipos."""
    def team_poss(t: dict[str, Any], o: dict[str, Any]) -> float:
        fga = t.get("tot_sFieldGoalsAttempted", 0) or 0
        fta = t.get("tot_sFreeThrowsAttempted", 0) or 0
        orb = t.get("tot_sReboundsOffensive", 0) or 0
        drb_opp = o.get("tot_sReboundsDefensive", 0) or 0
        fgm = t.get("tot_sFieldGoalsMade", 0) or 0
        tov = t.get("tot_sTurnovers", 0) or 0
        orb_pct_term = orb / (orb + drb_opp) if (orb + drb_opp) else 0
        return fga + 0.44 * fta - 1.07 * orb_pct_term * (fga - fgm) + tov

    return round(0.5 * (team_poss(tm, opp) + team_poss(opp, tm)), 2)


def get_official(officials: dict[str, Any], key: str) -> str:
    ref = officials.get(key) or {}
    return (ref.get("name") or "").strip()


def parse_match(meta: dict[str, str], data: dict[str, Any]):
    game_id = meta.get("ID_Partido", "")
    fecha = meta.get("Fecha", "")
    sede = meta.get("Sede", "")
    t1 = data.get("tm", {}).get("1", {})
    t2 = data.get("tm", {}).get("2", {})
    officials = data.get("officials") or {}

    match_row = {
        "ID_Partido": game_id,
        "Fecha": fecha,
        "Fase": meta.get("Fase", ""),
        "Sede": sede,
        "Local": t1.get("name", meta.get("Local", "")),
        "Cod_Local": t1.get("code", ""),
        "PTS_Local": t1.get("score", 0),
        "Visitante": t2.get("name", meta.get("Visitante", "")),
        "Cod_Visitante": t2.get("code", ""),
        "PTS_Visitante": t2.get("score", 0),
        "DT_Local": t1.get("coach", ""),
        "DT_Visitante": t2.get("coach", ""),
        "Q1_Local": t1.get("p1_score", ""), "Q1_Visita": t2.get("p1_score", ""),
        "Q2_Local": t1.get("p2_score", ""), "Q2_Visita": t2.get("p2_score", ""),
        "Q3_Local": t1.get("p3_score", ""), "Q3_Visita": t2.get("p3_score", ""),
        "Q4_Local": t1.get("p4_score", ""), "Q4_Visita": t2.get("p4_score", ""),
        "OT_Local": t1.get("p5_score", ""), "OT_Visita": t2.get("p5_score", ""),
        "En_OT": data.get("inOT", 0),
        "Cambios_Liderazgo": t1.get("tot_sLeadChanges", 0),
        "Empates": t1.get("tot_sTimesScoresLevel", 0),
        "Arbitro_1": get_official(officials, "referee1"),
        "Arbitro_2": get_official(officials, "referee2"),
        "Arbitro_3": get_official(officials, "referee3"),
        "URL_Partido": meta.get("URL_Partido") or f"https://www.fubb.org.uy/partido/{game_id}",
    }

    poss = est_possessions(t1, t2)
    team_rows, player_rows, shot_rows = [], [], []

    for side, tm, opp in (("Local", t1, t2), ("Visitante", t2, t1)):
        fgm = tm.get("tot_sFieldGoalsMade", 0) or 0
        fga = tm.get("tot_sFieldGoalsAttempted", 0) or 0
        p3m = tm.get("tot_sThreePointersMade", 0) or 0
        p3a = tm.get("tot_sThreePointersAttempted", 0) or 0
        p2m = tm.get("tot_sTwoPointersMade", 0) or 0
        p2a = tm.get("tot_sTwoPointersAttempted", 0) or 0
        ftm = tm.get("tot_sFreeThrowsMade", 0) or 0
        fta = tm.get("tot_sFreeThrowsAttempted", 0) or 0
        ro = tm.get("tot_sReboundsOffensive", 0) or 0
        rd = tm.get("tot_sReboundsDefensive", 0) or 0
        opp_ro = opp.get("tot_sReboundsOffensive", 0) or 0
        opp_rd = opp.get("tot_sReboundsDefensive", 0) or 0
        ast = tm.get("tot_sAssists", 0) or 0
        tov = tm.get("tot_sTurnovers", 0) or 0
        pts = tm.get("score", 0) or 0
        opp_pts = opp.get("score", 0) or 0
        ortg = safe_div(pts, poss, 100)
        drtg = safe_div(opp_pts, poss, 100)

        team_rows.append({
            "ID_Partido": game_id,
            "Fecha": fecha,
            "Condicion": side,
            "Equipo": tm.get("name", ""),
            "Codigo": tm.get("code", ""),
            "Rival": opp.get("name", ""),
            "Gano": 1 if pts > opp_pts else 0,
            "PTS": pts, "PTS_Rival": opp_pts, "Dif": pts - opp_pts,
            "FGM": fgm, "FGA": fga, "TC%": safe_div(fgm, fga, 100),
            "2PM": p2m, "2PA": p2a, "2P%": safe_div(p2m, p2a, 100),
            "3PM": p3m, "3PA": p3a, "3P%": safe_div(p3m, p3a, 100),
            "FTM": ftm, "FTA": fta, "TL%": safe_div(ftm, fta, 100),
            "RO": ro, "RD": rd,
            "REB_Tot": tm.get("tot_sReboundsTotal", 0),
            "REB_Equipo": tm.get("tot_sReboundsTeam", 0),
            "AST": ast, "TOV": tov,
            "ROB": tm.get("tot_sSteals", 0),
            "TAP": tm.get("tot_sBlocks", 0),
            "FP": tm.get("tot_sFoulsPersonal", 0),
            "FR": tm.get("tot_sFoulsOn", 0),
            "PTS_Pintura": tm.get("tot_sPointsInThePaint", 0),
            "PTS_Tras_Perdida": tm.get("tot_sPointsFromTurnovers", 0),
            "PTS_2da_Oportunidad": tm.get("tot_sPointsSecondChance", 0),
            "PTS_Contraataque": tm.get("tot_sPointsFastBreak", 0),
            "PTS_Banco": tm.get("tot_sBenchPoints", 0),
            "Max_Ventaja": tm.get("tot_sBiggestLead", 0),
            "Max_Racha": tm.get("tot_sBiggestScoringRun", 0),
            "Min_Ganando": round(tm.get("tot_sTimeLeading", 0) or 0, 2),
            "Posesiones_Est": poss,
            "eFG%": safe_div(fgm + 0.5 * p3m, fga, 100),
            "TS%": safe_div(pts, 2 * (fga + 0.44 * fta), 100),
            "TOV%": safe_div(tov, poss, 100),
            "ORB%": safe_div(ro, ro + opp_rd, 100),
            "DRB%": safe_div(rd, rd + opp_ro, 100),
            "FTr": safe_div(fta, fga, 100),
            "3PAr": safe_div(p3a, fga, 100),
            "AST%": safe_div(ast, fgm, 100),
            "ORtg": ortg,
            "DRtg": drtg,
            "NetRtg": round(ortg - drtg, 2),
            "EFF": tm.get("tot_eff_1", 0),
        })

        for _, pl in (tm.get("pl") or {}).items():
            p_fgm = pl.get("sFieldGoalsMade", 0) or 0
            p_fga = pl.get("sFieldGoalsAttempted", 0) or 0
            p_3m = pl.get("sThreePointersMade", 0) or 0
            p_3a = pl.get("sThreePointersAttempted", 0) or 0
            p_2m = pl.get("sTwoPointersMade", 0) or 0
            p_2a = pl.get("sTwoPointersAttempted", 0) or 0
            p_ftm = pl.get("sFreeThrowsMade", 0) or 0
            p_fta = pl.get("sFreeThrowsAttempted", 0) or 0
            p_pts = pl.get("sPoints", 0) or 0
            full_name = f"{pl.get('firstName', '')} {pl.get('familyName', '')}".strip()

            player_rows.append({
                "ID_Partido": game_id,
                "Fecha": fecha,
                "Equipo": tm.get("name", ""),
                "Rival": opp.get("name", ""),
                "Condicion": side,
                "Jugador": full_name or pl.get("name", ""),
                "Camiseta": pl.get("shirtNumber", ""),
                "Posicion": pl.get("playingPosition", ""),
                "Titular": pl.get("starter", 0),
                "MIN": pl.get("sMinutes", "0:00"),
                "PTS": p_pts,
                "FGM": p_fgm, "FGA": p_fga, "TC%": safe_div(p_fgm, p_fga, 100),
                "2PM": p_2m, "2PA": p_2a, "2P%": safe_div(p_2m, p_2a, 100),
                "3PM": p_3m, "3PA": p_3a, "3P%": safe_div(p_3m, p_3a, 100),
                "FTM": p_ftm, "FTA": p_fta, "TL%": safe_div(p_ftm, p_fta, 100),
                "RO": pl.get("sReboundsOffensive", 0),
                "RD": pl.get("sReboundsDefensive", 0),
                "REB": pl.get("sReboundsTotal", 0),
                "AST": pl.get("sAssists", 0),
                "TOV": pl.get("sTurnovers", 0),
                "ROB": pl.get("sSteals", 0),
                "TAP": pl.get("sBlocks", 0),
                "TAP_Rec": pl.get("sBlocksReceived", 0),
                "FP": pl.get("sFoulsPersonal", 0),
                "FR": pl.get("sFoulsOn", 0),
                "PTS_Pintura": pl.get("sPointsInThePaint", 0),
                "PTS_2da_Op": pl.get("sPointsSecondChance", 0),
                "PTS_Contraataque": pl.get("sPointsFastBreak", 0),
                "PlusMinus": pl.get("sPlusMinusPoints", 0),
                "EFF": pl.get("eff_1", 0),
                "eFG%": safe_div(p_fgm + 0.5 * p_3m, p_fga, 100),
                "TS%": safe_div(p_pts, 2 * (p_fga + 0.44 * p_fta), 100),
            })

        for sh in (tm.get("shot") or []):
            shot_rows.append({
                "ID_Partido": game_id,
                "Fecha": fecha,
                "Equipo": tm.get("name", ""),
                "Jugador": sh.get("player", ""),
                "Camiseta": sh.get("shirtNumber", ""),
                "Periodo": sh.get("per", ""),
                "Tipo": sh.get("actionType", ""),
                "Subtipo": sh.get("subType", ""),
                "Anotado": sh.get("r", 0),
                "X": sh.get("x", ""),
                "Y": sh.get("y", ""),
                "ActionNumber": sh.get("actionNumber", ""),
            })

    pbp_rows = []
    team_name_by_tno = {"0": "", "1": t1.get("name", ""), "2": t2.get("name", "")}
    for ev in (data.get("pbp") or []):
        pbp_rows.append({
            "ID_Partido": game_id,
            "Periodo": ev.get("period", ""),
            "Reloj": ev.get("gt", ""),
            "Score_Local": ev.get("s1", ""),
            "Score_Visita": ev.get("s2", ""),
            "Ventaja": ev.get("lead", ""),
            "Equipo": team_name_by_tno.get(str(ev.get("tno", 0)), ""),
            "Jugador": ev.get("player", ""),
            "Camiseta": ev.get("shirtNumber", ""),
            "Accion": ev.get("actionType", ""),
            "Subtipo": ev.get("subType", ""),
            "Exito": ev.get("success", ""),
            "Qualifiers": ",".join(ev.get("qualifier") or []),
            "ActionNumber": ev.get("actionNumber", ""),
        })

    return match_row, team_rows, player_rows, shot_rows, pbp_rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"[01] Escrito: {path} ({len(rows)} filas)")


def main():
    parser = argparse.ArgumentParser(description="Paso 1: Descarga JSON FIBA LiveStats y genera CSVs base")
    parser.add_argument("--csv", default="partidos_lub_26_27.csv", help="CSV maestro de partidos")
    parser.add_argument("--out", default="salida_fubb", help="Carpeta de salida")
    parser.add_argument("--only-local", action="store_true", help="No descarga de internet; usa raw_json/")
    parser.add_argument("--delay", type=float, default=0.25, help="Pausa entre descargas HTTP (seg)")
    parser.add_argument("--no-excel", action="store_true", help="Omitir generación de lub_26_27_completo.xlsx")
    args = parser.parse_args()

    csv_path = Path(args.csv)
    if not csv_path.exists():
        raise FileNotFoundError(f"No se encontró {csv_path}")

    with open(csv_path, "r", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r.get("Estado") == "Finalizado"]

    out_dir = Path(args.out)
    out_raw_dir = out_dir / "raw_json"
    out_raw_dir.mkdir(parents=True, exist_ok=True)

    all_matches, all_teams, all_players, all_shots, all_pbp = [], [], [], [], []
    ok, fail, cached = 0, 0, 0

    for i, meta in enumerate(rows, 1):
        gid = meta["ID_Partido"]
        raw_file = out_raw_dir / f"{gid}.json"
        if args.only_local:
            if not raw_file.exists():
                continue
            raw = json.loads(raw_file.read_text(encoding="utf-8"))
            from_cache = True
        else:
            raw, from_cache = download_json(gid, out_raw_dir)

        if not raw:
            fail += 1
            continue
        data = load_game_data(raw)
        if not data:
            print(f"  [SIN DATA] {gid}")
            fail += 1
            continue

        m_row, t_rows, p_rows, s_rows, pbp_rows = parse_match(meta, data)
        all_matches.append(m_row)
        all_teams.extend(t_rows)
        all_players.extend(p_rows)
        all_shots.extend(s_rows)
        all_pbp.extend(pbp_rows)
        ok += 1
        if from_cache:
            cached += 1
        tag = "CACHE" if from_cache else "DL"
        print(
            f"[01] [{i}/{len(rows)}] {tag:5s} {gid} | "
            f"{m_row['Local']} {m_row['PTS_Local']}-{m_row['PTS_Visitante']} {m_row['Visitante']}"
        )

        # Solo dormir si realmente hicimos una petición HTTP
        if not args.only_local and not from_cache and i < len(rows):
            time.sleep(args.delay)

    write_csv(out_dir / "partidos.csv", all_matches)
    write_csv(out_dir / "equipos_por_partido.csv", all_teams)
    write_csv(out_dir / "boxscore_jugadores.csv", all_players)
    write_csv(out_dir / "shot_chart.csv", all_shots)
    write_csv(out_dir / "pbp.csv", all_pbp)

    if HAS_PANDAS and all_matches and not args.no_excel:
        xlsx_path = out_dir / "lub_26_27_completo.xlsx"
        try:
            with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
                pd.DataFrame(all_matches).to_excel(writer, sheet_name="Partidos", index=False)
                pd.DataFrame(all_teams).to_excel(writer, sheet_name="Equipos", index=False)
                pd.DataFrame(all_players).to_excel(writer, sheet_name="Jugadores", index=False)
                pd.DataFrame(all_shots).to_excel(writer, sheet_name="ShotChart", index=False)
            print(f"[01] Escrito: {xlsx_path} (4 hojas; pbp queda en pbp.csv)")
        except Exception as e:
            print(f"[01] Aviso: no se pudo generar Excel ({e}). Los CSV están completos.")

    print(f"[01] Resumen: {ok} partidos procesados ({cached} en caché, {ok - cached} descargados) | {fail} fallidos")


if __name__ == "__main__":
    main()

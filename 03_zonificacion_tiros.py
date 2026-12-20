#!/usr/bin/env python3
"""
Paso 3: Clasificación espacial de tiros en 5 zonas FIBA y benchmarks de eficiencia LUB.

Genera en salida_fubb/:
  - shot_chart_zonas.csv        (tiros con Zona, Dist_M, Puntos_Tiro y Jugador_Completo)
  - zonas_liga_benchmark.csv    (Frec_Liga%, FG_Liga%, PPS_Liga por zona)
  - zonas_por_equipo.csv        (perfil de cada equipo vs benchmark LUB)
  - zonas_por_jugador.csv       (perfil de cada jugador vs benchmark LUB)
"""

import argparse
import math
from pathlib import Path

import pandas as pd

from lub_utils import build_player_lookup, resolve_data_dir, resolve_full_name


def classify_fiba_zone(x_val: float, y_val: float, shot_type: str) -> tuple[str, float]:
    """Convierte (X,Y) de FIBA LiveStats (0-100) a metros reales y asigna zona táctica."""
    xf = 100.0 - x_val if x_val > 50.0 else x_val
    yf = 100.0 - y_val if x_val > 50.0 else y_val

    # Cancha FIBA: 28m largo (14m media cancha) x 15m ancho. Aro a 1.575m de línea de fondo.
    xm = (xf / 50.0) * 14.0
    ym = (yf / 100.0) * 15.0
    dist = math.hypot(xm - 1.575, ym - 7.5)

    is_3 = str(shot_type).strip() == "3pt" or dist >= 6.65
    if is_3:
        # Triple de esquina: líneas laterales (ym <= 1.5 o ym >= 13.5) cerca de fondo (xm <= 3.1)
        if xm <= 3.1 and (ym <= 1.5 or ym >= 13.5):
            return "Triple Esquina", round(dist, 2)
        return "Triple Frontal / 45°", round(dist, 2)

    if dist <= 1.45:
        return "Aro / Zona Restringida", round(dist, 2)
    if xm <= 5.8 and 5.05 <= ym <= 9.95:
        return "Pintura No Restringida", round(dist, 2)
    return "Media Distancia", round(dist, 2)


def main():
    parser = argparse.ArgumentParser(description="Paso 3: Zonificación espacial de tiros FIBA")
    parser.add_argument("--dir", default=None, help="Carpeta con CSVs (autodetecta salida_fubb o .)")
    args = parser.parse_args()

    data_dir = resolve_data_dir(args.dir, ("shot_chart.csv",))
    sc = pd.read_csv(data_dir / "shot_chart.csv", dtype={"Fecha": str})
    sc = sc.dropna(subset=["X", "Y"]).copy()

    if sc.empty:
        print("[03] Aviso: shot_chart.csv sin tiros con coordenadas (X, Y).")
        return

    # Resolver nombres completos desde boxscore_jugadores.csv si existe
    jug_path = data_dir / "boxscore_jugadores.csv"
    name_lookup = build_player_lookup(pd.read_csv(jug_path, dtype={"Fecha": str})) if jug_path.exists() else {}

    zonas, dists, full_names = [], [], []
    for _, r in sc.iterrows():
        z, d = classify_fiba_zone(float(r["X"]), float(r["Y"]), r["Tipo"])
        zonas.append(z)
        dists.append(d)
        full_names.append(
            resolve_full_name(str(r["Equipo"]), r.get("Jugador", ""), r.get("Camiseta"), name_lookup)
        )

    sc["Jugador_Completo"] = full_names
    sc["Zona"] = zonas
    sc["Dist_M"] = dists
    sc["Puntos_Tiro"] = [
        (3 if z.startswith("Triple") else 2) if int(anot) == 1 else 0
        for z, anot in zip(sc["Zona"], sc["Anotado"])
    ]
    sc.to_csv(data_dir / "shot_chart_zonas.csv", index=False, encoding="utf-8-sig")
    print(f"[03] Escrito: {data_dir / 'shot_chart_zonas.csv'} ({len(sc)} tiros)")

    # Benchmark de liga por zona
    tot_liga = len(sc)
    bench = (
        sc.groupby("Zona", as_index=False)
        .agg(Intentos=("Anotado", "count"), Convertidos=("Anotado", "sum"), Puntos=("Puntos_Tiro", "sum"))
    )
    bench["Frec_Liga%"] = (bench["Intentos"] / tot_liga * 100).round(1)
    bench["FG_Liga%"] = (bench["Convertidos"] / bench["Intentos"] * 100).round(1)
    bench["PPS_Liga"] = (bench["Puntos"] / bench["Intentos"]).round(2)
    bench.to_csv(data_dir / "zonas_liga_benchmark.csv", index=False, encoding="utf-8-sig")
    print(f"[03] Escrito: {data_dir / 'zonas_liga_benchmark.csv'}")

    # Perfil por equipo vs benchmark LUB
    tm_tot = sc.groupby("Equipo")["Anotado"].count().rename("Tot_Equipo")
    eq_z = (
        sc.groupby(["Equipo", "Zona"], as_index=False)
        .agg(Intentos=("Anotado", "count"), Convertidos=("Anotado", "sum"), Puntos=("Puntos_Tiro", "sum"))
        .merge(tm_tot, on="Equipo")
        .merge(bench[["Zona", "Frec_Liga%", "FG_Liga%", "PPS_Liga"]], on="Zona")
    )
    eq_z["Frec%"] = (eq_z["Intentos"] / eq_z["Tot_Equipo"] * 100).round(1)
    eq_z["FG%"] = (eq_z["Convertidos"] / eq_z["Intentos"] * 100).round(1)
    eq_z["PPS"] = (eq_z["Puntos"] / eq_z["Intentos"]).round(2)
    eq_z["Dif_FG%_vs_LUB"] = (eq_z["FG%"] - eq_z["FG_Liga%"]).round(1)
    eq_z.to_csv(data_dir / "zonas_por_equipo.csv", index=False, encoding="utf-8-sig")
    print(f"[03] Escrito: {data_dir / 'zonas_por_equipo.csv'} ({len(eq_z)} filas)")

    # Perfil por jugador vs benchmark LUB
    sc_pl = sc[sc["Jugador_Completo"].fillna("").str.strip() != ""].copy()
    pl_tot = sc_pl.groupby(["Equipo", "Jugador_Completo"])["Anotado"].count().rename("Tot_Jugador")
    pl_z = (
        sc_pl.groupby(["Equipo", "Jugador_Completo", "Zona"], as_index=False)
        .agg(Intentos=("Anotado", "count"), Convertidos=("Anotado", "sum"), Puntos=("Puntos_Tiro", "sum"))
        .merge(pl_tot, on=["Equipo", "Jugador_Completo"])
        .merge(bench[["Zona", "Frec_Liga%", "FG_Liga%", "PPS_Liga"]], on="Zona")
        .rename(columns={"Jugador_Completo": "Jugador"})
    )
    pl_z["Frec%"] = (pl_z["Intentos"] / pl_z["Tot_Jugador"] * 100).round(1)
    pl_z["FG%"] = (pl_z["Convertidos"] / pl_z["Intentos"] * 100).round(1)
    pl_z["PPS"] = (pl_z["Puntos"] / pl_z["Intentos"]).round(2)
    pl_z["Dif_FG%_vs_LUB"] = (pl_z["FG%"] - pl_z["FG_Liga%"]).round(1)
    pl_z = pl_z.sort_values(["Equipo", "Jugador", "Intentos"], ascending=[True, True, False])
    pl_z.to_csv(data_dir / "zonas_por_jugador.csv", index=False, encoding="utf-8-sig")
    print(f"[03] Escrito: {data_dir / 'zonas_por_jugador.csv'} ({len(pl_z)} filas)")


if __name__ == "__main__":
    main()

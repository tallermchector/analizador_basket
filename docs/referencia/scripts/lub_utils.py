#!/usr/bin/env python3
"""
Utilidades compartidas para el pipeline de Scouting LUB 2026/2027.

Centraliza:
  - Parseo de minutos y ordenamiento cronológico de fechas DD.MM (temporada Oct-Jun)
  - Resolución robusta de nombres abreviados (PBP / Shot Chart -> Boxscore completo)
  - Autodetección de carpetas de datos
  - Geometría SVG de media cancha FIBA (15m x 14m): mapa de puntos y mapa de calor por 5 zonas
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pandas as pd

# Quitas administrativas documentadas por la FUBB en el Clasificatorio LUB 26/27
SANCIONES_LUB_26_27: dict[str, int] = {
    "AGUADA": -2,
    "LARRAÑAGA": -3,
}


def parse_min(v) -> float:
    """Convierte 'MM:SS' o número a minutos decimales."""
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
    """
    Ordena fechas DD.MM de una temporada de hemisferio sur (Oct -> Jun).
    - Preserva compatibilidad si Excel/pandas corrompió '19.10' a '19.1' (mes literal '1' sin cero inicial).
    - Ordena correctamente Ene-Jul (meses 01..07) después de Dic (12) sumando 12.
    """
    parts = str(fecha_str).strip().split(".")
    d = int(parts[0]) if parts and parts[0].isdigit() else 1
    if len(parts) > 1 and parts[1].isdigit():
        raw_m = parts[1]
        # '19.1' (1 dígito) suele provenir de float(19.10) en CSVs abiertos con Excel; '19.01' es enero.
        if raw_m == "1":
            m = 10
        else:
            m = int(raw_m)
    else:
        m = 10
    season_month = m + 12 if m <= 7 else m
    return (season_month, d)


def slugify(text: str) -> str:
    s = str(text).lower().strip()
    for a, b in (
        ("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"),
        ("ü", "u"), ("ñ", "n"),
    ):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def norm_last(full_name: str) -> str:
    parts = str(full_name).strip().upper().split()
    return parts[-1] if parts else ""


def norm_initial(name: str) -> str:
    s = str(name).strip().upper()
    return s[0] if s else ""


def _parse_cam_int(cam) -> int:
    if pd.isna(cam):
        return -1
    s = str(cam).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return int(s) if s.isdigit() else -1


def build_player_lookup(jug_df: pd.DataFrame) -> dict[tuple, str]:
    """
    Construye un índice de 3 niveles para resolver nombres abreviados ('J. HUDSON')
    del PBP / Shot Chart al nombre completo del boxscore ('Ja'heim Hudson'):
      1. (equipo, camiseta_int, apellido)
      2. (equipo, inicial, apellido)
      3. (equipo, -1, apellido)
    """
    lookup: dict[tuple, str] = {}
    if jug_df.empty:
        return lookup
    for _, r in jug_df.iterrows():
        tm = str(r["Equipo"]).strip()
        full = str(r["Jugador"]).strip()
        if not full:
            continue
        last = norm_last(full)
        ini = norm_initial(full)
        c = _parse_cam_int(r.get("Camiseta"))
        if c >= 0:
            lookup[(tm, c, last)] = full
        if ini:
            lookup[(tm, f"INI:{ini}", last)] = full
        lookup[(tm, -1, last)] = full
    return lookup


def resolve_full_name(team: str, pbp_player: str, cam, lookup: dict[tuple, str]) -> str:
    """Resuelve un nombre abreviado usando prioridad: dorsal+apellido -> inicial+apellido -> apellido."""
    raw = str(pbp_player).strip() if pd.notna(pbp_player) else ""
    if not raw:
        return ""
    tm = str(team).strip()
    last = norm_last(raw)
    ini = norm_initial(raw)
    c = _parse_cam_int(cam)

    if c >= 0 and (tm, c, last) in lookup:
        return lookup[(tm, c, last)]
    if ini and (tm, f"INI:{ini}", last) in lookup:
        return lookup[(tm, f"INI:{ini}", last)]
    if (tm, -1, last) in lookup:
        return lookup[(tm, -1, last)]
    return raw


def match_player_rows(df: pd.DataFrame, team: str, player: str, cam_str: str) -> pd.DataFrame:
    """Cruza filas de shot_chart o pbp (nombres abreviados) para un jugador de boxscore."""
    if df.empty:
        return df.copy()
    last = norm_last(player)
    ini = norm_initial(player)
    sub = df[df["Equipo"] == team].copy()
    if sub.empty or not last:
        return pd.DataFrame(columns=df.columns)

    j_up = sub["Jugador"].fillna("").astype(str).str.strip().str.upper()
    out = pd.DataFrame(columns=df.columns)

    if cam_str.isdigit() and "Camiseta" in sub.columns:
        cam_int = int(cam_str)
        cam_series = pd.to_numeric(sub["Camiseta"], errors="coerce").fillna(-1).astype(int)
        out = sub[(cam_series == cam_int) & j_up.str.endswith(last)]
    if out.empty and ini:
        out = sub[j_up.str.startswith(ini + ".") & j_up.str.endswith(last)]
    if out.empty and ini:
        out = sub[j_up.str.startswith(ini + " ") & j_up.str.endswith(last)]
    if out.empty:
        out = sub[j_up.str.endswith(last)]
    return out.copy()


def resolve_data_dir(
    user_dir: str | None,
    required_files: tuple[str, ...] = ("equipos_por_partido.csv",),
) -> Path:
    """Autodetecta la carpeta de datos verificando la existencia de los CSV requeridos."""
    candidates: list[Path] = []
    if user_dir:
        candidates.append(Path(user_dir))
    candidates.extend([Path("salida_fubb"), Path(".")])

    seen: set[Path] = set()
    for c in candidates:
        rc = c.resolve()
        if rc in seen:
            continue
        seen.add(rc)
        if all((c / f).exists() for f in required_files):
            return c

    req_list = ", ".join(required_files)
    raise FileNotFoundError(
        f"No se encontraron los archivos requeridos ({req_list}). Indicá la carpeta correcta con --dir."
    )


def player_card_filename(team: str, player: str) -> str:
    """Nombre de archivo sin colisiones si un jugador cambia de club en la misma temporada."""
    return f"ficha_{slugify(team)}_{slugify(player)}.html"


# ---------------------------------------------------------------------------
# SVG de media cancha FIBA (15m ancho x 14m media cancha)
# ---------------------------------------------------------------------------

def _fiba_court_geometry(cw: float = 490.0, ch: float = 456.0, cx0: float = 115.0, cy0: float = 18.0):
    def map_pt(x_val: float, y_val: float) -> tuple[float, float]:
        if x_val > 50.0:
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
    rrx, rry = (1.25 / 15.0) * cw, (1.25 / 14.0) * ch

    return {
        "cw": cw, "ch": ch, "cx0": cx0, "cy0": cy0,
        "map_pt": map_pt, "mx": mx, "my": my,
        "bx": bx, "by": by, "r3x": r3x, "r3y": r3y, "arc_y": arc_y,
        "cl": cl, "cr": cr, "px1": px1, "px2": px2, "pyt": pyt,
        "rftx": rftx, "rfty": rfty, "rrx": rrx, "rry": rry,
    }


def _zone_fill(diff_vs_lub: float | None) -> tuple[str, str]:
    """Devuelve (fill_hex, text_hex) según diferencia de FG% vs promedio LUB."""
    if diff_vs_lub is None:
        return "#F1F5F9", "#475569"
    if diff_vs_lub >= 3.0:
        return "#BBF7D0", "#14532D"
    if diff_vs_lub >= 1.2:
        return "#DCFCE7", "#166534"
    if diff_vs_lub <= -3.0:
        return "#FECACA", "#7F1D1D"
    if diff_vs_lub <= -1.2:
        return "#FEE2E2", "#991B1B"
    return "#E2E8F0", "#1E293B"


def build_zone_court_svg(z_df: pd.DataFrame, team_label: str = "") -> str:
    """
    Dibuja una media cancha FIBA con las 5 zonas tácticas coloreadas según Dif_FG%_vs_LUB
    (verde = sobre media LUB, rojo = bajo media LUB, gris = en media) con etiquetas de FG% y Frec%.
    """
    g = _fiba_court_geometry(cw=490.0, ch=420.0, cx0=115.0, cy0=16.0)
    cx0, cy0, cw, ch = g["cx0"], g["cy0"], g["cw"], g["ch"]
    mx, my = g["mx"], g["my"]
    bx, by, r3x, r3y, arc_y = g["bx"], g["by"], g["r3x"], g["r3y"], g["arc_y"]
    cl, cr, px1, px2, pyt = g["cl"], g["cr"], g["px1"], g["px2"], g["pyt"]
    rftx, rfty, rrx, rry = g["rftx"], g["rfty"], g["rrx"], g["rry"]
    base_y = cy0 + ch

    by_zone: dict[str, dict] = {}
    if z_df is not None and not z_df.empty:
        for _, r in z_df.iterrows():
            by_zone[str(r["Zona"])] = {
                "fg": float(r["FG%"]),
                "frec": float(r["Frec%"]),
                "diff": float(r["Dif_FG%_vs_LUB"]),
                "att": int(r["Intentos"]),
            }

    def z_info(name: str):
        d = by_zone.get(name)
        if not d:
            return "#F1F5F9", "#64748B", "—", "0%"
        fill, ink = _zone_fill(d["diff"])
        return fill, ink, f"{d['fg']:.1f}%", f"{d['diff']:+.1f}% · {d['frec']:.0f}% fr."

    f_3f, i_3f, fg_3f, sub_3f = z_info("Triple Frontal / 45°")
    f_3c, i_3c, fg_3c, sub_3c = z_info("Triple Esquina")
    f_md, i_md, fg_md, sub_md = z_info("Media Distancia")
    f_pt, i_pt, fg_pt, sub_pt = z_info("Pintura No Restringida")
    f_ar, i_ar, fg_ar, sub_ar = z_info("Aro / Zona Restringida")

    corner_top_y = my(3.1)

    return f"""<svg viewBox="0 0 720 478" width="100%" role="img" aria-label="Zonas de tiro FIBA {html.escape(team_label)}">
  <!-- Fondo exterior (Triple Frontal / 45°) -->
  <rect x="{cx0}" y="{cy0}" width="{cw}" height="{ch}" fill="{f_3f}" stroke="#64748B" stroke-width="1.4"/>

  <!-- Triples de Esquina (Izquierda y Derecha) -->
  <rect x="{cx0}" y="{corner_top_y:.1f}" width="{cl - cx0:.1f}" height="{base_y - corner_top_y:.1f}" fill="{f_3c}" stroke="#94A3B8" stroke-width="1"/>
  <rect x="{cr:.1f}" y="{corner_top_y:.1f}" width="{cx0 + cw - cr:.1f}" height="{base_y - corner_top_y:.1f}" fill="{f_3c}" stroke="#94A3B8" stroke-width="1"/>

  <!-- Interior del arco de 3 puntos (Media Distancia) -->
  <path d="M {cl:.1f} {base_y:.1f} L {cl:.1f} {arc_y:.1f} A {r3x:.1f} {r3y:.1f} 0 0 1 {cr:.1f} {arc_y:.1f} L {cr:.1f} {base_y:.1f} Z"
        fill="{f_md}" stroke="#475569" stroke-width="1.5"/>

  <!-- Pintura No Restringida -->
  <rect x="{px1:.1f}" y="{pyt:.1f}" width="{px2 - px1:.1f}" height="{base_y - pyt:.1f}" fill="{f_pt}" stroke="#475569" stroke-width="1.3"/>
  <path d="M {bx - rftx:.1f} {pyt:.1f} A {rftx:.1f} {rfty:.1f} 0 0 1 {bx + rftx:.1f} {pyt:.1f}" fill="none" stroke="#64748B" stroke-width="1.1" stroke-dasharray="4 3"/>

  <!-- Aro / Zona Restringida -->
  <path d="M {bx - rrx:.1f} {base_y:.1f} L {bx - rrx:.1f} {by:.1f} A {rrx:.1f} {rry:.1f} 0 0 1 {bx + rrx:.1f} {by:.1f} L {bx + rrx:.1f} {base_y:.1f} Z"
        fill="{f_ar}" stroke="#334155" stroke-width="1.3"/>

  <!-- Tablero y Aro -->
  <line x1="{bx - 26:.1f}" y1="{my(1.2):.1f}" x2="{bx + 26:.1f}" y2="{my(1.2):.1f}" stroke="#0F172A" stroke-width="2.4"/>
  <circle cx="{bx:.1f}" cy="{by:.1f}" r="7" fill="none" stroke="#B91C1C" stroke-width="2"/>

  <!-- Etiquetas por zona -->
  <g font-family="system-ui, -apple-system, sans-serif" text-anchor="middle">
    <!-- Triple Frontal / 45° -->
    <text x="{bx:.1f}" y="{my(11.3):.1f}" font-size="11.5" font-weight="600" fill="{i_3f}">TRIPLE FRONTAL / 45°</text>
    <text x="{bx:.1f}" y="{my(10.3):.1f}" font-size="17" font-weight="700" fill="{i_3f}">{fg_3f}</text>
    <text x="{bx:.1f}" y="{my(9.55):.1f}" font-size="11" fill="{i_3f}">{sub_3f}</text>

    <!-- Media Distancia -->
    <text x="{bx:.1f}" y="{my(7.45):.1f}" font-size="11" font-weight="600" fill="{i_md}">MEDIA DISTANCIA</text>
    <text x="{bx:.1f}" y="{my(6.65):.1f}" font-size="15.5" font-weight="700" fill="{i_md}">{fg_md}</text>
    <text x="{bx:.1f}" y="{my(6.05):.1f}" font-size="10.5" fill="{i_md}">{sub_md}</text>

    <!-- Pintura No Restringida -->
    <text x="{bx:.1f}" y="{my(4.65):.1f}" font-size="10.5" font-weight="600" fill="{i_pt}">PINTURA</text>
    <text x="{bx:.1f}" y="{my(3.9):.1f}" font-size="15" font-weight="700" fill="{i_pt}">{fg_pt}</text>
    <text x="{bx:.1f}" y="{my(3.3):.1f}" font-size="10" fill="{i_pt}">{sub_pt}</text>

    <!-- Aro / Zona Restringida -->
    <text x="{bx:.1f}" y="{my(2.25):.1f}" font-size="10" font-weight="700" fill="{i_ar}">ARO {fg_ar}</text>
    <text x="{bx:.1f}" y="{my(0.45):.1f}" font-size="9.5" font-weight="600" fill="{i_ar}">{sub_ar}</text>

    <!-- Triple Esquina (Etiqueta lateral externa izquierda y derecha) -->
    <text x="{cx0 - 54:.1f}" y="{my(2.0):.1f}" font-size="10.5" font-weight="600" fill="{i_3c}">ESQUINAS</text>
    <text x="{cx0 - 54:.1f}" y="{my(1.25):.1f}" font-size="14.5" font-weight="700" fill="{i_3c}">{fg_3c}</text>
    <text x="{cx0 - 54:.1f}" y="{my(0.6):.1f}" font-size="10" fill="{i_3c}">{sub_3c}</text>
    <line x1="{cx0 - 10:.1f}" y1="{my(1.4):.1f}" x2="{cx0 + 12:.1f}" y2="{my(1.4):.1f}" stroke="#64748B" stroke-width="1"/>
  </g>

  <!-- Leyenda inferior -->
  <g font-family="system-ui, -apple-system, sans-serif" font-size="11.5" fill="#334155">
    <rect x="135" y="452" width="14" height="12" fill="#BBF7D0" stroke="#166534" stroke-width="0.8"/>
    <text x="155" y="462">Caliente (&ge; +1.2% vs LUB)</text>
    <rect x="315" y="452" width="14" height="12" fill="#E2E8F0" stroke="#64748B" stroke-width="0.8"/>
    <text x="335" y="462">En promedio LUB</text>
    <rect x="455" y="452" width="14" height="12" fill="#FECACA" stroke="#991B1B" stroke-width="0.8"/>
    <text x="475" y="462">Fría (&le; -1.2% vs LUB)</text>
  </g>
</svg>"""


def build_player_court_svg(
    shots_df: pd.DataFrame,
    highlight_game_id: int | None = None,
) -> tuple[str, int, int, int]:
    """
    Dibuja el mapa de tiros individual en media cancha FIBA.
    Si highlight_game_id se indica, destaca los tiros de ese partido sobre el fondo de la temporada.
    Retorna: (svg_str, made_tot, miss_tot, highlighted_cnt).
    """
    g = _fiba_court_geometry(cw=490.0, ch=456.0, cx0=115.0, cy0=18.0)
    cx0, cy0, cw, ch = g["cx0"], g["cy0"], g["cw"], g["ch"]
    map_pt, my = g["map_pt"], g["my"]
    bx, by, r3x, r3y, arc_y = g["bx"], g["by"], g["r3x"], g["r3y"], g["arc_y"]
    cl, cr, px1, px2, pyt = g["cl"], g["cr"], g["px1"], g["px2"], g["pyt"]
    rftx, rfty = g["rftx"], g["rfty"]

    other_miss, other_make, game_marks = [], [], []
    made_tot, miss_tot, game_cnt = 0, 0, 0

    for _, r in shots_df.iterrows():
        if pd.isna(r.get("X")) or pd.isna(r.get("Y")):
            continue
        sx, sy = map_pt(float(r["X"]), float(r["Y"]))
        sx = max(cx0 + 5, min(cx0 + cw - 5, sx))
        sy = max(cy0 + 5, min(cy0 + ch - 5, sy))
        is_make = int(r["Anotado"]) == 1
        if is_make:
            made_tot += 1
        else:
            miss_tot += 1

        if highlight_game_id is not None:
            is_game = int(r["ID_Partido"]) == int(highlight_game_id)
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
        else:
            if is_make:
                other_make.append(
                    f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="5.5" fill="#0F3578" fill-opacity="0.82" stroke="#FFFFFF" stroke-width="0.9"/>'
                )
            else:
                other_miss.append(
                    f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="4.8" fill="#B91C1C" fill-opacity="0.40"/>'
                )

    if highlight_game_id is not None:
        legend = f"""
  <circle cx="130" cy="498" r="6" fill="#0F3578" stroke="#FACC15" stroke-width="2"/>
  <text x="142" y="503" font-family="Inter, sans-serif" font-size="12.5" fill="#0E1117">Convertido partido {highlight_game_id}</text>
  <circle cx="330" cy="498" r="5.5" fill="#B91C1C" stroke="#0E1117" stroke-width="1.4"/>
  <text x="342" y="503" font-family="Inter, sans-serif" font-size="12.5" fill="#0E1117">Errado partido {highlight_game_id}</text>
  <circle cx="510" cy="498" r="4" fill="#0F3578" fill-opacity="0.4"/>
  <text x="520" y="503" font-family="Inter, sans-serif" font-size="12.5" fill="#475569">Temporada ({made_tot}/{made_tot + miss_tot})</text>"""
    else:
        legend = f"""
  <circle cx="210" cy="498" r="5" fill="#0F3578" fill-opacity="0.88"/>
  <text x="222" y="503" font-family="Inter, sans-serif" font-size="13" fill="#0E1117">Convertidos ({made_tot})</text>
  <circle cx="395" cy="498" r="5" fill="#B91C1C" fill-opacity="0.5"/>
  <text x="407" y="503" font-family="Inter, sans-serif" font-size="13" fill="#0E1117">Errados ({miss_tot})</text>"""

    svg = f"""<svg viewBox="0 0 720 520" width="100%" role="img" aria-label="Mapa de tiros en media cancha FIBA">
  <rect x="{cx0}" y="{cy0}" width="{cw}" height="{ch}" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.4"/>
  <rect x="{px1:.1f}" y="{pyt:.1f}" width="{px2 - px1:.1f}" height="{cy0 + ch - pyt:.1f}" fill="#EEF2F7" stroke="#94A3B8" stroke-width="1.2"/>
  <path d="M {bx - rftx:.1f} {pyt:.1f} A {rftx:.1f} {rfty:.1f} 0 0 1 {bx + rftx:.1f} {pyt:.1f}" fill="none" stroke="#94A3B8" stroke-width="1.2"/>
  <line x1="{cl:.1f}" y1="{cy0 + ch:.1f}" x2="{cl:.1f}" y2="{arc_y:.1f}" stroke="#64748B" stroke-width="1.4"/>
  <line x1="{cr:.1f}" y1="{cy0 + ch:.1f}" x2="{cr:.1f}" y2="{arc_y:.1f}" stroke="#64748B" stroke-width="1.4"/>
  <path d="M {cl:.1f} {arc_y:.1f} A {r3x:.1f} {r3y:.1f} 0 0 1 {cr:.1f} {arc_y:.1f}" fill="none" stroke="#64748B" stroke-width="1.4"/>
  <line x1="{bx - 28:.1f}" y1="{my(1.2):.1f}" x2="{bx + 28:.1f}" y2="{my(1.2):.1f}" stroke="#0E1117" stroke-width="2.4"/>
  <circle cx="{bx:.1f}" cy="{by:.1f}" r="7.5" fill="none" stroke="#B91C1C" stroke-width="2"/>
  {''.join(other_miss)}
  {''.join(other_make)}
  {''.join(game_marks)}
  {legend}
</svg>"""
    return svg, made_tot, miss_tot, game_cnt

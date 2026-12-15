# -*- coding: utf-8 -*-
"""
Landing pública: Propuesta de Competencias Formativas FeBAMBA 2027.

Une la narrativa de la presentación (N1: F1 32 → Super 24; N2–N6 regionales,
calendarios y visión a futuro) con el explorador de mapas/distancias y tablas
dinámicas por nivel (misma fuente que informe_viajes_niveles.html).

  python analysis/generar_landing_formativas_2027.py
  python analysis/generar_landing_formativas_2027.py --recalcular
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NIVELES_JSON = ROOT / "outputs" / "viajes_elite42" / "niveles_viajes.json"
STANDINGS_HTML = ROOT / "docs" / "formativas_2026_tabla_posiciones.html"
STANDINGS_OUT = ROOT / "outputs" / "formativas_2026" / "tabla_posiciones.html"
OUT_HTML = ROOT / "docs" / "propuesta_formativas_2027.html"
NACIMIENTOS_JSON = ROOT / "outputs" / "nacimientos_formativas" / "resumen.json"
CUMPLIMIENTO_JSON = ROOT / "outputs" / "cumplimiento" / "cumplimiento_plantillas.json"
NIVELES_2027_JSON = ROOT / "data" / "niveles_2027.json"

# Override con --password / PROPUESTA_PASSWORD (distinta del buscador).
DEFAULT_PROPUESTA_PASSWORD = "Consejo2027"
AUTH_STORAGE_KEY = "febamba_propuesta_2027_auth"

FASES_SEGUNDA = (
    "INTERCONFERENCIA_A",
    "INTERCONFERENCIA_B",
    "NIVEL_1",
    "NIVEL_2",
    "NIVEL_3",
)
FASE_LABELS = {
    "INTERCONFERENCIA_A": "Interconferencia A",
    "INTERCONFERENCIA_B": "Interconferencia B",
    "NIVEL_1": "Nivel 1 (GES)",
    "NIVEL_2": "Nivel 2 (GES)",
    "NIVEL_3": "Nivel 3 (GES)",
}
# Nivel 2027 → fase actual Segunda Fase 2026
NIVEL_A_FASE_2026 = {
    1: "INTERCONFERENCIA_A",
    2: "INTERCONFERENCIA_B",
    3: "NIVEL_1",
    4: "NIVEL_2",
    5: "NIVEL_3",
    6: "NIVEL_3",
}


def _cargar_payload(*, recalcular: bool) -> dict:
    if recalcular:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from analysis.generar_informe_viajes_elite42 import calcular_payload

        return calcular_payload()
    if not NIVELES_JSON.exists():
        raise SystemExit(
            f"Falta {NIVELES_JSON}. Corré con --recalcular o generá el informe de viajes."
        )
    with NIVELES_JSON.open(encoding="utf-8") as f:
        return json.load(f)


def _cargar_standings_segunda() -> dict:
    """Extrae tablas de Segunda Fase desde el HTML de standings GES."""
    import re

    path = STANDINGS_HTML if STANDINGS_HTML.exists() else STANDINGS_OUT
    if not path.exists():
        raise SystemExit(
            f"Falta standings HTML ({STANDINGS_HTML} o {STANDINGS_OUT})."
        )
    text = path.read_text(encoding="utf-8")
    m = re.search(r"const DATA = (\{.*?\});\s*\n", text, re.S)
    if not m:
        raise SystemExit(f"No se encontró DATA en {path}")
    raw = json.loads(m.group(1))
    tablas_in = raw.get("tablas") or {}
    tablas: dict = {}
    for fase in FASES_SEGUNDA:
        zonas = {}
        for zona, filas in (tablas_in.get(fase) or {}).items():
            zonas[zona] = [
                {
                    "pos": f.get("pos"),
                    "equipo": f.get("equipo"),
                    "pj": f.get("pj_general"),
                    "g": f.get("ganados"),
                    "p": f.get("perdidos"),
                    "pts_g": f.get("pts_general"),
                    "pts_pres": f.get("pts_presentacion"),
                    "pts": f.get("puntos"),
                }
                for f in filas
            ]
        tablas[fase] = zonas

    # Movilidad 2027 indexada por nombre de standings y por clave.
    movilidad: dict = {}
    niv_path = ROOT / "data" / "niveles_2027.json"
    if niv_path.exists():
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from ingest.febamba.standings_2026 import clave_equipo

        with niv_path.open(encoding="utf-8") as f:
            niv = json.load(f)
        by_clave: dict = {}
        for _n, bloque in (niv.get("niveles") or {}).items():
            for e in bloque.get("equipos") or []:
                info = {
                    "status": e.get("status") or "",
                    "nivel_2027": e.get("nivel_2027"),
                    "detalle": e.get("detalle") or "",
                }
                eq = e.get("equipo") or ""
                ck = e.get("clave") or clave_equipo(eq)
                if eq:
                    movilidad[eq] = info
                if ck:
                    by_clave[ck] = info
                    movilidad[ck] = info
        for clave, info in (niv.get("status_por_clave") or {}).items():
            if not clave:
                continue
            payload = {
                "status": info.get("status") or "",
                "nivel_2027": info.get("nivel_2027"),
                "detalle": info.get("detalle") or "",
            }
            by_clave[clave] = payload
            movilidad[clave] = payload

        # Cruzar nombres de la tabla GES → movilidad por clave.
        for fase in FASES_SEGUNDA:
            for _zona, filas in (tablas.get(fase) or {}).items():
                for f in filas:
                    eq = f.get("equipo") or ""
                    if not eq or eq in movilidad:
                        continue
                    ck = clave_equipo(eq)
                    if ck in by_clave:
                        movilidad[eq] = by_clave[ck]

    return {
        "fecha": raw.get("fecha") or "",
        "fase_labels": dict(FASE_LABELS),
        "nivel_a_fase": {str(k): v for k, v in NIVEL_A_FASE_2026.items()},
        "tablas": tablas,
        "movilidad": movilidad,
    }


def _cargar_niveles_2027() -> dict:
    """Listado de equipos por nivel 2027 + meta de cupos."""
    if not NIVELES_2027_JSON.exists():
        raise SystemExit(
            f"Falta {NIVELES_2027_JSON}. Corré analysis/calcular_niveles_2027.py."
        )
    with NIVELES_2027_JSON.open(encoding="utf-8") as f:
        raw = json.load(f)
    niveles = {}
    for k, bloque in (raw.get("niveles") or {}).items():
        niveles[str(k)] = {
            "id": int(k),
            "nombre": bloque.get("nombre") or f"Nivel {k}",
            "n_equipos": bloque.get("n_equipos") or len(bloque.get("equipos") or []),
            "equipos": [
                {
                    "equipo": e.get("equipo"),
                    "region": e.get("region"),
                    "status": e.get("status"),
                    "nivel_2026": e.get("nivel_2026"),
                    "zona_2026": e.get("zona_2026"),
                    "pos_2026": e.get("pos_2026"),
                    "puntos": e.get("puntos"),
                    "detalle": e.get("detalle"),
                    "nivel_2027": e.get("nivel_2027"),
                }
                for e in (bloque.get("equipos") or [])
            ],
        }
    return {
        "fecha_standings": (raw.get("meta") or {}).get("fecha_standings") or "",
        "cupos": raw.get("cupos") or {},
        "por_region": raw.get("por_region") or {},
        "meta": {
            "total_equipos": (raw.get("meta") or {}).get("total_equipos"),
            "equilibrio": (raw.get("meta") or {}).get("equilibrio_regional") or {},
            "reglas": (raw.get("meta") or {}).get("reglas") or {},
        },
        "niveles": niveles,
    }


def _cargar_nacimientos() -> dict:
    """Jugadores únicos por año de nacimiento (Infantiles a Pre Mini, hasta hoy)."""
    if not NACIMIENTOS_JSON.exists():
        raise SystemExit(
            f"Falta {NACIMIENTOS_JSON}. Corré el cruce de nacimientos formativos."
        )
    with NACIMIENTOS_JSON.open(encoding="utf-8") as f:
        raw = json.load(f)
    return {
        "fecha": raw.get("generado") or "",
        "years": raw.get("years") or [],
        "teams": raw.get("teams") or [],
        "unique": raw.get("unique") or [],
        "suma": raw.get("suma") or [],
        "n_jugadores": raw.get("n_jugadores") or 0,
        "n_equipos": raw.get("n_equipos") or 0,
        "n_multi": raw.get("n_multi") or 0,
        "n_partidos": raw.get("n_partidos") or 0,
        "n_box": raw.get("n_box") or 0,
        "n_fuera": raw.get("n_fuera") or 0,
    }


def _cargar_cumplimiento() -> dict:
    """% no completa plantilla + promedio en acta (Formativas 2026)."""
    if not CUMPLIMIENTO_JSON.exists():
        raise SystemExit(
            f"Falta {CUMPLIMIENTO_JSON}. Corré analysis/cumplimiento_plantillas_formativas.py."
        )
    with CUMPLIMIENTO_JSON.open(encoding="utf-8") as f:
        raw = json.load(f)

    cats = ["U9", "U11", "U13", "U15", "U17", "U21"]
    niveles_pref = [
        "Interconferencia A",
        "Interconferencia B",
        "Nivel 1",
        "Nivel 2",
        "Nivel 3",
        "TOTAL",
    ]
    excluir_nivel = {"Clasificatorio", "Reclasificación"}
    tablas: dict = {}
    for cat in cats:
        filas = []
        for f in raw.get("tablas", {}).get(cat) or []:
            niv = f.get("nivel")
            if niv in excluir_nivel:
                continue
            filas.append(
                {
                    "nivel": niv,
                    "ep": f.get("equipo_partidos") or 0,
                    "pct": f.get("pct_no_completa"),
                    "m12": f.get("menos_12") or 0,
                    "pct_m12": f.get("pct_menos_12"),
                    "comp": f.get("mala_composicion") or 0,
                    "pct_comp": f.get("pct_mala_composicion"),
                    "pct_min": f.get("pct_falla_minutos"),
                    "pct_cua": f.get("pct_falla_cuartos"),
                    "prom_acta": f.get("prom_acta"),
                    "pct_lt12": f.get("pct_acta_lt12"),
                    "pct_12_15": f.get("pct_acta_12_15"),
                    "pct_gt15": f.get("pct_acta_gt15"),
                    "nc": f.get("no_completa") or 0,
                }
            )
        tablas[cat] = filas

    totales = {}
    for cat in cats:
        tot = next((f for f in tablas[cat] if f["nivel"] == "TOTAL"), None)
        if tot:
            totales[cat] = {
                "pct": tot["pct"],
                "prom_acta": tot["prom_acta"],
                "ep": tot["ep"],
                "pct_m12": tot["pct_m12"],
                "pct_comp": tot["pct_comp"],
                "pct_min": tot["pct_min"],
                "pct_cua": tot["pct_cua"],
                "pct_lt12": tot.get("pct_lt12"),
                "pct_12_15": tot.get("pct_12_15"),
                "pct_gt15": tot.get("pct_gt15"),
            }

    u21 = raw.get("u21") or {}
    anios_u21 = u21.get("anios") or [2005, 2006, 2007, 2008]
    equipos_u21 = []
    for e in u21.get("equipos") or []:
        mpa = {}
        for y, d in (e.get("min_por_anio") or {}).items():
            if isinstance(d, dict):
                mpa[str(y)] = {
                    "prom": d.get("prom"),
                    "n": d.get("n") or 0,  # jugadores únicos
                    "n_apariciones": d.get("n_apariciones") or d.get("n") or 0,
                }
            else:
                mpa[str(y)] = {"prom": d, "n": 0, "n_apariciones": 0}
        equipos_u21.append(
            {
                "equipo": e.get("equipo") or "",
                "nivel": e.get("nivel") or "Otro",
                "partidos": e.get("partidos") or 0,
                "min_por_anio": mpa,
            }
        )
    return {
        "fecha": (raw.get("fecha") or "")[:10],
        "n_evaluaciones": raw.get("n_evaluaciones") or 0,
        "reglas": raw.get("reglas") or {},
        "notas": raw.get("notas") or [],
        "cats": cats,
        "niveles": niveles_pref,
        "tablas": tablas,
        "totales": totales,
        "u21": {
            "prom_jugadores": u21.get("prom_jugadores"),
            "prom_u19": u21.get("prom_u19"),
            "pct_15plus": u21.get("pct_partidos_15plus"),
            "min_por_anio": u21.get("minutos_por_anio") or u21.get("min_por_anio") or {},
            "min_por_anio_nivel": u21.get("minutos_por_anio_por_nivel") or {},
            "anios": anios_u21,
            "niveles": u21.get("niveles")
            or [
                "Interconferencia A",
                "Interconferencia B",
                "Nivel 1",
                "Nivel 2",
                "Nivel 3",
            ],
            "equipos": equipos_u21,
        },
    }


def _password_sha256(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def generar(
    payload: dict,
    out: Path = OUT_HTML,
    *,
    password: str = DEFAULT_PROPUESTA_PASSWORD,
) -> Path:
    data_js = json.dumps(payload, ensure_ascii=False)
    standings = _cargar_standings_segunda()
    standings_js = json.dumps(standings, ensure_ascii=False)
    niveles_2027_js = json.dumps(_cargar_niveles_2027(), ensure_ascii=False)
    nacimientos_js = json.dumps(_cargar_nacimientos(), ensure_ascii=False)
    cumplimiento_js = json.dumps(_cargar_cumplimiento(), ensure_ascii=False)
    colores = payload["colores_region"]
    total = payload.get("total_equipos", sum(n["n_equipos"] for n in payload["niveles"]))
    auth_hash = _password_sha256(password)

    html = (
        _HTML_TEMPLATE.replace("__TOTAL_EQUIPOS__", str(total))
        .replace("__COLOR_CENTRO__", colores["CENTRO"])
        .replace("__COLOR_NORTE__", colores["NORTE"])
        .replace("__COLOR_SUR__", colores["SUR"])
        .replace("__COLOR_OESTE__", colores["OESTE"])
        .replace("__DATA_JS__", data_js)
        .replace("__STANDINGS_JS__", standings_js)
        .replace("__NIVELES_2027_JS__", niveles_2027_js)
        .replace("__NACIMIENTOS_JS__", nacimientos_js)
        .replace("__CUMPLIMIENTO_JS__", cumplimiento_js)
        .replace("__AUTH_SHA256__", auth_hash)
        .replace("__AUTH_STORAGE_KEY__", AUTH_STORAGE_KEY)
    )

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>FeBAMBA · Propuesta Formativas 2027</title>
  <meta name="description" content="Propuesta Formativas 2027: Nivel 1 Fase 1 (32) → Super 24; N2–N6 regionales FeBAMBA."/>
  <meta name="robots" content="noindex,nofollow"/>
  <link rel="preconnect" href="https://fonts.googleapis.com"/>
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400;0,9..40,500;0,9..40,600;0,9..40,700;1,9..40,400&family=Outfit:wght@600;700;800&display=swap" rel="stylesheet"/>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
  <style>
    :root {
      --bg: #e8eef6;
      --bg-deep: #0b1220;
      --paper: #ffffff;
      --ink: #0f172a;
      --muted: #64748b;
      --line: #d7e0ec;
      --brand: #1d4ed8;
      --brand-deep: #0f2a6b;
      --ok: #166534;
      --ok-bg: #dcfce7;
      --warn: #92400e;
      --warn-bg: #fef3c7;
      --bad: #991b1b;
      --bad-bg: #fee2e2;
      --r-centro: __COLOR_CENTRO__;
      --r-norte: __COLOR_NORTE__;
      --r-sur: __COLOR_SUR__;
      --r-oeste: __COLOR_OESTE__;
    }
    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      font-family: "DM Sans", "Segoe UI", system-ui, sans-serif;
      color: var(--ink);
      background:
        radial-gradient(1200px 500px at 10% -10%, rgba(29,78,216,.12), transparent 60%),
        radial-gradient(900px 420px at 90% 0%, rgba(14,165,233,.10), transparent 55%),
        var(--bg);
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
    }
    h1, h2, h3, .brand-name {
      font-family: Outfit, "DM Sans", system-ui, sans-serif;
      letter-spacing: -0.02em;
      line-height: 1.15;
    }
    a { color: var(--brand); }
    .wrap { max-width: 1120px; margin: 0 auto; padding: 0 22px; }
    .wrap-wide { max-width: 1280px; margin: 0 auto; padding: 0 22px; }

    /* —— Nav —— */
    .topnav {
      position: sticky; top: 0; z-index: 40;
      backdrop-filter: blur(10px);
      background: rgba(11,18,32,.88);
      border-bottom: 1px solid rgba(255,255,255,.08);
    }
    .topnav .inner {
      display: flex; align-items: center; justify-content: space-between;
      gap: 16px; padding: 12px 0; max-width: 1280px; margin: 0 auto; padding-left: 22px; padding-right: 22px;
    }
    .topnav .logo {
      color: #f8fafc; font-weight: 800; font-size: 14px; text-decoration: none;
      letter-spacing: .04em; text-transform: uppercase;
    }
    .topnav nav { display: flex; flex-wrap: wrap; gap: 4px 14px; }
    .topnav nav a {
      color: #cbd5e1; text-decoration: none; font-size: 13px; font-weight: 500;
    }
    .topnav nav a:hover { color: #fff; }

    /* —— Hero —— */
    .hero {
      background:
        linear-gradient(145deg, rgba(11,18,32,.92) 0%, rgba(15,42,107,.88) 48%, rgba(29,78,216,.82) 100%),
        url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23ffffff' fill-opacity='0.04'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E");
      color: #f8fafc;
      padding: 56px 0 64px;
      position: relative;
      overflow: hidden;
    }
    .hero::after {
      content: "";
      position: absolute; inset: auto -10% -40% 40%;
      height: 420px;
      background: radial-gradient(circle, rgba(14,165,233,.35), transparent 65%);
      pointer-events: none;
    }
    .hero .wrap { position: relative; z-index: 1; }
    .eyebrow {
      text-transform: uppercase; letter-spacing: .18em; font-size: 11px;
      font-weight: 700; color: #93c5fd; margin: 0 0 14px;
    }
    .brand-name {
      margin: 0 0 10px; font-size: clamp(2.2rem, 5vw, 3.4rem); font-weight: 800;
    }
    .hero h1 {
      margin: 0 0 14px; font-size: clamp(1.35rem, 2.8vw, 1.85rem);
      font-weight: 700; color: #e2e8f0; max-width: 720px;
    }
    .hero .lede {
      margin: 0 0 28px; color: #cbd5e1; font-size: 16px; max-width: 640px;
    }
    .cta-row { display: flex; flex-wrap: wrap; gap: 10px; }
    .btn {
      display: inline-flex; align-items: center; justify-content: center;
      padding: 11px 18px; border-radius: 10px; font-weight: 700; font-size: 14px;
      text-decoration: none; border: 1px solid transparent; transition: transform .15s ease;
    }
    .btn:hover { transform: translateY(-1px); }
    .btn-primary { background: #fff; color: var(--brand-deep); }
    .btn-ghost { background: transparent; color: #fff; border-color: rgba(255,255,255,.35); }

    .kpi-strip {
      display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px;
      margin-top: 36px;
    }
    .kpi {
      background: rgba(255,255,255,.08);
      border: 1px solid rgba(255,255,255,.12);
      border-radius: 14px; padding: 16px 18px;
    }
    .kpi b { display: block; font-size: 1.7rem; font-family: Outfit, sans-serif; }
    .kpi span { font-size: 12px; color: #94a3b8; }

    /* —— Sections —— */
    section.block { padding: 52px 0; }
    section.block.alt { background: rgba(255,255,255,.55); }
    .sec-kicker {
      text-transform: uppercase; letter-spacing: .14em; font-size: 11px;
      font-weight: 700; color: var(--brand); margin: 0 0 8px;
    }
    .sec-title { margin: 0 0 10px; font-size: clamp(1.45rem, 2.5vw, 1.9rem); }
    .sec-lead { margin: 0 0 28px; color: var(--muted); max-width: 720px; font-size: 15px; }

    .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
    .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
    .panel {
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 22px 22px 20px;
    }
    .panel h3 { margin: 0 0 10px; font-size: 1.05rem; }
    .panel p { margin: 0; color: var(--muted); font-size: 14px; }
    .panel ul { margin: 10px 0 0; padding-left: 18px; color: var(--muted); font-size: 14px; }
    .panel li { margin: 4px 0; }

    .tag {
      display: inline-block; font-size: 11px; font-weight: 700;
      text-transform: uppercase; letter-spacing: .04em;
      padding: 3px 8px; border-radius: 6px; margin-bottom: 10px;
    }
    .tag-ok { background: var(--ok-bg); color: var(--ok); }
    .tag-mid { background: #e0e7ff; color: #3730a3; }
    .tag-bad { background: var(--bad-bg); color: var(--bad); }
    .tag-warn { background: var(--warn-bg); color: var(--warn); }

    .check { color: var(--ok); font-weight: 700; }
    .cross { color: var(--bad); font-weight: 700; }

    /* Calendario interactivo */
    .cal-shell {
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 18px 18px 22px;
    }
    .cal-month-tabs {
      display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 16px;
    }
    .cal-month-tabs button {
      border: 1px solid #cbd5e1; background: #fff; border-radius: 8px;
      padding: 8px 12px; cursor: pointer; font-size: 13px; font-weight: 600;
      font-family: inherit; color: var(--ink);
    }
    .cal-month-tabs button.active {
      background: var(--brand); color: #fff; border-color: var(--brand);
    }
    .cal-month-tabs button .fase-dot {
      display: inline-block; width: 6px; height: 6px; border-radius: 50%;
      margin-right: 5px; vertical-align: middle; background: #94a3b8;
    }
    .cal-month-tabs button.active .fase-dot { background: #93c5fd; }
    .cal-month-tabs button[data-fase="po"] .fase-dot { background: #f59e0b; }
    .cal-toolbar {
      display: flex; flex-wrap: wrap; justify-content: space-between;
      align-items: baseline; gap: 10px; margin-bottom: 12px;
    }
    .cal-toolbar h3 { margin: 0; font-size: 1.15rem; }
    .cal-legend {
      display: flex; flex-wrap: wrap; gap: 10px 14px; font-size: 12px; color: var(--muted);
    }
    .cal-legend i {
      display: inline-block; width: 12px; height: 12px; border-radius: 4px;
      margin-right: 5px; vertical-align: -1px;
    }
    .cal-legend .lg-play { background: #1d4ed8; }
    .cal-legend .lg-excl { background: #dc2626; }
    .cal-legend .lg-po { background: #d97706; }
    .cal-legend .lg-warn { background: #ca8a04; }
    .cal-grid-days {
      display: grid; grid-template-columns: repeat(7, 1fr); gap: 6px;
    }
    .cal-dow {
      text-align: center; font-size: 11px; font-weight: 700; color: var(--muted);
      text-transform: uppercase; letter-spacing: .06em; padding: 4px 0 8px;
    }
    .cal-cell {
      min-height: 64px; border-radius: 10px; border: 1px solid #e2e8f0;
      background: #f8fafc; padding: 6px 7px; position: relative;
      font-size: 13px;
    }
    .cal-cell.empty { background: transparent; border-color: transparent; }
    .cal-cell .num { font-weight: 700; font-variant-numeric: tabular-nums; }
    .cal-cell .tag-day {
      display: block; margin-top: 4px; font-size: 10px; font-weight: 700;
      line-height: 1.25; letter-spacing: .01em;
    }
    .cal-cell.play {
      background: #eff6ff; border-color: #93c5fd; color: #1e3a8a;
    }
    .cal-cell.play .tag-day { color: #1d4ed8; }
    .cal-cell.excluded {
      background: #fef2f2; border-color: #fca5a5; color: #7f1d1d;
    }
    .cal-cell.excluded .tag-day { color: #dc2626; }
    .cal-cell.playoff {
      background: #fff7ed; border-color: #fdba74; color: #9a3412;
    }
    .cal-cell.playoff .tag-day { color: #c2410c; }
    .cal-cell.warn {
      background: #fefce8; border-color: #fde047; color: #713f12;
    }
    .cal-cell.warn .tag-day { color: #a16207; }
    .cal-detail {
      margin-top: 14px; padding: 12px 14px; border-radius: 12px;
      background: #f1f5f9; font-size: 13px; color: var(--muted);
      min-height: 44px;
    }
    .cal-detail strong { color: var(--ink); }
    .note-box {
      margin-top: 16px; padding: 14px 16px; border-radius: 12px;
      background: var(--warn-bg); color: var(--warn); font-size: 13px;
      border: 1px solid #fcd34d;
    }

    /* Niveles · tabs + graphics */
    .nv-shell {
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 16px 16px 22px;
    }
    .nv-tabs {
      display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 16px;
    }
    .nv-tabs button {
      border: 1px solid #cbd5e1; background: #fff; border-radius: 8px;
      padding: 9px 14px; cursor: pointer; font-size: 13px; font-weight: 700;
      font-family: inherit; color: var(--ink);
    }
    .nv-tabs button.active {
      background: var(--brand); color: #fff; border-color: var(--brand);
    }
    .nv-tabs button small {
      display: block; font-weight: 500; font-size: 10px; opacity: .75; margin-top: 2px;
    }
    .nv-panel { display: none; }
    .nv-panel.active { display: block; }
    .nv-hero {
      display: flex; flex-wrap: wrap; justify-content: space-between; gap: 12px;
      margin-bottom: 14px; align-items: flex-start;
    }
    .nv-hero h3 { margin: 0 0 4px; font-size: 1.35rem; }
    .nv-hero .sub { margin: 0; color: var(--muted); font-size: 13px; }
    .nv-kpis {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
      gap: 8px; margin-bottom: 16px;
    }
    .nv-kpi {
      background: #f8fafc; border: 1px solid var(--line); border-radius: 12px;
      padding: 10px 12px;
    }
    .nv-kpi b { display: block; font-size: 1.05rem; color: var(--brand); font-family: Outfit, sans-serif; }
    .nv-kpi span { font-size: 11px; color: var(--muted); }
    .nv-flow {
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 18px;
    }
    .nv-flow .step {
      border-radius: 12px; padding: 12px; font-size: 13px; border: 1px solid var(--line);
      background: #f8fafc;
    }
    .nv-flow .step b {
      display: block; margin-bottom: 4px; font-size: 11px; text-transform: uppercase;
      letter-spacing: .06em; color: var(--muted);
    }
    .nv-flow .up { border-color: #86efac; background: #f0fdf4; }
    .nv-flow .stay { border-color: #cbd5e1; }
    .nv-flow .down { border-color: #fca5a5; background: #fef2f2; }
    .nv-phases {
      display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 16px;
    }
    .nv-phase {
      border: 1px solid var(--line); border-radius: 14px; padding: 14px;
      background: linear-gradient(180deg, #f8fafc 0%, #fff 40%);
    }
    .nv-phase h4 {
      margin: 0 0 8px; font-size: 14px; display: flex; align-items: center; gap: 8px;
    }
    .nv-phase .badge-fase {
      display: inline-block; background: var(--brand); color: #fff;
      font-size: 10px; font-weight: 800; padding: 3px 7px; border-radius: 6px;
      letter-spacing: .04em;
    }
    .nv-phase .badge-fase.f2 { background: #0f766e; }
    .nv-phase ul { margin: 0; padding-left: 16px; color: var(--muted); font-size: 13px; }
    .nv-phase li { margin: 4px 0; }
    .nv-zone-tabs {
      display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 10px;
    }
    .nv-zone-tabs button {
      border: 1px solid #cbd5e1; background: #fff; border-radius: 999px;
      padding: 5px 11px; cursor: pointer; font-size: 12px; font-weight: 600;
      font-family: inherit;
    }
    .nv-zone-tabs button.active { background: #0f172a; color: #fff; border-color: #0f172a; }
    .mock-table-wrap { overflow-x: auto; border-radius: 10px; border: 1px solid var(--line); }
    table.mock {
      width: 100%; border-collapse: collapse; font-size: 12px; background: #fff;
    }
    table.mock th, table.mock td {
      padding: 7px 8px; border-bottom: 1px solid #e2e8f0; text-align: left;
    }
    table.mock th { background: #f1f5f9; font-size: 11px; color: var(--muted); }
    table.mock tr:last-child td { border-bottom: 0; }
    table.mock .pos { font-weight: 800; width: 28px; color: var(--muted); }
    table.mock .club { font-weight: 600; }
    table.mock .num { text-align: right; font-variant-numeric: tabular-nums; }
    table.mock tr.lff td { background: #ecfdf5; }
    table.mock tr.po td { background: #eff6ff; }
    table.mock tr.asc td { background: #ecfdf5; }
    table.mock tr.desc td { background: #fef2f2; }
    table.mock .chip-r {
      display: inline-block; font-size: 9px; font-weight: 800; padding: 1px 6px;
      border-radius: 999px; margin-left: 6px; vertical-align: middle;
    }
    .chip-r.lff { background: #dcfce7; color: #166534; }
    .chip-r.po { background: #dbeafe; color: #1e40af; }
    .chip-r.desc { background: #fee2e2; color: #991b1b; }
    .chip-r.asc { background: #dcfce7; color: #166534; }
    .chip-r.keep { background: #e2e8f0; color: #334155; }
    .nv-bracket-wrap { margin-top: 8px; }
    .nv-bracket-wrap h4 { margin: 0 0 10px; font-size: 14px; }
    .bracket-tree {
      display: grid; grid-template-columns: 1.2fr 1fr 0.8fr 0.7fr; gap: 10px;
      align-items: center; overflow-x: auto; padding-bottom: 6px;
    }
    .bracket-col { display: flex; flex-direction: column; gap: 8px; justify-content: space-around; min-height: 280px; }
    .bracket-col.sf { min-height: 200px; }
    .bracket-col.fi { min-height: 120px; }
    .bk-match {
      background: #fff; border: 1px solid var(--line); border-radius: 10px;
      padding: 8px 10px; font-size: 12px; box-shadow: 0 1px 0 rgba(15,23,42,.04);
    }
    .bk-match .rnd {
      font-size: 10px; font-weight: 800; color: var(--muted); text-transform: uppercase;
      letter-spacing: .05em; margin-bottom: 4px;
    }
    .bk-match .side {
      display: flex; justify-content: space-between; gap: 8px; padding: 3px 0;
      border-top: 1px dashed #e2e8f0;
    }
    .bk-match .side:first-of-type { border-top: 0; }
    .bk-match .seed { font-weight: 700; color: var(--ink); }
    .bk-match .vs { color: var(--muted); font-size: 11px; }
    .bracket-ff {
      display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px;
    }
    .bk-region {
      border: 1px solid var(--line); border-radius: 12px; padding: 12px; background: #fff;
    }
    .bk-region h5 { margin: 0 0 8px; font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: .06em; }
    .bk-region .final-four {
      margin-top: 10px; padding-top: 10px; border-top: 1px dashed var(--line);
      font-size: 12px; color: var(--muted);
    }
    .mock-note {
      margin: 8px 0 0; font-size: 11px; color: var(--muted); font-style: italic;
    }
    #nv-map {
      height: 480px; border-radius: 12px; border: 1px solid var(--line); margin: 12px 0 14px;
    }
    .nv-map-block { margin: 18px 0 8px; }
    .nv-map-block h4 { margin: 0 0 8px; font-size: 14px; }
    .nv-medias {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
      gap: 8px; margin-bottom: 12px;
    }
    .nv-medias .stat {
      background: #f8fafc; border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px;
    }
    .nv-medias .stat b {
      display: block; font-size: 1.05rem; color: var(--brand); font-family: Outfit, sans-serif;
    }
    .nv-medias .stat span { font-size: 11px; color: var(--muted); }
    .nv-mix-toggle {
      display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 0 0 12px;
      font-size: 13px;
    }
    .st-block { margin-top: 18px; }
    .st-block h4 { margin: 0 0 8px; font-size: 14px; }
    .st-meta { font-size: 12px; color: var(--muted); margin: 0 0 10px; }
    .nac-search {
      width: min(380px, 100%); border: 1px solid var(--line); border-radius: 999px;
      padding: 8px 14px; font: inherit; margin: 0 0 12px; background: #fff;
    }
    table.cum-table td.bad { color: #b91c1c; font-weight: 600; }
    table.cum-table td.mid { color: #b45309; font-weight: 600; }
    table.cum-table td.ok { color: #047857; }
    .nac-wrap thead th { position: sticky; top: 0; z-index: 1; }
    table.mock tr.total td { background: #f1f5f9; font-weight: 700; position: sticky; bottom: 0; }

    /* Dual metrics */
    .dual { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    .dual .panel h3 { display: flex; align-items: center; gap: 8px; }

    /* Explorer */
    #explorador, #u21 { scroll-margin-top: 64px; }
    .explorer-shell {
      background: var(--paper); border: 1px solid var(--line);
      border-radius: 18px; padding: 18px 18px 22px;
    }
    .legend { display: flex; flex-wrap: wrap; gap: 12px; margin: 0 0 14px; }
    .legend span { display: inline-flex; align-items: center; gap: 6px; font-size: .85rem; color: var(--muted); }
    .dot { width: 12px; height: 12px; border-radius: 50%; display: inline-block; }
    .tabs { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 14px; }
    .tab {
      border: 1px solid #cbd5e1; background: #fff; border-radius: 8px;
      padding: 9px 14px; cursor: pointer; font-size: .9rem; font-family: inherit;
    }
    .tab.active { background: var(--brand); color: #fff; border-color: var(--brand); }
    .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-bottom: 14px; }
    .stat { background: #f8fafc; border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; }
    .stat b { display: block; font-size: 1.15rem; color: var(--brand); font-family: Outfit, sans-serif; }
    .stat span { font-size: .76rem; color: var(--muted); }
    #map { height: 520px; border-radius: 12px; border: 1px solid var(--line); }
    .filters { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 0 0 14px; }
    .chip {
      border: 1px solid #cbd5e1; background: #fff; border-radius: 999px;
      padding: 6px 12px; cursor: pointer; font-size: .8rem; color: var(--ink); font-family: inherit;
    }
    .chip.active { background: var(--brand); color: #fff; border-color: var(--brand); }
    .search-row {
      display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin: 0 0 12px;
    }
    .search-row input {
      flex: 1; min-width: 200px; border: 1px solid #cbd5e1; border-radius: 10px;
      padding: 10px 12px; font-size: 14px; font-family: inherit;
    }
    .search-row select {
      border: 1px solid #cbd5e1; border-radius: 10px; padding: 10px 12px;
      font-size: 14px; font-family: inherit; background: #fff;
    }
    table.dyn { width: 100%; border-collapse: collapse; font-size: .82rem; }
    table.dyn th, table.dyn td { padding: 7px 8px; border-bottom: 1px solid #e2e8f0; text-align: left; vertical-align: top; }
    table.dyn th { background: #f1f5f9; position: sticky; top: 0; z-index: 1; }
    table.dyn tfoot td { background: #eef2ff; font-weight: 600; border-top: 2px solid #c7d2fe; position: sticky; bottom: 0; }
    .region { font-weight: 600; }
    .muted { color: var(--muted); font-size: .88rem; line-height: 1.45; }
    .num { white-space: nowrap; }
    .mixta-only { display: none; }
    body.show-mixta .mixta-only { display: table-cell; }
    .badge-mov {
      display: inline-block; margin-left: 6px; padding: 1px 7px; border-radius: 999px;
      font-size: 10px; font-weight: 700; vertical-align: middle;
    }
    .badge-mov.ASC { background: var(--ok-bg); color: var(--ok); }
    .badge-mov.DESC { background: var(--bad-bg); color: var(--bad); }
    .badge-mov.KEEP { background: #e2e8f0; color: #334155; }

    /* Bracket mini */
    .bracket {
      display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px;
      font-size: 12px; color: var(--muted);
    }
    .bracket div {
      background: #f8fafc; border: 1px dashed var(--line); border-radius: 8px;
      padding: 10px; text-align: center;
    }

    /* Horarios */
    .horario-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    .horario-list {
      list-style: none; margin: 12px 0 0; padding: 0;
      display: grid; gap: 6px;
    }
    .horario-list li {
      display: flex; justify-content: space-between; gap: 12px;
      padding: 8px 10px; background: #f8fafc; border-radius: 8px; font-size: 14px;
    }
    .horario-list span { color: var(--muted); font-variant-numeric: tabular-nums; }

    footer.site {
      padding: 28px 0 40px; text-align: center; color: var(--muted); font-size: 12px;
    }
    footer.site a { color: var(--brand); font-weight: 600; }

    @media (max-width: 900px) {
      .kpi-strip, .grid-2, .grid-3, .dual, .nv-phases, .nv-flow, .horario-grid, .bracket, .bracket-ff, .bracket-tree {
        grid-template-columns: 1fr;
      }
      .nv-flow { grid-template-columns: 1fr; }
      .bracket-col { min-height: auto !important; }
      .cal-cell { min-height: 52px; font-size: 12px; }
      #map { height: 380px; }
      .topnav nav { display: none; }
    }
    .gate {
      position: fixed; inset: 0; z-index: 10000;
      display: flex; align-items: center; justify-content: center;
      background: linear-gradient(160deg, #0b1220 0%, #0f2a6b 55%, #1d4ed8 120%);
      padding: 24px;
    }
    .gate[hidden] { display: none !important; }
    .gate-card {
      width: min(420px, 100%); background: #fff; border-radius: 16px;
      padding: 28px 24px; box-shadow: 0 24px 48px -24px rgba(0,0,0,.45);
    }
    .gate-card h2 { margin: 0 0 6px; font-family: Outfit, sans-serif; font-size: 1.25rem; }
    .gate-card p { margin: 0 0 16px; color: var(--muted); font-size: 14px; }
    .gate-row { display: flex; gap: 8px; }
    .gate-row input {
      flex: 1; border: 1px solid var(--line); border-radius: 10px;
      padding: 10px 12px; font: inherit;
    }
    .gate-row button {
      border: 0; border-radius: 10px; background: var(--brand); color: #fff;
      font-weight: 700; padding: 10px 14px; cursor: pointer;
    }
    .gate-err { color: var(--bad); font-size: 13px; margin-top: 10px; min-height: 18px; }
    body.is-locked #site { display: none; }
  </style>
</head>
<body class="is-locked">
  <div class="gate" id="gate" role="dialog" aria-modal="true" aria-labelledby="gate-title">
    <div class="gate-card">
      <h2 id="gate-title">Acceso restringido</h2>
      <p>Ingresá la contraseña para ver la propuesta Formativas 2027.</p>
      <div class="gate-row">
        <input type="password" id="gate-pw" placeholder="Contraseña" autocomplete="current-password" autofocus/>
        <button type="button" id="gate-btn">Ingresar</button>
      </div>
      <div class="gate-err" id="gate-err"></div>
    </div>
  </div>
  <div id="site">
  <div class="topnav">
    <div class="inner">
      <span class="logo">FeBAMBA · Formativas</span>
      <nav>
        <a href="#vision">Visión</a>
        <a href="#calendario">Calendario</a>
        <a href="#horarios">Horarios</a>
        <a href="#formato">Formato</a>
        <a href="#niveles">Niveles</a>
        <a href="#movilidad">Ascensos</a>
        <a href="#explorador">Posiciones 2026</a>
        <a href="#futuro">Futuro</a>
        <a href="#nacimientos">Nacimientos</a>
        <a href="#cumplimiento">Plantillas</a>
        <a href="#u21">U19–U21</a>
      </nav>
    </div>
  </div>

  <header class="hero">
    <div class="wrap">
      <p class="eyebrow">Federación de Básquetbol del Área Metropolitana de Buenos Aires</p>
      <p class="brand-name">FeBAMBA 2027</p>
      <h1>Propuesta de competencias formativas</h1>
      <p class="lede">
        Nivel 1 en dos fases: Fase 1 regional con 32 equipos (8 por región) y
        Fase 2 Super 24 interregional (6 mejores por región, sorteo en 3×8).
        Niveles 2 a 6 por región; playoffs desde octavos.
      </p>
      <div class="cta-row">
        <a class="btn btn-primary" href="#formato">Ver formato 2027</a>
        <a class="btn btn-ghost" href="#niveles">Ver niveles</a>
      </div>
      <div class="kpi-strip">
        <div class="kpi"><b>__TOTAL_EQUIPOS__</b><span>Equipos participantes</span></div>
        <div class="kpi"><b>6</b><span>Niveles de competencia</span></div>
        <div class="kpi"><b>28 + PO</b><span>Fechas + Playoffs</span></div>
      </div>
    </div>
  </header>

  <section class="block" id="vision">
    <div class="wrap">
      <p class="sec-kicker">Visión general</p>
      <h2 class="sec-title">Un torneo por niveles, con dos lógicas de clasificación</h2>
      <p class="sec-lead">
        La jerarquía institucional (ascensos y descensos) se define por la tira.
        La excelencia por franja etaria (LFF, playoff y campeones) se define por categoría.
        En 2027 el Nivel 1 arranca regional (32) y clasifica al Super 24;
        los Niveles 2 a 6 se juegan por región (8 equipos por región).
      </p>
      <div class="stats" id="vision-regiones" aria-label="Equipos por región"></div>
      <div class="dual">
        <div class="panel">
          <span class="tag tag-mid">Tabla por tira</span>
          <h3>Ascensos y descensos</h3>
          <p>
            Suma acumulada de <strong>U13 + U15 + U17 + U21</strong>.
            U11 y U9 aportan punto de presentación.
            U9: en N1–N3 completa con 12 (mín. 6 U9 + 6 U7); en N4–N6 completa con 8 (6 U9 + 2 U7).
          </p>
          <ul>
            <li>Define en qué nivel compite el club</li>
            <li>Métrica de jerarquía institucional</li>
          </ul>
        </div>
        <div class="panel">
          <span class="tag tag-ok">Por categoría</span>
          <h3>LFF, playoff y campeones</h3>
          <p>
            Posición individual en <strong>U11, U13, U15, U17 y U21</strong>.
            Un club puede clasificar al playoff en una categoría aunque su tira global no lidere.
          </p>
          <ul>
            <li>Premia el trabajo específico por generación</li>
            <li>Determina campeones de nivel y categoría</li>
          </ul>
        </div>
      </div>
    </div>
  </section>

  <section class="block alt" id="calendario">
    <div class="wrap">
      <p class="sec-kicker">Calendario 2027 · tentativo</p>
      <h2 class="sec-title">28 fechas + playoffs</h2>
      <p class="sec-lead">
        Elegí un mes para ver el calendario. En azul: fechas de competencia.
        En rojo: fines de semana o días excluidos. En naranja: playoffs. En amarillo: potencial conflicto.
      </p>
      <div class="cal-shell">
        <div class="cal-month-tabs" id="cal-tabs" role="tablist" aria-label="Meses 2027"></div>
        <div class="cal-toolbar">
          <h3 id="cal-title">—</h3>
          <div class="cal-legend">
            <span><i class="lg-play"></i>Fecha</span>
            <span><i class="lg-excl"></i>Excluido</span>
            <span><i class="lg-po"></i>Playoff</span>
            <span><i class="lg-warn"></i>Potencial</span>
          </div>
        </div>
        <div class="cal-grid-days" id="cal-grid" aria-live="polite"></div>
        <div class="cal-detail" id="cal-detail"></div>
      </div>
      <div class="note-box">
        Calendario tentativo: sujeto a fines de semana largos nacionales, elecciones y política de feriados del Consejo.
      </div>
    </div>
  </section>

  <section class="block" id="horarios">
    <div class="wrap">
      <p class="sec-kicker">Jornada</p>
      <h2 class="sec-title">Horario de la jornada</h2>
      <p class="sec-lead">
        Ascendente etario: de 09:00 a 16:30, con 1 h 30 entre categorías.
      </p>
      <div class="panel" style="max-width:420px">
        <span class="tag tag-ok">Horario</span>
        <h3>Ascendente etario</h3>
        <ul class="horario-list">
          <li>U9 <span>09:00</span></li>
          <li>U11 <span>10:30</span></li>
          <li>U13 <span>12:00</span></li>
          <li>U15 <span>13:30</span></li>
          <li>U17 <span>15:00</span></li>
          <li>U21 <span>16:30</span></li>
        </ul>
        <ul>
          <li class="check">✔ Continuidad entrenadores / dobles categorías</li>
          <li class="check">✔ Adolescentes alineados al ritmo circadiano</li>
          <li class="check">✔ Ventana 09:00–16:30 · 1 h 30 entre categorías</li>
          <li class="cross">✖ U21 requiere dupla arbitral adicional</li>
        </ul>
      </div>
    </div>
  </section>

  <section class="block alt" id="formato">
    <div class="wrap">
      <p class="sec-kicker">Formato 2027</p>
      <h2 class="sec-title">Nivel 1: Fase 1 (32) → Super 24 · N2 a N6 regionales</h2>
      <p class="sec-lead">
        Son fases distintas. En Nivel 1, la Fase 1 es regional con 32 equipos;
        los 6 mejores de cada región clasifican al Super 24 (Fase 2 interregional).
        Los Niveles 2 a 6 se disputan por región (8 por región). Playoffs desde octavos.
      </p>
      <div class="grid-2">
        <div class="panel">
          <span class="tag tag-mid">Nivel 1 · Fase 1</span>
          <h3>32 equipos · regional</h3>
          <p>
            Norte, Oeste, Centro y Sur con 8 equipos cada uno.
            Catorce fechas ida y vuelta.
          </p>
          <ul>
            <li>Armado inicial: <strong>los 8 equipos Inter A 2026 por región</strong></li>
            <li>Top 6 por región → Super 24</li>
            <li>Últimos 2 por región → Fase 2 de Nivel 2</li>
          </ul>
        </div>
        <div class="panel">
          <span class="tag tag-ok">Nivel 1 · Fase 2</span>
          <h3>Super 24 · interregional</h3>
          <p>
            Los 6 mejores de cada región (24) juegan el Super 24:
            sorteo en 3 zonas de 8.
          </p>
          <ul>
            <li>Sorteo interregional (3 × 8)</li>
            <li>Playoffs: 5 mejores de cada zona + mejor 6.º (16 a octavos)</li>
            <li>Desempate del 6.º: goal average, +goles a favor, −goles en contra</li>
            <li>A fin de año: movilidad ±2 por región con Nivel 2</li>
          </ul>
        </div>
      </div>
      <div class="grid-2" style="margin-top:16px">
        <div class="panel">
          <span class="tag tag-mid">Niveles 2 → 6</span>
          <h3>Regionales · 8 por región</h3>
          <ul>
            <li>4 regiones × 8 = 32 equipos por nivel</li>
            <li>Fase 2 N2: incorpora los 2 no clasificados de N1 por región</li>
            <li>2 ascensos / 2 descensos por región a fin de año</li>
            <li>Playoffs desde octavos</li>
          </ul>
        </div>
        <div class="panel">
          <span class="tag tag-warn">Armado inicial 2027</span>
          <h3>Por origen 2026</h3>
          <ul>
            <li><strong>N1</strong>: Interconferencia A 2026 (8/región)</li>
            <li><strong>N2</strong>: Interconferencia B 2026 (8/región)</li>
            <li><strong>N3</strong>: 8 mejores GES Nivel 1 2026 por región</li>
            <li><strong>N4–N6</strong>: resto GES N1 + mejores GES N2/N3 hasta completar 8/región; N6 absorbe el remanente</li>
          </ul>
        </div>
      </div>
    </div>
  </section>

  <section class="block" id="niveles">
    <div class="wrap-wide">
      <p class="sec-kicker">Desarrollo por nivel</p>
      <h2 class="sec-title">Formato, clasificación y movilidad</h2>
      <p class="sec-lead">
        Elegí un nivel. En Nivel 1: Fase 1 regional (32) y Fase 2 Super 24.
        En N2–N6: formato regional. Cupos LFF / playoffs por fase y zona.
      </p>
      <div class="nv-shell">
        <div class="nv-tabs" id="nv-tabs" role="tablist" aria-label="Niveles 2027"></div>
        <div id="nv-content"></div>
      </div>
    </div>
  </section>

  <section class="block" id="movilidad">
    <div class="wrap-wide">
      <p class="sec-kicker">Proyección 2027</p>
      <h2 class="sec-title">Cómo se decide cada ascenso y descenso</h2>
      <p class="sec-lead">
        La movilidad de nivel se define con la <strong>tabla por tira</strong>
        (suma U13 + U15 + U17 + U21; U11 solo aporta presentación).
        Armado inicial 2027: <strong>Inter A → Nivel 1</strong>,
        <strong>Inter B → Nivel 2</strong>,
        <strong>8 mejores GES N1 → Nivel 3</strong>; el resto de GES N1 y los
        mejores de GES N2/N3 completan N4–N5 (8/región) y N6 recibe el remanente.
        Corte standings: <span id="mov-fecha">—</span>.
      </p>
      <div class="grid-2">
        <div class="panel">
          <span class="tag tag-ok">Nivel 1 · F1 → Super 24</span>
          <h3>Armado y clasificación</h3>
          <ul>
            <li>Iniciales: equipos Interconferencia A 2026 (8/región · 32)</li>
            <li>Fase 1 regional: top 6/región → Super 24</li>
            <li>Fase 1: últimos 2/región → Fase 2 de Nivel 2</li>
            <li>Super 24 playoff: 5 mejores/zona + mejor 6.º (GA / GF / GC)</li>
          </ul>
        </div>
        <div class="panel">
          <span class="tag tag-mid">Nivel 2 · regional</span>
          <h3>Armado Inter B + movilidad</h3>
          <ul>
            <li>Iniciales: equipos Interconferencia B 2026 (8/región · 32)</li>
            <li>En Fase 2 recibe los 2 no clasificados de N1 por región</li>
            <li>A fin de año: 2 ascensos a Nivel 1 por región</li>
            <li>A fin de año: 2 descensos a Nivel 3 por región</li>
          </ul>
        </div>
        <div class="panel">
          <span class="tag tag-mid">Niveles 3, 4 y 5</span>
          <h3>Cascada GES 2026</h3>
          <ul>
            <li>N3: 8 mejores GES Nivel 1 2026 por región</li>
            <li>N4: resto GES N1 + mejores GES N2 hasta 8/región</li>
            <li>N5: resto GES N2 + mejores GES N3 hasta 8/región</li>
            <li>2 ascensos y 2 descensos por región a fin de año</li>
          </ul>
        </div>
        <div class="panel">
          <span class="tag tag-mid">Nivel 6 · piso</span>
          <h3>Sin descenso de nivel</h3>
          <ul>
            <li>Recibe el remanente de GES N3 (+ 2 descendidos de N5 en el ciclo)</li>
            <li>Disputa 2 ascensos hacia Nivel 5 por región</li>
            <li>Último escalón del esquema formativo</li>
          </ul>
        </div>
      </div>

      <h3 style="margin:32px 0 10px;font-size:1.05rem">Equipos por nivel 2027</h3>
      <div class="stats" id="mov-cupos"></div>
      <div class="nv-tabs" id="mov-n2027-tabs" role="tablist" aria-label="Niveles 2027"></div>
      <div id="mov-n2027-lista"></div>
    </div>
  </section>

  <section class="block alt" id="explorador">
    <div class="wrap-wide">
      <p class="sec-kicker">Tabla de posiciones 2026</p>
      <h2 class="sec-title">Segunda fase · Formativas (GES)</h2>
      <p class="sec-lead">
        Tablas de la Segunda Fase (corte al <span id="st-fecha">—</span>).
        Elegí la fase y la zona: Interconferencia A/B o GES Niveles 1–3.
        La columna <strong>2027</strong> muestra el nivel proyectado
        (tira U13+U15+U17+U21; U11 solo presentación).
      </p>
      <div class="nv-shell">
        <div class="nv-tabs" id="st-fase-tabs" role="tablist" aria-label="Fases Segunda 2026"></div>
        <div class="nv-zone-tabs" id="st-zona-tabs" style="margin-bottom:12px"></div>
        <div id="st-tabla-wrap"></div>
      </div>
    </div>
  </section>

  <section class="block" id="futuro">
    <div class="wrap-wide">
      <p class="sec-kicker">Sugerencia a futuro</p>
      <h2 class="sec-title">Formato evolutivo · Super 32 interregional</h2>
      <p class="sec-lead">
        El esquema con Niveles 1 y 2 interregionales en Super 32 (zonas armadas
        por paridad) queda documentado como hoja de ruta opcional para temporadas
        posteriores, cuando la madurez competitiva y logística lo permitan.
      </p>
      <div class="grid-2">
        <div class="panel">
          <span class="tag tag-mid">Idea central</span>
          <h3>Super 32 en N1 y N2</h3>
          <ul>
            <li>32 equipos por nivel · 4 zonas de 8 · 14 fechas por fase</li>
            <li>Fase 1 y Fase 2 interregionales (sin anclar zona = región)</li>
            <li>Reagrupación en Fase 2: no repetir rivales de Fase 1 en el mismo grupo</li>
            <li>Playoff por categoría: top 4 de cada grupo · desde octavos</li>
            <li>Movilidad por tira: ±2 por zona (8 ascensos / 8 descensos entre N1 y N2)</li>
          </ul>
        </div>
        <div class="panel">
          <span class="tag tag-ok">Por qué conservarlo</span>
          <h3>Paridad y desarrollo</h3>
          <ul>
            <li>Maximiza paridad competitiva entre zonas</li>
            <li>Reduce el sesgo de fuerza desigual entre regiones</li>
            <li>Mantiene el mismo calendario de 28 fechas + playoffs</li>
            <li>Puede convivir con N3–N6 regionales (como en la propuesta original)</li>
          </ul>
        </div>
      </div>
      <h3 style="margin:28px 0 12px;font-size:1.05rem">Armado de zonas · tres planes</h3>
      <div class="grid-3">
        <div class="panel">
          <span class="tag tag-ok">Plan A · preferido a futuro</span>
          <h3>Sin regionalización</h3>
          <p>Sorteo equilibrado en 4 copones según rendimiento previo.</p>
          <ul>
            <li class="check">✔ Máxima paridad competitiva</li>
            <li class="check">✔ Alineado al desarrollo formativo</li>
          </ul>
        </div>
        <div class="panel">
          <span class="tag tag-mid">Plan B · intermedio</span>
          <h3>2 + 2 subregiones</h3>
          <p>2 zonas Norte–Oeste + 2 zonas Centro–Sur.</p>
          <ul>
            <li class="check">✔ Reduce distancias</li>
            <li class="check">✔ Balance competitividad / logística</li>
          </ul>
        </div>
        <div class="panel">
          <span class="tag tag-bad">Plan C · no recomendado</span>
          <h3>Regionalizado 100%</h3>
          <p>Una zona = una región (Norte, Oeste, Centro, Sur).</p>
          <ul>
            <li class="cross">✖ Paridad desigual entre regiones</li>
            <li class="cross">✖ Clasificación inequitativa</li>
          </ul>
        </div>
      </div>
      <div class="note-box" style="margin-top:18px">
        Esta sección es una <strong>sugerencia evolutiva</strong>, no el reglamento 2027.
      </div>

      <h3 style="margin:36px 0 10px;font-size:1.15rem">Mapa de equipos y distancias</h3>
      <p class="sec-lead" style="margin-bottom:14px">
        Explorá sedes y medias de viaje por nivel para evaluar los planes de armado
        interregional (paridad vs logística).
      </p>
      <div class="nv-shell">
        <div class="nv-tabs" id="futuro-map-tabs" role="tablist" aria-label="Mapas por nivel"></div>
        <div id="futuro-map-content"></div>
      </div>
    </div>
  </section>

  <section class="block alt" id="nacimientos">
    <div class="wrap-wide">
      <p class="sec-kicker">Planteles 2026</p>
      <h2 class="sec-title">Jugadores por año de nacimiento</h2>
      <p class="sec-lead">
        Infantiles, Cadetes, Juveniles, Liga Próximo, Mini y Pre Mini.
        Cada jugador cuenta una vez por equipo si tuvo minutos en un acta
        jugada hasta el <span id="nac-fecha">—</span>.
        Años 2019 a 2006. La celda vacía es cero.
      </p>
      <div class="stats" id="nac-stats"></div>
      <input id="nac-q" class="nac-search" type="search" placeholder="Buscar equipo"/>
      <p class="st-meta" id="nac-nota"></p>
      <div id="nac-tabla"></div>
    </div>
  </section>

  <section class="block" id="cumplimiento">
    <div class="wrap-wide">
      <p class="sec-kicker">Cumplimiento 2026</p>
      <h2 class="sec-title">Completar plantilla por categoría y nivel</h2>
      <p class="sec-lead">
        Equipo-partido: ¿completa plantilla? U9/U11/U13: ≥12 en acta cat+anterior
        con ≥6 de la categoría (6+6…12+0; máx. 15; todos deben jugar un cuarto)
        · U15: ≥10 de la categoría en acta · U17: ≥8 · U21: ≥5.
        Corte <span id="cum-fecha">—</span>.
      </p>
      <div class="stats" id="cum-stats"></div>
      <p class="st-meta" id="cum-nota"></p>
      <h3 style="margin:28px 0 10px;font-size:1.05rem">Promedio de jugadores en acta · por nivel</h3>
      <p class="st-meta" style="margin:0 0 10px">
        Comparación entre niveles (jugadores con minutos &gt; 0). Referencia: completar con 12;
        en U9/U11/U13 el techo reglamentario es 15.
      </p>
      <div id="cum-matriz-prom"></div>
      <h3 style="margin:32px 0 10px;font-size:1.05rem">% que no completa · por nivel</h3>
      <div id="cum-matriz"></div>
      <p class="st-meta" style="margin-top:18px">
        Minutos (10–20 / ≥10) y cuartos consecutivos o Q1+Q2 son reglas de juego aparte:
        no restan del cupo de 12. Informe técnico:
        <a href="cumplimiento_plantillas_formativas.html">cumplimiento_plantillas_formativas.html</a>.
      </p>
    </div>
  </section>

  <section class="block alt" id="u21">
    <div class="wrap-wide">
      <p class="sec-kicker">Liga Próximo · U21</p>
      <h2 class="sec-title">Minutos por año de nacimiento (U19–U21)</h2>
      <p class="sec-lead">
        Promedio de minutos por aparición en acta, por equipo y año de nacimiento
        (2005–2008); entre paréntesis, jugadores únicos de ese año.
        U19 = 2007–2008. Filtrá por nivel: la fila TOTAL recalcula el promedio
        ponderado del filtro. Corte <span id="u21-fecha">—</span>.
      </p>
      <div class="nv-tabs" id="u21-nivel-tabs" role="tablist" aria-label="Niveles U21"></div>
      <p class="st-meta" id="u21-nota"></p>
      <div id="u21-tabla"></div>
    </div>
  </section>

  <footer class="site">
    <div class="wrap">
      Propuesta FeBAMBA Formativas 2027
    </div>
  </footer>

<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
/* —— Calendario 2027 (tabs por mes) —— */
const CAL_YEAR = 2027;
const CAL_MONTHS = [
  {
    m: 3, label: 'Marzo', fase: '1', faseLabel: 'Fase 1',
    play: {13: 'Fecha', 20: 'Fecha'},
    excluded: {26: 'Semana Santa', 27: 'Semana Santa', 28: 'Semana Santa'},
    warn: {},
    playoff: {},
    resumen: 'Fechas 13 y 20. Semana Santa 26–28 excluida.'
  },
  {
    m: 4, label: 'Abril', fase: '1', faseLabel: 'Fase 1',
    play: {10: 'Fecha', 17: 'Fecha', 24: 'Fecha'},
    excluded: {2: 'Finde largo', 3: 'Finde largo', 4: 'Finde largo'},
    warn: {},
    playoff: {},
    resumen: 'Fechas 10, 17 y 24. Finde largo 2–4 excluido.'
  },
  {
    m: 5, label: 'Mayo', fase: '1', faseLabel: 'Fase 1',
    play: {8: 'Fecha', 15: 'Fecha', 22: 'Fecha', 29: 'Fecha'},
    excluded: {1: 'Feriado 1/5'},
    warn: {},
    playoff: {},
    resumen: 'Fechas 8, 15, 22 y 29. El 1/5 queda excluido.'
  },
  {
    m: 6, label: 'Junio', fase: '1', faseLabel: 'Fase 1',
    play: {5: 'Fecha', 12: 'Fecha', 20: 'Fecha', 26: 'Fecha'},
    excluded: {},
    warn: {19: 'Finde largo potencial', 20: 'Finde largo potencial', 21: 'Finde largo potencial'},
    playoff: {},
    resumen: 'Fechas 5, 12, 20 y 26. Finde 19–21 potencial (puede reprogramarse).'
  },
  {
    m: 7, label: 'Julio', fase: '1', faseLabel: 'Fase 1',
    play: {3: 'Fecha', 10: 'Fecha', 17: 'Fecha'},
    excluded: {9: 'Finde largo', 11: 'Finde largo', 24: 'Vacaciones de invierno', 31: 'Vacaciones de invierno'},
    warn: {10: 'Finde largo 9–11 (revisar)'},
    playoff: {},
    resumen: 'Fechas 3, 10 y 17. Finde 9–11 excluido salvo revisión del 10; 24 y 31 vacaciones. Reanuda 7/8.'
  },
  {
    m: 8, label: 'Agosto', fase: '2', faseLabel: 'Fase 2',
    play: {7: 'Fecha', 14: 'Fecha', 21: 'Fecha', 28: 'Fecha'},
    excluded: {},
    warn: {14: 'Puente potencial', 15: 'Puente potencial', 16: 'Puente potencial'},
    playoff: {},
    resumen: 'Fechas 7, 14, 21 y 28. Puente 14–16 potencial.'
  },
  {
    m: 9, label: 'Septiembre', fase: '2', faseLabel: 'Fase 2',
    play: {4: 'Fecha', 11: 'Fecha', 18: 'Fecha', 25: 'Fecha'},
    excluded: {},
    warn: {},
    playoff: {},
    resumen: 'Fechas 4, 11, 18 y 25.'
  },
  {
    m: 10, label: 'Octubre', fase: '2', faseLabel: 'Fase 2',
    play: {2: 'Fecha', 16: 'Fecha', 23: 'Fecha', 30: 'Fecha'},
    excluded: {10: 'EAM Minibásquet'},
    warn: {23: 'Elecciones presidenciales'},
    playoff: {},
    resumen: 'Fechas 2, 16, 23 y 30. 10/10 EAM excluido; 23/10 sujeto a elecciones.'
  },
  {
    m: 11, label: 'Noviembre', fase: '2', faseLabel: 'Fase 2',
    play: {6: 'Fecha', 13: 'Fecha', 20: 'Fecha'},
    excluded: {},
    warn: {20: 'Finde largo potencial'},
    playoff: {27: 'Octavos de final'},
    resumen: 'Fechas 6, 13 y 20. Playoffs: octavos el 27. 20/11 potencial finde largo.'
  },
  {
    m: 12, label: 'Diciembre', fase: 'po', faseLabel: 'Playoffs',
    play: {},
    excluded: {},
    warn: {},
    playoff: {4: 'Cuartos', 8: 'Semifinal', 9: 'Semifinal', 11: 'Finales'},
    resumen: 'Playoffs: 4 cuartos · 8–9 semis · 11 finales.'
  }
];

const DOW = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];

function daysInMonth(year, month) {
  return new Date(year, month, 0).getDate();
}
/** Lunes=0 … Domingo=6 */
function mondayIndex(year, month, day) {
  const js = new Date(year, month - 1, day).getDay(); // Dom=0
  return (js + 6) % 7;
}

function renderCalMonth(idx) {
  const meta = CAL_MONTHS[idx];
  document.getElementById('cal-title').textContent =
    `${meta.label} ${CAL_YEAR} · ${meta.faseLabel}`;
  document.getElementById('cal-detail').innerHTML =
    `<strong>${meta.label}:</strong> ${meta.resumen}`;

  const grid = document.getElementById('cal-grid');
  let html = DOW.map(d => `<div class="cal-dow">${d}</div>`).join('');
  const firstPad = mondayIndex(CAL_YEAR, meta.m, 1);
  for (let i = 0; i < firstPad; i++) html += `<div class="cal-cell empty"></div>`;

  const nDays = daysInMonth(CAL_YEAR, meta.m);
  for (let d = 1; d <= nDays; d++) {
    const classes = ['cal-cell'];
    let tag = '';
    const isPlay = meta.play[d];
    const isExcl = meta.excluded[d];
    const isWarn = meta.warn[d];
    const isPo = meta.playoff[d];

    // Prioridad visual: playoff > excluido > warn > play
    if (isPo) {
      classes.push('playoff');
      tag = isPo;
    } else if (isExcl && !isPlay) {
      classes.push('excluded');
      tag = isExcl;
    } else if (isPlay && isWarn) {
      classes.push('play', 'warn');
      tag = `${isPlay} · ${isWarn}`;
    } else if (isPlay && isExcl) {
      classes.push('excluded');
      tag = `${isExcl} (no juega)`;
    } else if (isPlay) {
      classes.push('play');
      tag = isPlay;
    } else if (isWarn) {
      classes.push('warn');
      tag = isWarn;
    } else if (isExcl) {
      classes.push('excluded');
      tag = isExcl;
    }

    html += `<div class="${classes.join(' ')}"><span class="num">${d}</span>` +
      (tag ? `<span class="tag-day">${tag}</span>` : '') +
      `</div>`;
  }
  grid.innerHTML = html;
}

(function initCal() {
  const tabs = document.getElementById('cal-tabs');
  CAL_MONTHS.forEach((meta, i) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.setAttribute('role', 'tab');
    b.dataset.fase = meta.fase;
    b.innerHTML = `<span class="fase-dot"></span>${meta.label}`;
    b.addEventListener('click', () => {
      tabs.querySelectorAll('button').forEach(x => x.classList.remove('active'));
      b.classList.add('active');
      history.replaceState(null, null, `#calendario-m${meta.m}`);
      renderCalMonth(i);
    });
    tabs.appendChild(b);
  });
  let start = 0;
  const h = window.location.hash;
  if (h && h.startsWith('#calendario-m')) {
    const mm = parseInt(h.replace('#calendario-m', ''), 10);
    const found = CAL_MONTHS.findIndex(x => x.m === mm);
    if (found >= 0) start = found;
  }
  tabs.children[start].classList.add('active');
  renderCalMonth(start);
})();

const DATA = __DATA_JS__;
const COLORS = DATA.colores_region;
const REGION_ORDER = ['CENTRO', 'NORTE', 'OESTE', 'SUR'];
const STANDINGS = __STANDINGS_JS__;
const NIVELES_2027 = __NIVELES_2027_JS__;
const NACIMIENTOS = __NACIMIENTOS_JS__;
const CUMPLIMIENTO = __CUMPLIMIENTO_JS__;

/* —— Niveles: tabs + mocks gráficos —— */
const NIVELES_FMT = [
  {
    id: 1,
    tab: 'Nivel 1',
    tabSub: 'F1 32 → Super 24',
    titulo: 'Nivel 1 · Fase 1 (32) → Super 24',
    sub: 'Fase 1 regional 4×8 · top 6/región al Super 24 (sorteo 3×8) · playoffs 5+mejor 6.º',
    tipo: 'hybrid',
    kpis: [
      ['32', 'Fase 1 (8×4)'],
      ['5/región', 'LFF (F1 · cat.)'],
      ['6/región', '→ Super 24'],
      ['5+1', 'PO por zona (+ mejor 6.º)'],
    ],
    flow: [
      ['stay', 'Armado F1', 'Equipos Interconferencia A 2026 (8/región · 32)'],
      ['up', 'Super 24', 'Top 6 de cada región clasifican a Fase 2'],
      ['down', 'A Nivel 2 (F2)', 'Últimos 2 de cada región (−8)'],
    ],
    fase1: {
      title: 'Fase 1 · Regional (32)',
      bullets: [
        '4 regiones × 8 · 14 fechas (ida y vuelta)',
        'Armado: Interconferencia A 2026 (8 por región)',
        'LFF por categoría: top 5 de cada región',
        'Top 6 por región → Super 24',
        'Últimos 2 por región → Fase 2 de Nivel 2',
      ],
      s24Rows: 6,
      descRows: 2,
      lffRows: 5,
      poRows: 0,
    },
    fase2: {
      title: 'Fase 2 · Super 24',
      bullets: [
        '24 equipos · sorteo interregional en 3 zonas de 8',
        'Playoffs por categoría: 5 mejores de cada zona + mejor 6.º → 16 a octavos',
        'Empate por el 6.º: goal average, +goles a favor, −goles en contra',
        'A fin de año: 2 plazas de ingreso por región desde Nivel 2',
      ],
      lffRows: 0,
      descRows: 0,
      poRows: 5,
      poNote: 'Mejor 6.º entre zonas (GA / GF / GC)',
    },
    zonas: ['Zona A', 'Zona B', 'Zona C'],
    zonasF1: ['Norte', 'Oeste', 'Centro', 'Sur'],
    bracket: 'inter',
  },
  {
    id: 2,
    tab: 'Nivel 2',
    tabSub: 'Regional · 8/región',
    titulo: 'Nivel 2 · Regional',
    sub: '4 regiones × 8 · en F2 recibe 2 no clasificados de N1 · 2 ascensos/región a N1',
    tipo: 'regional',
    kpis: [
      ['32', 'equipos'],
      ['4 × 8', 'regiones'],
      ['3/región', 'LFF (F1 · cat.)'],
      ['2/región', 'ascensos a N1'],
    ],
    flow: [
      ['up', 'Ascenso a N1', '2 por región a fin de año (1º–2º F2)'],
      ['stay', 'Armado inicial', 'Interconferencia B 2026 (8/región)'],
      ['down', 'Descenso a N3', '2 por región a fin de año (7º–8º F2)'],
    ],
    fase1: {
      title: 'Fase 1 · Regional',
      bullets: [
        'Armado: Interconferencia B 2026 (8 por región)',
        '14 fechas ida y vuelta',
        'LFF por categoría: top 3 de cada región',
        'Top 6 → F2 Nivel 2 · últimos 2 → F2 Nivel 3',
      ],
      clasifRows: 6,
      descRows: 2,
      lffRows: 3,
      poRows: 0,
    },
    fase2: {
      title: 'Fase 2 · Regional (32)',
      bullets: [
        'Por región: 2 N1 (7º–8º) + 6 N2 (1º–6º)',
        '2 ascensos a Nivel 1 por región a fin de año',
        '2 descensos a Nivel 3 por región a fin de año',
        'Playoffs desde octavos',
      ],
      ascRows: 2,
      descRows: 2,
      poRows: 4,
      lffRows: 0,
    },
    zonas: ['Norte', 'Oeste', 'Centro', 'Sur'],
    bracket: 'inter',
  },
  {
    id: 3,
    tab: 'Nivel 3',
    tabSub: 'Regional · 8/región',
    titulo: 'Nivel 3 · Regional',
    sub: 'Armado F2: 2 N2 (7º–8º) + 6 N3 (1º–6º) · 2 ASC/DESC por región',
    tipo: 'regional',
    kpis: [
      ['32', 'equipos'],
      ['4 × 8', 'regiones'],
      ['1/región', 'LFF (F1 · cat.)'],
      ['2/región', 'ascensos a N2'],
    ],
    flow: [
      ['up', 'Ascenso a N2', '2 por región a fin de año (1º–2º F2)'],
      ['stay', 'Armado F2', '2 N2 (7º–8º) + 6 N3 (1º–6º)'],
      ['down', 'Descenso a N4', '2 por región a fin de año (7º–8º F2)'],
    ],
    fase1: {
      title: 'Fase 1 · Regional',
      bullets: [
        'Norte · Oeste · Centro · Sur · 8 por región',
        '14 fechas ida y vuelta',
        'LFF por categoría: 1 clasificado por región',
        'Top 6 → F2 Nivel 3 · últimos 2 → F2 Nivel 4',
      ],
      clasifRows: 6,
      descRows: 2,
      lffRows: 1,
      poRows: 0,
    },
    fase2: {
      title: 'Fase 2 · Regional',
      bullets: [
        'Por región: 2 N2 (7º–8º) + 6 N3 (1º–6º)',
        '2 ascensos a Nivel 2 por región a fin de año',
        '2 descensos a Nivel 4 por región a fin de año',
        'Playoffs desde octavos',
      ],
      ascRows: 2,
      descRows: 2,
      poRows: 4,
      lffRows: 0,
    },
    zonas: ['Norte', 'Oeste', 'Centro', 'Sur'],
    bracket: 'inter',
  },
  {
    id: 4,
    tab: 'Nivel 4',
    tabSub: 'Regional · 8/región',
    titulo: 'Nivel 4 · Regional',
    sub: 'Armado F2: 2 N3 (7º–8º) + 6 N4 (1º–6º) · 2 ASC/DESC por región',
    tipo: 'regional',
    kpis: [['32', 'equipos'], ['4 × 8', 'regiones'], ['2/región', 'ascensos a N3'], ['PO', 'desde octavos']],
    flow: [
      ['up', 'Ascenso a N3', '2 por región a fin de año (1º–2º F2)'],
      ['stay', 'Armado F2', '2 N3 (7º–8º) + 6 N4 (1º–6º)'],
      ['down', 'Descenso a N5', '2 por región a fin de año (7º–8º F2)'],
    ],
    fase1: {
      title: 'Fase 1 · Regional',
      bullets: [
        '8 por región · 14 fechas',
        'Top 6 → F2 Nivel 4 · últimos 2 → F2 Nivel 5',
      ],
      clasifRows: 6, descRows: 2, lffRows: 0, poRows: 0,
    },
    fase2: {
      title: 'Fase 2 · Regional',
      bullets: [
        'Por región: 2 N3 (7º–8º) + 6 N4 (1º–6º)',
        '2 ascensos a N3 por región',
        '2 descensos a N5 por región',
        'Playoffs desde octavos',
      ],
      ascRows: 2, descRows: 2, poRows: 4, lffRows: 0,
    },
    zonas: ['Norte', 'Oeste', 'Centro', 'Sur'],
    bracket: 'inter',
  },
  {
    id: 5,
    tab: 'Nivel 5',
    tabSub: 'Regional · 8/región',
    titulo: 'Nivel 5 · Regional',
    sub: 'Armado F2: 2 N4 (7º–8º) + 6 N5 (1º–6º) · 2 ASC/DESC por región',
    tipo: 'regional',
    kpis: [['32', 'equipos'], ['4 × 8', 'regiones'], ['2/región', 'ascensos a N4'], ['PO', 'desde octavos']],
    flow: [
      ['up', 'Ascenso a N4', '2 por región a fin de año (1º–2º F2)'],
      ['stay', 'Armado F2', '2 N4 (7º–8º) + 6 N5 (1º–6º)'],
      ['down', 'Descenso a N6', '2 por región a fin de año (7º–8º F2)'],
    ],
    fase1: {
      title: 'Fase 1 · Regional',
      bullets: [
        '8 por región · 14 fechas',
        'Top 6 → F2 Nivel 5 · últimos 2 → F2 Nivel 6',
      ],
      clasifRows: 6, descRows: 2, lffRows: 0, poRows: 0,
    },
    fase2: {
      title: 'Fase 2 · Regional',
      bullets: [
        'Por región: 2 N4 (7º–8º) + 6 N5 (1º–6º)',
        '2 ascensos a N4 por región',
        '2 descensos a N6 por región',
        'Playoffs desde octavos',
      ],
      ascRows: 2, descRows: 2, poRows: 4, lffRows: 0,
    },
    zonas: ['Norte', 'Oeste', 'Centro', 'Sur'],
    bracket: 'inter',
  },
  {
    id: 6,
    tab: 'Nivel 6',
    tabSub: 'Piso · regional',
    titulo: 'Nivel 6 · Piso',
    sub: 'Armado: 2 N5 (7º–8º) + restantes N6 · 2 ASC/región · sin descenso',
    tipo: 'regional',
    kpis: [['Piso', 'sin descenso'], ['Restante', 'por región'], ['2/región', 'ascensos a N5'], ['PO', 'desde octavos']],
    flow: [
      ['up', 'Ascenso a N5', '2 por región a fin de año (1º–2º F2)'],
      ['stay', 'Armado', '2 N5 (7º–8º) + restantes N6 por región'],
      ['stay', 'Sin descenso', 'Último nivel del esquema'],
    ],
    fase1: {
      title: 'Fase 1 · Regional',
      bullets: [
        'Por región: 2 N5 (7º–8º) + restantes N6',
        '14 fechas · sin descenso de nivel',
      ],
      clasifRows: 0, descRows: 0, lffRows: 0, poRows: 0,
    },
    fase2: {
      title: 'Fase 2 · piso',
      bullets: [
        '2 ascensos a Nivel 5 por región a fin de año',
        'Sin descenso de nivel',
        'Playoffs desde octavos',
      ],
      ascRows: 2, descRows: 0, poRows: 4, lffRows: 0,
    },
    zonas: ['Norte', 'Oeste', 'Centro', 'Sur'],
    bracket: 'inter',
  },
];

const MOCK_CLUBS = [
  'Atenas Mock', 'Belgrano Mock', 'Central Mock', 'Defensores Mock',
  'Estudiantes Mock', 'Ferro Mock', 'Gimnasia Mock', 'Huracán Mock',
];

function mockRows(faseCfg, modo) {
  // modo: 'categoria' → LFF / PO · 'tira' → S32 / →F2 / ASC / DESC
  const rows = [];
  const porCat = modo === 'categoria';
  for (let i = 0; i < 8; i++) {
    const pos = i + 1;
    let mark = '';
    let cls = '';
    if (porCat) {
      if (faseCfg.lffRows && pos <= faseCfg.lffRows) {
        mark = 'LFF';
        cls = 'lff';
      } else if (faseCfg.poRows && pos <= faseCfg.poRows) {
        mark = 'PO';
        cls = 'po';
      }
    } else {
      if (faseCfg.descRows && pos > 8 - faseCfg.descRows) {
        mark = 'DESC';
        cls = 'desc';
      } else if (faseCfg.s24Rows && pos <= faseCfg.s24Rows) {
        mark = 'S24';
        cls = 'asc';
      } else if (faseCfg.clasifRows && pos <= faseCfg.clasifRows) {
        mark = '→F2';
        cls = 'asc';
      } else if (faseCfg.ascRows && pos <= faseCfg.ascRows) {
        mark = 'ASC';
        cls = 'asc';
      }
    }
    const pts = 28 - i * 2 - (i % 2);
    const pj = 14;
    const pg = Math.max(2, 12 - i);
    rows.push({ pos, club: MOCK_CLUBS[i], pts, pj, pg, mark, cls });
  }
  return rows;
}

function chipClass(mark) {
  if (mark === 'DESC') return 'desc';
  if (mark === 'PO') return 'po';
  if (mark === 'ASC' || mark === 'S24' || mark === '→F2') return 'asc';
  return 'lff';
}

function htmlMockTable(faseCfg, zonaLabel, modo) {
  const rows = mockRows(faseCfg, modo);
  const body = rows.map(r => {
    const chip = r.mark
      ? `<span class="chip-r ${chipClass(r.mark)}">${r.mark}</span>`
      : '';
    return `<tr class="${r.cls}">
      <td class="pos">${r.pos}</td>
      <td class="club">${r.club}${chip}</td>
      <td class="num">${r.pj}</td>
      <td class="num">${r.pg}</td>
      <td class="num"><strong>${r.pts}</strong></td>
    </tr>`;
  }).join('');
  const modoLabel = modo === 'categoria' ? 'por categoría' : 'por tira';
  const nota = modo === 'categoria'
    ? 'Mock ilustrativo: marcas LFF / playoff (clasificación por categoría).'
    : 'Mock ilustrativo por tira: F1 →F2 (1º–6º) / DESC (7º–8º); F2 ASC (1º–2º) / DESC (7º–8º).';
  return `
    <div class="mock-table-wrap">
      <table class="mock">
        <thead>
          <tr>
            <th>#</th>
            <th>${zonaLabel} · mock ${modoLabel}</th>
            <th class="num">PJ</th>
            <th class="num">PG</th>
            <th class="num">Pts</th>
          </tr>
        </thead>
        <tbody>${body}</tbody>
      </table>
    </div>
    <p class="mock-note">${nota}</p>`;
}

function mediaMixtoClub(e, mixScheme) {
  if (mixScheme === 'NC_OS') {
    if (e.region === 'NORTE' || e.region === 'CENTRO') return e.media_norte_centro;
    if (e.region === 'OESTE' || e.region === 'SUR') return e.media_oeste_sur;
  } else {
    if (e.region === 'NORTE' || e.region === 'OESTE') return e.media_norte_oeste;
    if (e.region === 'CENTRO' || e.region === 'SUR') return e.media_centro_sur;
  }
  return e.media_mixta;
}

function pairCercaLejos(nombre, dist) {
  if (dist == null) return '—';
  return `${nombre || '—'} <span class="num">(${fmtKm(dist)})</span>`;
}

function extremosMixto(e, mixScheme) {
  if (mixScheme === 'NC_OS') {
    return {
      cerca: pairCercaLejos(e.mas_corta_mixta_alt, e.dist_corta_mixta_alt),
      lejos: pairCercaLejos(e.mas_lejana_mixta_alt, e.dist_lejana_mixta_alt),
    };
  }
  return {
    cerca: pairCercaLejos(e.mas_corta_mixta, e.dist_corta_mixta),
    lejos: pairCercaLejos(e.mas_lejana_mixta, e.dist_lejana_mixta),
  };
}

function htmlClubsTable(dn, mixScheme) {
  const rows = (dn.equipos || []).map(e => {
    const color = COLORS[e.region] || '#64748b';
    const g = mixScheme === 'NC_OS' ? (e.grupo_mixto_alt || '—') : (e.grupo_mixto || '—');
    const st = e.status_2027 || '';
    let badge = '—';
    if (st === 'ASCIENDE') badge = '<span class="chip-r asc">ASC</span>';
    else if (st === 'DESCIENDE') badge = '<span class="chip-r desc">DESC</span>';
    else if (st === 'MANTIENE') badge = '<span class="chip-r keep">=</span>';
    const mix = extremosMixto(e, mixScheme);
    return `<tr>
      <td class="pos">${e.pos}</td>
      <td class="club">${e.equipo} ${badge}</td>
      <td class="region" style="color:${color}">${e.region}</td>
      <td>${g}</td>
      <td class="num">${fmtKm(e.media_regionalizado)}</td>
      <td>${pairCercaLejos(e.mas_corta_region, e.dist_corta_region)}</td>
      <td>${pairCercaLejos(e.mas_lejana_region, e.dist_lejana_region)}</td>
      <td class="num">${fmtKm(mediaMixtoClub(e, mixScheme))}</td>
      <td>${mix.cerca}</td>
      <td>${mix.lejos}</td>
      <td class="num">${fmtKm(e.media_sin_region)}</td>
      <td>${pairCercaLejos(e.mas_corta, e.dist_corta)}</td>
      <td>${pairCercaLejos(e.mas_lejana, e.dist_lejana)}</td>
    </tr>`;
  }).join('');
  return `
    <div class="mock-table-wrap" style="max-height:420px;overflow:auto">
      <table class="mock">
        <thead>
          <tr>
            <th>#</th><th>Equipo (proyección 2027)</th><th>Región</th>
            <th>Grupo mixto</th>
            <th class="num">Media región</th>
            <th>Más cerca · región</th>
            <th>Más lejos · región</th>
            <th class="num">Media grupo mixto</th>
            <th>Más cerca · mixto</th>
            <th>Más lejos · mixto</th>
            <th class="num">Media sin regionalizar</th>
            <th>Más cerca · sin reg.</th>
            <th>Más lejos · sin reg.</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>`;
}

function htmlBracketInter() {
  const of = [
    ['1A', '4B'], ['2A', '3B'], ['1B', '4A'], ['2B', '3A'],
    ['1C', '4D'], ['2C', '3D'], ['1D', '4C'], ['2D', '3C'],
  ];
  const ofHtml = of.map((p, i) => `
    <div class="bk-match">
      <div class="rnd">OF${i + 1}</div>
      <div class="side"><span class="seed">${p[0]}</span><span class="vs">vs</span><span class="seed">${p[1]}</span></div>
    </div>`).join('');
  const cf = [1, 2, 3, 4].map(i => `
    <div class="bk-match">
      <div class="rnd">CF${i}</div>
      <div class="side"><span class="seed">G-OF${i * 2 - 1}</span><span class="vs">vs</span><span class="seed">G-OF${i * 2}</span></div>
    </div>`).join('');
  return `
    <div class="nv-bracket-wrap">
      <h4>Playoffs desde octavos (por categoría) · mock</h4>
      <div class="bracket-tree">
        <div class="bracket-col">${ofHtml}</div>
        <div class="bracket-col">${cf}</div>
        <div class="bracket-col sf">
          <div class="bk-match"><div class="rnd">SF1</div><div class="side"><span class="seed">G-CF1</span><span class="vs">vs</span><span class="seed">G-CF2</span></div></div>
          <div class="bk-match"><div class="rnd">SF2</div><div class="side"><span class="seed">G-CF3</span><span class="vs">vs</span><span class="seed">G-CF4</span></div></div>
        </div>
        <div class="bracket-col fi">
          <div class="bk-match"><div class="rnd">Final</div><div class="side"><span class="seed">G-SF1</span><span class="vs">vs</span><span class="seed">G-SF2</span></div></div>
        </div>
      </div>
    </div>`;
}

function htmlBracketFF() {
  const regs = ['Norte', 'Oeste', 'Centro', 'Sur'];
  const semis = regs.map(r => `
    <div class="bk-region">
      <h5>${r}</h5>
      <div class="bk-match">
        <div class="rnd">Semis regionales</div>
        <div class="side"><span class="seed">1°</span><span class="vs">vs</span><span class="seed">4°</span></div>
        <div class="side"><span class="seed">2°</span><span class="vs">vs</span><span class="seed">3°</span></div>
      </div>
      <div class="bk-match" style="margin-top:8px">
        <div class="rnd">Final regional</div>
        <div class="side"><span class="seed">G-SF1</span><span class="vs">vs</span><span class="seed">G-SF2</span></div>
      </div>
    </div>`).join('');
  return `
    <div class="nv-bracket-wrap">
      <h4>Playoffs regionales + Final Four · mock</h4>
      <div class="bracket-ff" style="grid-template-columns:repeat(4,1fr)">${semis}</div>
      <div class="bk-match" style="margin-top:12px;max-width:420px">
        <div class="rnd">Final Four · campeones de región</div>
        <div class="side"><span class="seed">Norte</span><span class="vs">vs</span><span class="seed">Oeste</span></div>
        <div class="side"><span class="seed">Centro</span><span class="vs">vs</span><span class="seed">Sur</span></div>
        <div class="side" style="margin-top:6px;border-top:1px solid #e2e8f0;padding-top:6px">
          <span class="seed">Final</span><span class="vs">→</span><span class="seed">Campeón del nivel</span>
        </div>
      </div>
    </div>`;
}

function fmtKm(v) {
  return (v === null || v === undefined) ? '—' : Number(v).toFixed(1);
}

function dataNivel(id) {
  return DATA.niveles.find(n => n.id === id) || null;
}

function htmlDistStats(dn, mixScheme) {
  const s = dn.stats || {};
  const por = s.media_por_region || {};
  let html = `
    <div class="nv-medias">
      <div class="stat"><b>${fmtKm(por.NORTE)} km</b><span>media Norte</span></div>
      <div class="stat"><b>${fmtKm(por.OESTE)} km</b><span>media Oeste</span></div>
      <div class="stat"><b>${fmtKm(por.CENTRO)} km</b><span>media Centro</span></div>
      <div class="stat"><b>${fmtKm(por.SUR)} km</b><span>media Sur</span></div>
      <div class="stat"><b>${fmtKm(s.media_sin_region_nivel)} km</b><span>media sin regionalizar</span></div>
    </div>`;
  if (mixScheme === 'NO_CS') {
    html += `
    <div class="nv-medias">
      <div class="stat"><b>${fmtKm(s.media_norte_oeste_nivel)} km</b><span>mixta Norte–Oeste (${s.n_norte_oeste || 0})</span></div>
      <div class="stat"><b>${fmtKm(s.media_centro_sur_nivel)} km</b><span>mixta Centro–Sur (${s.n_centro_sur || 0})</span></div>
    </div>`;
  } else {
    html += `
    <div class="nv-medias">
      <div class="stat"><b>${fmtKm(s.media_norte_centro_nivel)} km</b><span>mixta Norte–Centro (${s.n_norte_centro || 0})</span></div>
      <div class="stat"><b>${fmtKm(s.media_oeste_sur_nivel)} km</b><span>mixta Oeste–Sur (${s.n_oeste_sur || 0})</span></div>
    </div>`;
  }
  return html;
}

function renderNvMap(equipos, mixScheme) {
  if (window._nvMap) {
    try { window._nvMap.remove(); } catch (e) {}
    window._nvMap = null;
  }
  const el = document.getElementById('nv-map');
  if (!el) return;
  const map = L.map(el, { scrollWheelZoom: false }).setView([-34.62, -58.45], 10);
  L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}', {
    maxZoom: 18,
    attribution: 'Tiles &copy; Esri'
  }).addTo(map);
  const layer = L.layerGroup().addTo(map);
  const bounds = [];
  for (const e of equipos) {
    if (e.lat == null || e.lon == null) continue;
    const color = COLORS[e.region] || '#64748b';
    const mk = L.circleMarker([e.lat, e.lon], {
      radius: 8, color: '#fff', weight: 2, fillColor: color, fillOpacity: 0.92
    }).addTo(layer);
    const g = mixScheme === 'NC_OS' ? (e.grupo_mixto_alt || '') : (e.grupo_mixto || '');
    const mix = extremosMixto(e, mixScheme);
    mk.bindPopup(
      `<strong>${e.equipo}</strong><br>${e.region}${g ? ' · ' + g : ''}<br>` +
      `<small>Región: media ${fmtKm(e.media_regionalizado)} · cerca ${pairCercaLejos(e.mas_corta_region, e.dist_corta_region)} · lejos ${pairCercaLejos(e.mas_lejana_region, e.dist_lejana_region)}<br>` +
      `Mixto: media ${fmtKm(mediaMixtoClub(e, mixScheme))} · cerca ${mix.cerca} · lejos ${mix.lejos}<br>` +
      `Sin reg.: media ${fmtKm(e.media_sin_region)} · cerca ${pairCercaLejos(e.mas_corta, e.dist_corta)} · lejos ${pairCercaLejos(e.mas_lejana, e.dist_lejana)}</small>`
    );
    bounds.push([e.lat, e.lon]);
  }
  if (bounds.length) map.fitBounds(bounds, { padding: [28, 28] });
  setTimeout(() => map.invalidateSize(), 120);
  window._nvMap = map;
}

function movInfoEquipo(nombre) {
  const mov = (STANDINGS && STANDINGS.movilidad) || {};
  if (mov[nombre]) return mov[nombre];
  const niveles = (NIVELES_2027 && NIVELES_2027.niveles) || {};
  for (const k of Object.keys(niveles)) {
    for (const e of (niveles[k].equipos || [])) {
      if (e.equipo === nombre) {
        return { status: e.status, nivel_2027: e.nivel_2027, detalle: e.detalle };
      }
    }
  }
  return null;
}
function htmlStandingsTable(faseKey, zonaKey) {
  const zonas = (STANDINGS.tablas && STANDINGS.tablas[faseKey]) || {};
  const filas = zonas[zonaKey] || [];
  const label = (STANDINGS.fase_labels && STANDINGS.fase_labels[faseKey]) || faseKey;
  const body = filas.map(f => {
    const eq = f.equipo || '';
    const info = movInfoEquipo(eq);
    const dest = info && info.nivel_2027 != null ? `N${info.nivel_2027}` : '—';
    return `<tr>
    <td class="pos">${f.pos ?? ''}</td>
    <td class="club">${eq}</td>
    <td class="num">${f.pj ?? '—'}</td>
    <td class="num">${f.g ?? '—'}</td>
    <td class="num">${f.p ?? '—'}</td>
    <td class="num">${f.pts_g ?? '—'}</td>
    <td class="num">${f.pts_pres ?? '—'}</td>
    <td class="num"><strong>${f.pts ?? '—'}</strong></td>
    <td class="num">${dest}</td>
  </tr>`;
  }).join('');
  return `
    <div class="st-meta">${label} · ${zonaKey} · ${filas.length} equipos${STANDINGS.fecha ? ' · act. ' + STANDINGS.fecha : ''}
      · tira U13+U15+U17+U21 (+U11 presentación)
    </div>
    <div class="mock-table-wrap" style="max-height:480px;overflow:auto">
      <table class="mock">
        <thead>
          <tr>
            <th>#</th><th>Equipo</th>
            <th class="num">PJ</th><th class="num">G</th><th class="num">P</th>
            <th class="num">Pts cat.</th><th class="num">Pres.</th><th class="num">Pts tira</th>
            <th class="num">2027</th>
          </tr>
        </thead>
        <tbody>${body || '<tr><td colspan="9">Sin filas</td></tr>'}</tbody>
      </table>
    </div>`;
}

function bindStandingsZoneTabs(containerId, tableId, faseKey, preferredZona) {
  const zonas = Object.keys((STANDINGS.tablas && STANDINGS.tablas[faseKey]) || {});
  const box = document.getElementById(containerId);
  const tableWrap = document.getElementById(tableId);
  if (!box || !tableWrap || !zonas.length) return;
  let zona = preferredZona && zonas.includes(preferredZona) ? preferredZona : zonas[0];
  const paint = () => {
    box.innerHTML = zonas.map(z =>
      `<button type="button" class="${z === zona ? 'active' : ''}" data-z="${z}">${z}</button>`
    ).join('');
    tableWrap.innerHTML = htmlStandingsTable(faseKey, zona);
    box.querySelectorAll('button').forEach(btn => {
      btn.onclick = () => { zona = btn.dataset.z; paint(); };
    });
  };
  paint();
}

function renderNivelFmt(idx, zonaIdx) {
  const n = NIVELES_FMT[idx];
  const faseActiva = window.__nvFase || 1;
  const cupoModo = window.__nvCupo || 'categoria';
  const faseCfg = faseActiva === 1 ? n.fase1 : n.fase2;
  const zonasActivas = (faseActiva === 1 && n.zonasF1) ? n.zonasF1 : n.zonas;
  const zi = Math.min(zonaIdx == null ? 0 : zonaIdx, zonasActivas.length - 1);
  const zona = zonasActivas[zi];

  const kpis = n.kpis.map(([a, b]) => `<div class="nv-kpi"><b>${a}</b><span>${b}</span></div>`).join('');
  const flow = n.flow.map(([cls, t, d]) => `<div class="step ${cls}"><b>${t}</b>${d}</div>`).join('');
  const f1li = n.fase1.bullets.map(x => `<li>${x}</li>`).join('');
  const f2li = n.fase2.bullets.map(x => `<li>${x}</li>`).join('');
  const zoneTabs = zonasActivas.map((z, i) =>
    `<button type="button" class="${i === zi ? 'active' : ''}" data-z="${i}">${z}</button>`
  ).join('');
  const bracket = n.bracket === 'inter' ? htmlBracketInter() : htmlBracketFF();
  const poExtra = (faseActiva === 2 && faseCfg.poNote)
    ? `<p class="mock-note" style="margin-top:8px">Clasifica además el mejor 6.º entre zonas: ${faseCfg.poNote}</p>`
    : '';

  document.getElementById('nv-content').innerHTML = `
    <div class="nv-panel active">
      <div class="nv-hero">
        <div>
          <h3>${n.titulo}</h3>
          <p class="sub">${n.sub}</p>
        </div>
      </div>
      <div class="nv-kpis">${kpis}</div>
      <div class="nv-flow">${flow}</div>
      <div class="nv-phases">
        <div class="nv-phase">
          <h4><span class="badge-fase">Fase 1</span> ${n.fase1.title}</h4>
          <ul>${f1li}</ul>
        </div>
        <div class="nv-phase">
          <h4><span class="badge-fase f2">Fase 2</span> ${n.fase2.title}</h4>
          <ul>${f2li}</ul>
        </div>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:16px 0 10px">
        <strong style="font-size:13px">Esquema de cupos (mock por zona)</strong>
        <button type="button" class="chip ${faseActiva === 1 ? 'active' : ''}" id="nv-f1">Fase 1</button>
        <button type="button" class="chip ${faseActiva === 2 ? 'active' : ''}" id="nv-f2">Fase 2</button>
        <span style="width:1px;height:18px;background:#cbd5e1;margin:0 4px"></span>
        <button type="button" class="chip ${cupoModo === 'categoria' ? 'active' : ''}" id="nv-cupo-cat">Por categoría (LFF / PO)</button>
        <button type="button" class="chip ${cupoModo === 'tira' ? 'active' : ''}" id="nv-cupo-tira">Por tira (ASC / DESC)</button>
      </div>
      <div class="nv-zone-tabs" id="nv-zones">${zoneTabs}</div>
      ${htmlMockTable(faseCfg, zona, cupoModo)}
      ${poExtra}
      ${bracket}
    </div>`;

  document.getElementById('nv-f1').onclick = () => { window.__nvFase = 1; renderNivelFmt(idx, 0); };
  document.getElementById('nv-f2').onclick = () => { window.__nvFase = 2; renderNivelFmt(idx, 0); };
  document.getElementById('nv-cupo-cat').onclick = () => { window.__nvCupo = 'categoria'; renderNivelFmt(idx, zi); };
  document.getElementById('nv-cupo-tira').onclick = () => { window.__nvCupo = 'tira'; renderNivelFmt(idx, zi); };
  document.querySelectorAll('#nv-zones button').forEach(btn => {
    btn.onclick = () => renderNivelFmt(idx, parseInt(btn.dataset.z, 10));
  });
}

function renderFuturoMap(nivelId) {
  const mixScheme = window.__futuroMix || 'NO_CS';
  const dn = dataNivel(nivelId);
  const wrap = document.getElementById('futuro-map-content');
  if (!wrap) return;
  if (!dn) {
    wrap.innerHTML = '<p class="st-meta">Sin datos de mapa para este nivel.</p>';
    return;
  }
  wrap.innerHTML = `
    <div class="nv-map-block">
      <h4>Mapa de equipos · ${dn.nombre}</h4>
      <div class="legend" style="margin-bottom:10px">
        <span><i class="dot" style="background:${COLORS.CENTRO}"></i>Centro</span>
        <span><i class="dot" style="background:${COLORS.NORTE}"></i>Norte</span>
        <span><i class="dot" style="background:${COLORS.SUR}"></i>Sur</span>
        <span><i class="dot" style="background:${COLORS.OESTE}"></i>Oeste</span>
      </div>
      <div class="nv-mix-toggle">
        <strong>Media mixta:</strong>
        <button type="button" class="chip ${mixScheme === 'NO_CS' ? 'active' : ''}" id="futuro-mix-nocs">Norte–Oeste | Centro–Sur</button>
        <button type="button" class="chip ${mixScheme === 'NC_OS' ? 'active' : ''}" id="futuro-mix-ncos">Norte–Centro | Oeste–Sur</button>
      </div>
      ${htmlDistStats(dn, mixScheme)}
      <div id="nv-map"></div>
      <h4 style="margin-top:16px">Proyección de distancias</h4>
      ${htmlClubsTable(dn, mixScheme)}
    </div>`;
  const mixA = document.getElementById('futuro-mix-nocs');
  const mixB = document.getElementById('futuro-mix-ncos');
  if (mixA) mixA.onclick = () => { window.__futuroMix = 'NO_CS'; renderFuturoMap(nivelId); };
  if (mixB) mixB.onclick = () => { window.__futuroMix = 'NC_OS'; renderFuturoMap(nivelId); };
  renderNvMap(dn.equipos || [], mixScheme);
}

(function initFuturoMaps() {
  const tabs = document.getElementById('futuro-map-tabs');
  if (!tabs || !DATA.niveles || !DATA.niveles.length) return;
  let nivelId = DATA.niveles[0].id;
  const paint = () => {
    tabs.innerHTML = DATA.niveles.map(n =>
      `<button type="button" class="${n.id === nivelId ? 'active' : ''}" data-n="${n.id}">${n.nombre || ('Nivel ' + n.id)}</button>`
    ).join('');
    tabs.querySelectorAll('button').forEach(btn => {
      btn.onclick = () => { nivelId = parseInt(btn.dataset.n, 10); paint(); };
    });
    renderFuturoMap(nivelId);
  };
  paint();
})();

(function initStandingsGlobal() {
  const fechaEl = document.getElementById('st-fecha');
  if (fechaEl) fechaEl.textContent = STANDINGS.fecha || '—';
  const tabs = document.getElementById('st-fase-tabs');
  if (!tabs) return;
  const fases = Object.keys(STANDINGS.tablas || {});
  // Preferir GES Nivel 1 (destino 2027 más consultado); si no, la primera fase.
  let fase = fases.includes('NIVEL_1') ? 'NIVEL_1' : fases[0];
  const paint = () => {
    tabs.innerHTML = fases.map(f => {
      const lab = (STANDINGS.fase_labels && STANDINGS.fase_labels[f]) || f;
      return `<button type="button" class="${f === fase ? 'active' : ''}" data-f="${f}">${lab}</button>`;
    }).join('');
    tabs.querySelectorAll('button').forEach(btn => {
      btn.onclick = () => { fase = btn.dataset.f; paint(); };
    });
    const zonas = Object.keys((STANDINGS.tablas && STANDINGS.tablas[fase]) || {});
    const prefZona = zonas.find(z => (z || '').toUpperCase().startsWith('CENTRO')) || null;
    bindStandingsZoneTabs('st-zona-tabs', 'st-tabla-wrap', fase, prefZona);
  };
  if (fases.length) paint();
})();

function origenRank(nivel2026) {
  const o = (nivel2026 || '').toUpperCase();
  if (o.includes('INTERCONFERENCIA_A') || o === 'INTER A') return 0;
  if (o.includes('INTERCONFERENCIA_B') || o === 'INTER B') return 1;
  if (o.includes('NIVEL_1')) return 2;
  if (o.includes('NIVEL_2')) return 3;
  if (o.includes('NIVEL_3')) return 4;
  return 9;
}

function renderMovN2027(nivelId) {
  const bloque = ((NIVELES_2027 || {}).niveles || {})[String(nivelId)] || {};
  const regOrder = { NORTE: 0, CENTRO: 1, OESTE: 2, SUR: 3 };
  const eqs = (bloque.equipos || []).slice().sort((a, b) => {
    const ra = regOrder[a.region] != null ? regOrder[a.region] : 99;
    const rb = regOrder[b.region] != null ? regOrder[b.region] : 99;
    if (ra !== rb) return ra - rb;
    const oa = origenRank(a.nivel_2026);
    const ob = origenRank(b.nivel_2026);
    if (oa !== ob) return oa - ob;
    const pa = Number(a.puntos) || 0;
    const pb = Number(b.puntos) || 0;
    if (pb !== pa) return pb - pa;
    return (a.pos_2026 || 99) - (b.pos_2026 || 99);
  });
  const wrap = document.getElementById('mov-n2027-lista');
  if (!wrap) return;
  const body = eqs.map(e => {
    return `<tr>
      <td class="club">${e.equipo || ''}</td>
      <td>${e.region || '—'}</td>
      <td>${(e.nivel_2026 || '').replace(/_/g, ' ')}</td>
      <td>${e.zona_2026 || '—'}</td>
      <td class="num">${e.pos_2026 ?? '—'}</td>
      <td class="num">${e.puntos ?? '—'}</td>
    </tr>`;
  }).join('');
  wrap.innerHTML = `
    <p class="st-meta" style="margin:0 0 8px">${bloque.nombre || ('Nivel ' + nivelId)} · ${eqs.length} equipos</p>
    <div class="mock-table-wrap" style="max-height:480px;overflow:auto">
      <table class="mock">
        <thead><tr>
          <th>Equipo</th><th>Región</th><th>Origen 2026</th><th>Zona 2026</th>
          <th class="num">Pos</th><th class="num">Pts</th>
        </tr></thead>
        <tbody>${body || '<tr><td colspan="6">Sin datos</td></tr>'}</tbody>
      </table>
    </div>`;
}
(function initVisionRegiones() {
  const el = document.getElementById('vision-regiones');
  if (!el || !NIVELES_2027) return;
  const por = NIVELES_2027.por_region || {};
  const regs = ['NORTE', 'OESTE', 'CENTRO', 'SUR'];
  const labels = { NORTE: 'Norte', OESTE: 'Oeste', CENTRO: 'Centro', SUR: 'Sur' };
  const totals = {};
  let grand = 0;
  for (const r of regs) {
    let t = 0;
    for (const n of Object.keys(por)) t += Number((por[n] && por[n][r]) || 0);
    totals[r] = t;
    grand += t;
  }
  el.innerHTML = regs.map(r =>
    `<div class="stat"><b>${totals[r]}</b><span>${labels[r]}</span></div>`
  ).join('') + `<div class="stat"><b>${grand}</b><span>Total</span></div>`;
})();

(function initMovilidad() {
  if (!document.getElementById('movilidad')) return;
  const fechaEl = document.getElementById('mov-fecha');
  if (fechaEl) fechaEl.textContent = (NIVELES_2027 && NIVELES_2027.fecha_standings) || (STANDINGS && STANDINGS.fecha) || '—';

  const cupos = document.getElementById('mov-cupos');
  if (cupos && NIVELES_2027) {
    const c = NIVELES_2027.cupos || {};
    cupos.innerHTML = [1,2,3,4,5,6].map(n => {
      const v = c[String(n)] != null ? c[String(n)] : '—';
      return `<div class="stat"><b>${v}</b><span>Nivel ${n}</span></div>`;
    }).join('');
  }

  let n2027 = '1';
  const tabsN = document.getElementById('mov-n2027-tabs');
  if (tabsN) {
    const paint = () => {
      tabsN.innerHTML = [1,2,3,4,5,6].map(n =>
        `<button type="button" class="${String(n) === n2027 ? 'active' : ''}" data-n="${n}">Nivel ${n}</button>`
      ).join('');
      tabsN.querySelectorAll('button').forEach(btn => {
        btn.onclick = () => { n2027 = btn.dataset.n; paint(); };
      });
      renderMovN2027(n2027);
    };
    paint();
  }
})();

function nacMiles(n) {
  return String(n).replace(/\\B(?=(\\d{3})+(?!\\d))/g, ".");
}
function nacFold(s) {
  return (s || "").normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase();
}
function nacCelda(n, fuerte) {
  if (!fuerte && !n) return "";
  return nacMiles(n);
}
function renderNacimientos() {
  const data = NACIMIENTOS || {};
  const years = data.years || [];
  const teams = data.teams || [];
  const unique = data.unique || [];
  const suma = data.suma || [];
  const fechaEl = document.getElementById("nac-fecha");
  if (fechaEl) fechaEl.textContent = (data.fecha || "").slice(0, 10) || "—";
  const stats = document.getElementById("nac-stats");
  if (stats) {
    stats.innerHTML = [
      [nacMiles(data.n_jugadores || 0), "Jugadores únicos 2006-2019"],
      [nacMiles(data.n_equipos || 0), "Equipos"],
      [nacMiles(data.n_multi || 0), "En más de un equipo"],
    ].map(([a, b]) => `<div class="stat"><b>${a}</b><span>${b}</span></div>`).join("");
  }
  const q = nacFold((document.getElementById("nac-q") || {}).value || "");
  const visibles = q ? teams.filter(t => nacFold(t[0]).includes(q)) : teams;
  const nota = document.getElementById("nac-nota");
  if (nota) {
    nota.textContent = q
      ? visibles.length + " equipos. La suma puede contar dos veces a quien jugó en dos de esos equipos."
      : "Total únicos: un jugador en dos equipos figura en ambos y una sola vez en el total. " +
        nacMiles(data.n_fuera || 0) + " jugadores de estas categorías nacieron fuera de 2006-2019.";
  }
  const head = ["Equipo", ...years.map(String), "Total"].map((h, i) =>
    `<th class="${i ? "num" : ""}">${h}</th>`
  ).join("");
  const filas = visibles.map(t => {
    const counts = t[1] || [];
    const total = counts.reduce((a, b) => a + b, 0);
    const celdas = counts.map(n => `<td class="num">${nacCelda(n, false)}</td>`).join("");
    return `<tr><td class="club">${t[0]}</td>${celdas}<td class="num"><strong>${nacMiles(total)}</strong></td></tr>`;
  });
  if (!q) {
    const sumaTotal = suma.reduce((a, b) => a + b, 0);
    filas.push(`<tr class="total"><td>Suma de equipos</td>${suma.map(n => `<td class="num">${nacMiles(n)}</td>`).join("")}<td class="num">${nacMiles(sumaTotal)}</td></tr>`);
    filas.push(`<tr class="total"><td>Total únicos</td>${unique.map(n => `<td class="num">${nacMiles(n)}</td>`).join("")}<td class="num">${nacMiles(data.n_jugadores || 0)}</td></tr>`);
  } else if (visibles.length) {
    const sumaVis = years.map((_, i) => visibles.reduce((a, t) => a + ((t[1] || [])[i] || 0), 0));
    const sumaTotal = sumaVis.reduce((a, b) => a + b, 0);
    filas.push(`<tr class="total"><td>Suma de equipos visibles</td>${sumaVis.map(n => `<td class="num">${nacMiles(n)}</td>`).join("")}<td class="num">${nacMiles(sumaTotal)}</td></tr>`);
  }
  const wrap = document.getElementById("nac-tabla");
  if (!wrap) return;
  wrap.innerHTML = `
    <div class="mock-table-wrap nac-wrap" style="max-height:520px;overflow:auto">
      <table class="mock">
        <thead><tr>${head}</tr></thead>
        <tbody>${filas.join("") || '<tr><td colspan="16">Ningún equipo coincide.</td></tr>'}</tbody>
      </table>
    </div>`;
}
(function initNacimientos() {
  const input = document.getElementById("nac-q");
  if (!input || !NACIMIENTOS) return;
  input.addEventListener("input", renderNacimientos);
  renderNacimientos();
})();

function cumPct(v) {
  if (v == null || v === "") return "—";
  return Number(v).toFixed(1).replace(/\\.0$/, "") + "%";
}
function cumNum(v) {
  if (v == null || v === "") return "—";
  return String(v).replace(".", ",");
}
function cumClsProm(v, cat) {
  if (v == null || v === "") return "";
  const n = Number(v);
  if (cat === "U15") return n >= 10 ? "ok" : "bad";
  if (cat === "U17") return n >= 8 ? "ok" : "bad";
  if (cat === "U21") return n >= 5 ? "ok" : "bad";
  // U9/U11/U13 cupo 12; techo 15
  if (n < 12) return "bad";
  if (n <= 15) return "ok";
  return "mid";
}
function renderCumplimiento() {
  const data = CUMPLIMIENTO || {};
  const cats = data.cats || [];
  const totales = data.totales || {};
  const fechaEl = document.getElementById("cum-fecha");
  if (fechaEl) fechaEl.textContent = data.fecha || "—";
  const stats = document.getElementById("cum-stats");
  if (stats) {
    stats.innerHTML = cats.map(c => {
      const t = totales[c] || {};
      return `<div class="stat"><b>${cumNum(t.prom_acta)}</b><span>${c} · prom. en acta</span></div>`;
    }).join("");
  }
  const nota = document.getElementById("cum-nota");
  if (nota) {
    nota.textContent = (data.n_evaluaciones || 0).toLocaleString("es-AR") +
      " equipo-partidos. U9/U11/U13: completar ≥12 y hasta 15 (todos juegan un cuarto). " +
      "U15: completar con ≥10 de la categoría en acta.";
  }
  const nivelesMat = (data.niveles || []).filter(n => n !== "Otro");
  const head = ["Nivel", ...cats].map((h, i) =>
    `<th class="${i ? "num" : ""}">${h}</th>`
  ).join("");

  // Matriz promedio en acta (comparación entre niveles)
  const filasProm = nivelesMat.map(niv => {
    const celdas = cats.map(c => {
      const f = (data.tablas[c] || []).find(x => x.nivel === niv);
      const prom = f ? f.prom_acta : null;
      return `<td class="num ${cumClsProm(prom, c)}">${cumNum(prom)}</td>`;
    }).join("");
    const strong = niv === "TOTAL" ? " class='total'" : "";
    return `<tr${strong}><td>${niv}</td>${celdas}</tr>`;
  }).join("");
  const matrizProm = document.getElementById("cum-matriz-prom");
  if (matrizProm) {
    matrizProm.innerHTML = `
      <div class="mock-table-wrap" style="overflow:auto">
        <table class="mock cum-table">
          <thead><tr>${head}</tr></thead>
          <tbody>${filasProm}</tbody>
        </table>
      </div>`;
  }

  // Matriz % no completa
  const filasMat = nivelesMat.map(niv => {
    const celdas = cats.map(c => {
      const f = (data.tablas[c] || []).find(x => x.nivel === niv);
      const pct = f ? f.pct : null;
      const cls = pct == null ? "" : (pct >= 50 ? "bad" : pct >= 25 ? "mid" : "ok");
      return `<td class="num ${cls}">${cumPct(pct)}</td>`;
    }).join("");
    const strong = niv === "TOTAL" ? " class='total'" : "";
    return `<tr${strong}><td>${niv}</td>${celdas}</tr>`;
  }).join("");
  const matriz = document.getElementById("cum-matriz");
  if (matriz) {
    matriz.innerHTML = `
      <div class="mock-table-wrap" style="overflow:auto">
        <table class="mock cum-table">
          <thead><tr>${head}</tr></thead>
          <tbody>${filasMat}</tbody>
        </table>
      </div>`;
  }
}
(function initCumplimiento() {
  if (!CUMPLIMIENTO || !document.getElementById("cumplimiento")) return;
  renderCumplimiento();
})();

function u21FmtMin(prom, n) {
  if (prom == null || prom === "") return "—";
  const p = Number(prom).toLocaleString("es-AR", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
  if (n == null || n === "" || Number(n) <= 0) return p;
  return `${p} (${Number(n).toLocaleString("es-AR")})`;
}
function renderU21(nivelActivo) {
  const u21 = (CUMPLIMIENTO && CUMPLIMIENTO.u21) || {};
  const anios = (u21.anios || [2005, 2006, 2007, 2008]).map(String);
  const niveles = u21.niveles || [];
  const equipos = u21.equipos || [];
  const fechaEl = document.getElementById("u21-fecha");
  if (fechaEl) fechaEl.textContent = (CUMPLIMIENTO && CUMPLIMIENTO.fecha) || "—";

  const tabs = document.getElementById("u21-nivel-tabs");
  if (tabs) {
    const opts = [["TODOS", "Todos"]].concat(niveles.map(n => [n, n]));
    tabs.innerHTML = opts.map(([val, lab]) => {
      const nEq = val === "TODOS"
        ? equipos.length
        : equipos.filter(e => e.nivel === val).length;
      return `<button type="button" class="${val === nivelActivo ? "active" : ""}" data-nivel="${val}">${lab} (${nEq})</button>`;
    }).join("");
    tabs.querySelectorAll("button").forEach(b => {
      b.onclick = () => renderU21(b.getAttribute("data-nivel"));
    });
  }

  const filtrados = nivelActivo === "TODOS"
    ? equipos.slice()
    : equipos.filter(e => e.nivel === nivelActivo);

  // Promedio ponderado por apariciones; (n) = jugadores únicos del filtro.
  const tot = {};
  for (const y of anios) {
    let suma = 0, apar = 0, jug = 0;
    for (const e of filtrados) {
      const d = (e.min_por_anio || {})[y];
      if (!d || d.prom == null) continue;
      const na = Number(d.n_apariciones != null ? d.n_apariciones : d.n) || 0;
      const nj = Number(d.n) || 0;
      if (na > 0) {
        suma += Number(d.prom) * na;
        apar += na;
      }
      jug += nj;
    }
    tot[y] = { prom: apar ? suma / apar : null, n: jug };
  }

  const nota = document.getElementById("u21-nota");
  if (nota) {
    nota.textContent = filtrados.length.toLocaleString("es-AR") +
      " equipos" + (nivelActivo === "TODOS" ? " · todos los niveles" : " · " + nivelActivo) +
      ". Formato: minutos promedio (jugadores únicos con ese año de nacimiento).";
  }

  const head = ["Equipo", "Nivel", ...anios.map(y => y + (y === "2007" || y === "2008" ? " · U19" : "")), "PJ"];
  const body = filtrados.map(e => {
    const cells = anios.map(y => {
      const d = (e.min_por_anio || {})[y];
      return `<td class="num">${u21FmtMin(d && d.prom, d && d.n)}</td>`;
    }).join("");
    return `<tr>
      <td class="club">${e.equipo || ""}</td>
      <td>${e.nivel || "—"}</td>
      ${cells}
      <td class="num">${e.partidos || 0}</td>
    </tr>`;
  }).join("");
  const totCells = anios.map(y => {
    const t = tot[y] || {};
    return `<td class="num">${u21FmtMin(t.prom, t.n)}</td>`;
  }).join("");
  const wrap = document.getElementById("u21-tabla");
  if (!wrap) return;
  wrap.innerHTML = `
    <div class="mock-table-wrap" style="max-height:560px;overflow:auto">
      <table class="mock cum-table">
        <thead><tr>${head.map((h,i) => `<th${i>=2?" class='num'":""}>${h}</th>`).join("")}</tr></thead>
        <tbody>
          ${body || '<tr><td colspan="7">Sin datos</td></tr>'}
          <tr class="total">
            <td><strong>TOTAL</strong></td>
            <td>${nivelActivo === "TODOS" ? "Todos" : nivelActivo}</td>
            ${totCells}
            <td class="num">${filtrados.reduce((a,e)=>a+(e.partidos||0),0)}</td>
          </tr>
        </tbody>
      </table>
    </div>`;
}
(function initU21() {
  if (!CUMPLIMIENTO || !document.getElementById("u21")) return;
  renderU21("TODOS");
})();

(function initNiveles() {
  const tabs = document.getElementById('nv-tabs');
  window.__nvFase = 1;
  window.__nvMix = 'NO_CS';
  NIVELES_FMT.forEach((n, i) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.setAttribute('role', 'tab');
    b.innerHTML = `${n.tab}<small>${n.tabSub}</small>`;
    b.addEventListener('click', () => {
      tabs.querySelectorAll('button').forEach(x => x.classList.remove('active'));
      b.classList.add('active');
      window.__nvFase = 1;
      history.replaceState(null, null, `#nivel-${n.id}`);
      renderNivelFmt(i, 0);
    });
    tabs.appendChild(b);
  });
  let start = 0;
  const h = window.location.hash;
  if (h && h.startsWith('#nivel-')) {
    const nid = parseInt(h.replace('#nivel-', ''), 10);
    const found = NIVELES_FMT.findIndex(x => x.id === nid);
    if (found >= 0) start = found;
  }
  tabs.children[start].classList.add('active');
  renderNivelFmt(start, 0);
})();

</script>
  </div><!-- #site -->
<script>
(function initGate() {
  const EXPECTED = "__AUTH_SHA256__";
  const KEY = "__AUTH_STORAGE_KEY__";
  const gate = document.getElementById("gate");
  const site = document.getElementById("site");
  const err = document.getElementById("gate-err");
  const input = document.getElementById("gate-pw");
  const btn = document.getElementById("gate-btn");

  async function sha256Hex(text) {
    const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
    return Array.from(new Uint8Array(buf)).map(b => b.toString(16).padStart(2, "0")).join("");
  }

  function unlock() {
    document.body.classList.remove("is-locked");
    if (gate) gate.hidden = true;
    if (site) site.style.display = "";
    try { sessionStorage.setItem(KEY, EXPECTED); } catch (e) {}
    // Leaflet / layout tras mostrar el contenido
    setTimeout(() => {
      try {
        if (window._nvMap) window._nvMap.invalidateSize();
        window.dispatchEvent(new Event("resize"));
      } catch (e) {}
    }, 80);
  }

  async function tryUnlock(pass) {
    err.textContent = "";
    const dig = await sha256Hex(pass || "");
    if (dig !== EXPECTED) {
      err.textContent = "Contraseña incorrecta.";
      return false;
    }
    unlock();
    return true;
  }

  try {
    if (sessionStorage.getItem(KEY) === EXPECTED) {
      unlock();
      return;
    }
  } catch (e) {}

  btn.addEventListener("click", () => tryUnlock(input.value));
  input.addEventListener("keydown", e => {
    if (e.key === "Enter") tryUnlock(input.value);
  });
})();
</script>
</body>
</html>
"""


def main() -> int:
    ap = argparse.ArgumentParser(description="Genera landing Formativas 2027")
    ap.add_argument("--recalcular", action="store_true", help="Recalcula payload de viajes")
    ap.add_argument("--output", type=Path, default=OUT_HTML)
    ap.add_argument(
        "--password",
        default="",
        help="Contraseña de acceso (default: PROPUESTA_PASSWORD / BUSCADOR_PASSWORD / FeBAMBA2026)",
    )
    args = ap.parse_args()
    password = (
        args.password
        or os.environ.get("PROPUESTA_PASSWORD")
        or os.environ.get("BUSCADOR_PASSWORD")
        or DEFAULT_PROPUESTA_PASSWORD
    )
    payload = _cargar_payload(recalcular=args.recalcular)
    path = generar(payload, args.output, password=password)
    print(f"Landing: {path}")
    print(f"Equipos en payload: {payload.get('total_equipos')}")
    print("Acceso: protegido por contraseña (independiente del buscador)")
    for n in payload["niveles"]:
        print(f"  {n['nombre']}: {n['n_equipos']} equipos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

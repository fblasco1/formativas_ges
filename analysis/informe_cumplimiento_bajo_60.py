# -*- coding: utf-8 -*-
"""
Informe: equipos que completan plantilla en < 60% de sus equipo-partidos,
por categoría (Segunda fase Formativas).

  python analysis/informe_cumplimiento_bajo_60.py --progress
  python analysis/informe_cumplimiento_bajo_60.py --umbral 60 --publicar-docs
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analysis.cumplimiento_plantillas_formativas import (  # noqa: E402
    CATS_DATA,
    NIVELES_EXCLUIDOS,
    PARTIDOS,
    cargar_boxes,
    cargar_pbp,
    eval_equipo,
    jugadores_activos,
    nivel_de_fase,
)
from ingest.febamba.standings_2026 import _elegir_nombre, clave_equipo  # noqa: E402

FICHAS = ROOT / "outputs" / "buscador" / "jugadores_ficha.json"
NIVELES_2027 = ROOT / "data" / "niveles_2027.json"
OUT_DIR = ROOT / "outputs" / "cumplimiento"
OUT_JSON = OUT_DIR / "informe_bajo_60.json"
OUT_HTML = OUT_DIR / "informe_bajo_60.html"
DOCS_HTML = ROOT / "docs" / "informe_cumplimiento_bajo_60.html"


def _nivel_2027() -> Dict[str, dict]:
    if not NIVELES_2027.exists():
        return {}
    raw = json.loads(NIVELES_2027.read_text(encoding="utf-8"))
    return raw.get("status_por_clave") or {}


def analizar(*, umbral: float = 60.0, sin_pbp: bool = True, workers: int = 8, progress: bool = False) -> dict:
    partidos = json.loads(PARTIDOS.read_text(encoding="utf-8"))
    fichas = json.loads(FICHAS.read_text(encoding="utf-8"))
    boxes = cargar_boxes()

    partidos = [
        p
        for p in partidos
        if nivel_de_fase(p.get("fase") or "") not in NIVELES_EXCLUIDOS
        and (p.get("categoria") or "") in CATS_DATA
    ]

    tokens_pbp = [p["id_partido"] for p in partidos if p.get("categoria") in {"U9", "U11", "U13", "U15"}]
    pbp_map = cargar_pbp(sin_pbp, tokens_pbp, workers, progress)

    # (clave, cat) -> counters
    acc: Dict[Tuple[str, str], dict] = {}
    nombres: Dict[str, set] = defaultdict(set)

    for p in partidos:
        cat = p.get("categoria") or ""
        nivel = nivel_de_fase(p.get("fase") or "")
        box = boxes.get(p["id_partido"])
        if not box or not box.get("ok"):
            continue
        equipos = box.get("equipos") or []
        lados = [
            (p.get("local") or "", equipos[0] if len(equipos) > 0 else None),
            (p.get("visitante") or "", equipos[1] if len(equipos) > 1 else None),
        ]
        pbp = pbp_map.get(p["id_partido"])
        for nombre_fix, eq in lados:
            if not eq:
                continue
            raw = (eq.get("nombre") or nombre_fix or "").strip()
            if not raw:
                continue
            clave = clave_equipo(raw)
            nombres[clave].add(raw)
            key = (clave, cat)
            st = acc.setdefault(
                key,
                {
                    "clave": clave,
                    "categoria": cat,
                    "pj": 0,
                    "completa": 0,
                    "niveles": Counter(),
                },
            )
            activos = jugadores_activos(eq)
            ev = eval_equipo(cat=cat, jugadores=activos, fichas=fichas, pbp=pbp)
            st["pj"] += 1
            if ev.get("completa"):
                st["completa"] += 1
            st["niveles"][nivel] += 1

    mov = _nivel_2027()
    filas: List[dict] = []
    for (clave, cat), st in acc.items():
        pj = int(st["pj"])
        if pj <= 0:
            continue
        completa = int(st["completa"])
        pct = round(100.0 * completa / pj, 1)
        niveles: Counter = st["niveles"]
        nivel_dom = niveles.most_common(1)[0][0] if niveles else "—"
        info = mov.get(clave) or {}
        filas.append(
            {
                "clave": clave,
                "equipo": _elegir_nombre(nombres.get(clave) or {clave}, clave),
                "categoria": cat,
                "pj": pj,
                "completa": completa,
                "no_completa": pj - completa,
                "pct_completa": pct,
                "nivel_fase_dom": nivel_dom,
                "nivel_2027": info.get("nivel_2027"),
                "region_2027": info.get("region"),
            }
        )

    bajo = [f for f in filas if f["pct_completa"] < umbral]
    bajo.sort(key=lambda f: (f["categoria"], f["pct_completa"], -f["pj"], f["equipo"]))

    por_cat = {c: [f for f in bajo if f["categoria"] == c] for c in CATS_DATA}
    resumen = {
        c: {
            "n_equipos": len(por_cat[c]),
            "pj_total": sum(f["pj"] for f in por_cat[c]),
            "pct_media": round(
                sum(f["pct_completa"] for f in por_cat[c]) / max(1, len(por_cat[c])), 1
            )
            if por_cat[c]
            else None,
        }
        for c in CATS_DATA
    }

    return {
        "fecha": date.today().strftime("%d/%m/%Y"),
        "umbral": umbral,
        "alcance": "Segunda fase (Inter A/B y Niveles 1–3)",
        "criterio": (
            "pct_completa = 100 × equipo-partidos con plantilla completa / PJ. "
            "Completa: U9/U11/U13 ≥12 cat+anterior (≥6 de la cat); U15 ≥10 de la cat; "
            "U17 ≥8 cat+anterior; U21 ≥5 con min>0."
        ),
        "n_filas": len(bajo),
        "n_evaluadas": len(filas),
        "resumen": resumen,
        "por_categoria": por_cat,
        "filas": bajo,
    }


def render_html(payload: dict) -> str:
    umbral = payload["umbral"]
    bloques = []
    for cat in CATS_DATA:
        rows = payload["por_categoria"].get(cat) or []
        if not rows:
            bloques.append(f"<h2>{cat}</h2><p class='ok'>Ningún equipo bajo {umbral:.0f}%.</p>")
            continue
        body = "".join(
            f"<tr>"
            f"<td>{e['equipo']}</td>"
            f"<td class='num'>{e['pj']}</td>"
            f"<td class='num'>{e['completa']}</td>"
            f"<td class='num'>{e['no_completa']}</td>"
            f"<td class='num bad'>{e['pct_completa']:.1f}%</td>"
            f"<td>{e['nivel_fase_dom']}</td>"
            f"<td class='num'>{e['nivel_2027'] if e['nivel_2027'] is not None else '—'}</td>"
            f"<td>{e.get('region_2027') or '—'}</td>"
            f"</tr>"
            for e in rows
        )
        bloques.append(
            f"""
  <h2>{cat} · {len(rows)} equipos &lt; {umbral:.0f}%</h2>
  <table>
    <thead><tr>
      <th>Equipo</th><th>PJ</th><th>Completa</th><th>No completa</th>
      <th>% completa</th><th>Fase 2026 (dom.)</th><th>N 2027</th><th>Región 2027</th>
    </tr></thead>
    <tbody>{body}</tbody>
  </table>"""
        )

    resumen_rows = "".join(
        f"<tr><td>{c}</td><td class='num'>{payload['resumen'][c]['n_equipos']}</td>"
        f"<td class='num'>{payload['resumen'][c]['pj_total']}</td>"
        f"<td class='num'>{payload['resumen'][c]['pct_media'] if payload['resumen'][c]['pct_media'] is not None else '—'}</td></tr>"
        for c in CATS_DATA
    )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Equipos &lt; {umbral:.0f}% plantilla completa · Formativas</title>
  <style>
    :root {{ --bg:#eef2f7; --paper:#fff; --ink:#0f172a; --muted:#64748b; --line:#e2e8f0; --bad:#991b1b; --ok:#166534; }}
    body {{ margin:0; font:15px/1.45 "Segoe UI",system-ui,sans-serif; background:var(--bg); color:var(--ink); }}
    .wrap {{ max-width:1100px; margin:0 auto; padding:28px 20px 48px; }}
    h1 {{ font-size:1.55rem; margin:0 0 8px; }}
    h2 {{ font-size:1.15rem; margin:28px 0 10px; }}
    .meta {{ color:var(--muted); font-size:13px; margin:0 0 18px; }}
    .card {{ background:var(--paper); border:1px solid var(--line); border-radius:12px; padding:16px 18px; margin-bottom:16px; }}
    table {{ width:100%; border-collapse:collapse; font-size:13px; background:var(--paper); }}
    th, td {{ padding:7px 8px; border-bottom:1px solid var(--line); text-align:left; }}
    th {{ background:#f1f5f9; color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.03em; }}
    .num {{ text-align:right; font-variant-numeric:tabular-nums; }}
    .bad {{ color:var(--bad); font-weight:700; }}
    .ok {{ color:var(--ok); }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>Equipos que completan plantilla en menos del {umbral:.0f}%</h1>
    <p class="meta">
      Corte {payload['fecha']} · {payload['alcance']} · {payload['n_filas']} filas equipo×categoría
      (de {payload['n_evaluadas']} evaluadas).
    </p>
    <div class="card">
      <strong>Criterio.</strong> {payload['criterio']}
    </div>
    <h2>Resumen</h2>
    <table>
      <thead><tr><th>Categoría</th><th>Equipos &lt; umbral</th><th>PJ (suma)</th><th>% completa media</th></tr></thead>
      <tbody>{resumen_rows}</tbody>
    </table>
    {''.join(bloques)}
  </div>
</body>
</html>"""


def main() -> int:
    ap = argparse.ArgumentParser(description="Informe equipos < umbral % plantilla completa")
    ap.add_argument("--umbral", type=float, default=60.0)
    ap.add_argument("--sin-pbp", action="store_true", default=True)
    ap.add_argument("--con-pbp", action="store_true", help="Descarga/usa PBP (más lento)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--progress", action="store_true")
    ap.add_argument("--publicar-docs", action="store_true")
    args = ap.parse_args()

    payload = analizar(
        umbral=args.umbral,
        sin_pbp=not args.con_pbp,
        workers=args.workers,
        progress=args.progress,
    )
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    html = render_html(payload)
    OUT_HTML.write_text(html, encoding="utf-8")
    if args.publicar_docs:
        DOCS_HTML.write_text(html, encoding="utf-8")

    print(
        json.dumps(
            {
                "html": str(OUT_HTML),
                "json": str(OUT_JSON),
                "docs": str(DOCS_HTML) if args.publicar_docs else None,
                "n_filas": payload["n_filas"],
                "resumen": payload["resumen"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

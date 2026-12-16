# -*- coding: utf-8 -*-
"""
Arma los niveles de Primera División / Mayores 2027 (Primera Fase + reglas de movilidad).

Opción 1:
  · Metro F1 (24) en 3 grupos × 8 (no-LF: PO2 + ganadores 17 a 32 → LF).
  · Nivel B (48) en 6 zonas × 8 por ranking Oro→Plata→Bronce (serpiente).
  · Nivel C (32) en 4 zonas regionales × 8; Nivel D remanente.

Opción 2:
  · Metro 32 (4×8) + B/C 4×8 + D 43 (Sur en 2 subzonas); movilidad post–Primera Fase documentada.

  python analysis/calcular_niveles_primera_2027.py
"""

from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ingest.febamba.standings_2026 import clave_equipo

PARTIDOS_JSON = ROOT / "outputs" / "buscador" / "partidos.json"
BOXSCORES_JSON = ROOT / "outputs" / "buscador" / "boxscores_full.json"
OUT_JSON = ROOT / "data" / "niveles_primera_2027.json"
OUT_DETALLE = ROOT / "outputs" / "primera_2027" / "niveles_detalle.json"

PUNTOS_GANADO = 2
PUNTOS_PERDIDO = 1
CUPO_NIVEL = 32
CUPO_METRO = 24
CUPO_METRO_O2 = 32
CUPO_REGIONAL = 8  # zonas/regiones de 8
REGIONES = ("NORTE", "CENTRO", "SUR", "OESTE")

# Reglas de formato / movilidad (documentación de propuesta).

REGLAS_OPCION2 = {
    "id": "opcion2",
    "nombre": "Liga Metropolitana 32 · Niveles B–D",
    "al_finalizar_primera_fase": {
        "metro": (
            "Liga Metropolitana: 1.º a 4.º de cada región clasifican a Liga Metropolitana – "
            "Prefederal. 5.º y 6.º juegan por la permanencia en Liga Metropolitana – "
            "Prefederal vs 1.º y 2.º del Nivel B. 7.º y 8.º descienden a Nivel B."
        ),
        "nivel_b": (
            "Nivel B: 1.º y 2.º de cada región juegan por el ascenso a Liga Metropolitana – "
            "Prefederal vs 5.º y 6.º de Liga Metropolitana. El 3.º mantiene. 4.º y 5.º "
            "juegan permanencia vs 2.º y 3.º del Nivel C. 6.º, 7.º y 8.º descienden a Nivel C."
        ),
        "nivel_c": (
            "Nivel C: el 1.º de cada región asciende directo a Nivel B. 2.º y 3.º juegan por "
            "el ascenso vs 4.º y 5.º del Nivel B. 4.º y 5.º juegan permanencia vs 2.º y 3.º "
            "del Nivel D. 6.º, 7.º y 8.º descienden a Nivel D. Los Niveles B y C quedan siempre en "
            "8 por región; el Nivel D se acomoda según disponibilidad."
        ),
        "nivel_d": (
            "Nivel D: en Sur, los 1.º de cada subzona se enfrentan por el ascenso a C; en el "
            "resto de las regiones el 1.º asciende a Nivel C. En Sur, el mejor 2.º de las "
            "subzonas y el perdedor de la final juegan vs 4.º y 5.º del Nivel C de Sur; en "
            "el resto de las regiones, 2.º y 3.º juegan vs 4.º y 5.º del Nivel C."
        ),
        "segunda_fase": (
            "Estas series de ascenso y permanencia se juegan al cierre de la Primera Fase "
            "(antes del receso de invierno), porque en la segunda mitad chocarían con los Playoff. "
            "Segunda Fase (agosto a diciembre): sin duelos de permanencia; Liga Metropolitana – "
            "Prefederal de 48 equipos (4 zonas de 12; llaves Norte–Oeste y Centro–Sur con Play In a "
            "1 juego, series a 3 juegos, Superfinal a juego único en cancha neutral y Playoff "
            "Reubicación) y fase regular + Playoff en los Niveles B, C y D."
        ),
    },
    "playoffs": (
        "Playoffs (Segunda Fase, noviembre y diciembre; cada llave en una semana: lunes y miércoles, viernes si hace falta): los 4 mejores de cada región de los Niveles "
        "B, C y D juegan octavos, cuartos (final regional) y Final Four; los 2 finalistas de "
        "cada región ascienden de nivel."
    ),
    "metro_2028": (
        "Liga Metropolitana 2028: se mantiene la regla de los finalistas del Nivel 2: los 2 "
        "finalistas regionales del playoff del Nivel B (8 en total) clasifican a Liga "
        "Metropolitana 2028 y completan los 32 lugares (24 que permanecen + 8 finalistas)."
    ),
    "prefederal": (
        "Prefederal: 48 equipos = 24 de FeBAMBA (1.º–4.º de cada región Metro + 8 ganadores "
        "de la reclasificación) + 24 que bajan de Liga Federal. Si un equipo de FeBAMBA "
        "asciende a Liga Argentina desde Liga Federal en la primera mitad del año, se "
        "agrega un cupo 25 a Liga Metropolitana para completar los 48."
    ),
}

# Finales regionales Primera 2026 (fuente: GES competencia 2013 / cat. 5074,
# fases PLAY OFF / FINAL ZONAS; relevado el 15/12/2026). Finalistas = los dos
# equipos de la final de cada región.
FINALES_REGIONALES_2026: Dict[str, Dict[str, dict]] = {
    "ORO": {
        "NORTE": {
            "fase": "FINAL ZONAS NORTE 1/2 ORO",
            "fecha": "14/12/2026",
            "finalistas": ["COPELLO", "PLATENSE"],
        },
        "CENTRO": {
            "fase": "PLAY OFF ORO CENTRO (final)",
            "fecha": "11/12/2026",
            "finalistas": ["DEPORTIVO CROVARA", "VILLA MITRE"],
        },
        "SUR": {
            "fase": "FINAL ZONAS SUR 1/2 COPA DE ORO",
            "fecha": "11/12/2026",
            "finalistas": ["BERAZATEGUI", "OLIMPO"],
        },
        "OESTE": {
            "fase": "PLAY OFF ORO OESTE (final)",
            "fecha": "10/12/2026",
            "finalistas": ["ESTUDIANTIL PORTEÑO", "NOLTING"],
        },
    },
    "PLATA": {
        "NORTE": {
            "fase": "PLAY OFF PLATA NORTE (final)",
            "fecha": "10/12/2026",
            "finalistas": ["SPORTIVO ESCOBAR", "CLUB SOCIAL Y DEPORTIVO ARENAL"],
        },
        "CENTRO": {
            "fase": "PLAY OFF PLATA CENTRO (final)",
            "fecha": "09/12/2026",
            "finalistas": ["PEDRO ECHAGUE B", "ITALIANO B"],
        },
        "SUR": {
            "fase": "PLAY OFF PLATA SUR (final)",
            "fecha": "11/12/2026",
            "finalistas": ["DEFENSORES DE GLEW", "BURZACO FC"],
        },
        "OESTE": {
            "fase": "PLAY OFF PLATA OESTE (final)",
            "fecha": "10/12/2026",
            "finalistas": ["CLUB GEI", "CIUDADELA NORTE"],
        },
    },
    "BRONCE": {
        "NORTE/CENTRO": {
            "fase": "PLAY OFF BRONCE NORTE/CENTRO (final)",
            "fecha": "09/12/2026",
            "finalistas": ["PRESIDENTE DERQUI", "MUNICIPALIDAD DE HURLINGHAM"],
        },
        "OESTE/CENTRO": {
            "fase": "PLAY OFF BRONCE OESTE/CENTRO (final)",
            "fecha": "09/12/2026",
            "finalistas": ["MIDLAND", "ARGENTINO DE CASTELAR B"],
        },
        "SUR": {
            "fase": "PLAY OFF BRONCE SUR (final)",
            "fecha": "11/12/2026",
            "finalistas": ["LOBOS  - SUPERIOR", "MONTE GRANDE B"],
        },
    },
}

FINAL_FOUR_2026: Dict[str, List[dict]] = {
    "ORO": [
        {"cruce": "Semifinal", "equipos": ["BERAZATEGUI", "VILLA MITRE"], "fecha": "15/12/2026"},
        {"cruce": "Semifinal", "equipos": ["ESTUDIANTIL PORTEÑO", "PLATENSE"], "fecha": "15/12/2026"},
        {"cruce": "Final", "equipos": [], "fecha": "16/12/2026"},
    ],
    "PLATA": [
        {"cruce": "Semifinal", "equipos": ["CLUB GEI", "SPORTIVO ESCOBAR"], "fecha": "16/12/2026"},
        {"cruce": "Semifinal", "equipos": ["DEFENSORES DE GLEW", "ITALIANO B"], "fecha": "17/12/2026"},
        {"cruce": "Final", "equipos": [], "fecha": "20/12/2026"},
    ],
    "BRONCE": [
        {
            "cruce": "Triangular final",
            "equipos": ["PRESIDENTE DERQUI", "ARGENTINO DE CASTELAR B", "MONTE GRANDE B"],
            "fecha": "14/12 al 18/12/2026",
        },
    ],
}

# Clubes cuyo plantel A ya está en Liga Federal 2027: el B no asciende a Metro.
BLOQUEADOS_ASCENSO_METRO: List[str] = ["ESTUDIANTIL PORTEÑO"]

COPA_ORDER = ("COPA_ORO", "COPA_PLATA", "COPA_BRONCE")
COPA_LABEL = {
    "COPA_ORO": "Copa Oro",
    "COPA_PLATA": "Copa Plata",
    "COPA_BRONCE": "Copa de Bronce",
}
COPA_FASE_MATCH = {
    "COPA_ORO": ("COPA ORO",),
    "COPA_PLATA": ("COPA PLATA",),
    "COPA_BRONCE": ("COPA DE BRONCE", "COPA BRONCE"),
}

NIVEL_LETTERS = ("B", "C", "D", "E", "F", "G", "H")

# Forzar región 2027 solo con indicación explícita (clave_equipo → región).
# Por defecto cada equipo queda en la región donde compitió (zona GES 2026).
REGION_OVERRIDES_2027: Dict[str, str] = {
    clave_equipo("COPELLO"): "CENTRO",
    clave_equipo("GEVP CELESTE"): "CENTRO",
    clave_equipo("ARQUITECTURA"): "CENTRO",
    clave_equipo("UNIVERSIDAD DE BUENOS AIRES"): "CENTRO",
    clave_equipo("ATLETICO PILAR"): "NORTE",
    clave_equipo("BELLA VISTA"): "NORTE",
    clave_equipo("CLUB SOCIAL Y DEPORTIVO ARENAL"): "NORTE",
    clave_equipo("CSD ARENAL"): "NORTE",
    # SUR
    clave_equipo("EL FOGON"): "SUR",
    clave_equipo("WILDE SPORTING BLANCO B"): "SUR",
    clave_equipo("LOBOS - SUPERIOR"): "SUR",
    clave_equipo("LOBOS  - SUPERIOR"): "SUR",
    clave_equipo("QUILMES ATLETICO CLUB"): "SUR",
    clave_equipo("TAMBEROS UNIDOS"): "SUR",
    clave_equipo("TAPONAZO FUTBOL CLUB"): "SUR",
    clave_equipo("TAPONAZO  FUTBOL CLUB"): "SUR",
    clave_equipo("SOCIAL LANUS"): "SUR",
    clave_equipo("CLUB ATLETICO 9 DE JULIO DE LANUS"): "SUR",
    clave_equipo("9 DE JULIO DE LANUS"): "SUR",
    clave_equipo("TEMPERLEY"): "SUR",
    clave_equipo("PAMPERO"): "SUR",
    clave_equipo("COOPERARIOS DE QUILMES"): "SUR",
    clave_equipo("OLIMPO"): "SUR",
    # Solo INDEPENDIENTE (no "DE ESCOBAR" ni otros).
    clave_equipo("INDEPENDIENTE"): "SUR",
    # NORTE
    clave_equipo("SAN FERNANDO AZUL"): "NORTE",
    clave_equipo("SPORTIVO ESCOBAR"): "NORTE",
    clave_equipo("U.V.V.A UNION VECINAL VILLA ADELINA"): "NORTE",
    clave_equipo("UVVA UNION VECINAL VILLA ADELINA"): "NORTE",
    # CENTRO
    clave_equipo("VELEZ SARSFIELD - B"): "CENTRO",
    clave_equipo("VELEZ SARSFIELD B"): "CENTRO",
    clave_equipo("ESTRELLA DE BOEDO"): "CENTRO",
    clave_equipo("ALL BOYS SAAVEDRA"): "CENTRO",
    clave_equipo("NUEVA CHICAGO"): "CENTRO",
    clave_equipo("SAN LORENZO B"): "CENTRO",
    clave_equipo("FERROCARRIL OESTE"): "CENTRO",
    clave_equipo("HARRODS GATH Y CHAVES"): "CENTRO",
    # OESTE
    clave_equipo("JUVENCIA"): "OESTE",
}

# Relleno de cupo: no migrar overrides (p.ej. 9 de Julio SUR).
# Cadena: All Boys Saavedra completa ese lugar; Estrella de Boedo toma el de All Boys.
RELLENO_CUPO_CADENA: List[str] = [
    clave_equipo("ALL BOYS SAAVEDRA"),
    clave_equipo("ALL BOYS DE SAAVEDRA"),
]
RELLENO_CUPO_HUECO: Dict[str, str] = {
    clave_equipo("ALL BOYS SAAVEDRA"): clave_equipo("ESTRELLA DE BOEDO"),
    clave_equipo("ALL BOYS DE SAAVEDRA"): clave_equipo("ESTRELLA DE BOEDO"),
}


def _norm(s: str) -> str:
    t = unicodedata.normalize("NFKD", (s or "").upper())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.split())


def _pts_equipo(equipo: dict) -> int:
    return sum(int(j.get("pts") or 0) for j in (equipo.get("jugadores") or []))


def _marcador_box(box: Optional[dict], local: str, visitante: str) -> Tuple[Optional[int], Optional[int]]:
    if not box or not box.get("ok"):
        return None, None
    equipos = box.get("equipos") or []
    if len(equipos) < 2:
        return None, None
    by_clave = {clave_equipo(e.get("nombre") or ""): e for e in equipos}
    by_name = {_norm(e.get("nombre") or ""): e for e in equipos}
    el = by_clave.get(clave_equipo(local)) or by_name.get(_norm(local))
    ev = by_clave.get(clave_equipo(visitante)) or by_name.get(_norm(visitante))
    if el is None or ev is None:
        # Fallback: orden del acta (local, visitante) si hay exactamente 2.
        if len(equipos) == 2:
            return _pts_equipo(equipos[0]), _pts_equipo(equipos[1])
        return None, None
    return _pts_equipo(el), _pts_equipo(ev)


def _cargar() -> Tuple[List[dict], Dict[str, dict]]:
    if not PARTIDOS_JSON.exists():
        raise SystemExit(f"Falta {PARTIDOS_JSON}")
    if not BOXSCORES_JSON.exists():
        raise SystemExit(f"Falta {BOXSCORES_JSON}")
    with PARTIDOS_JSON.open(encoding="utf-8") as f:
        partidos = json.load(f)
    with BOXSCORES_JSON.open(encoding="utf-8") as f:
        boxscores = json.load(f)
    return partidos, boxscores


def _equipos_fase(partidos: List[dict], cat: str, pred) -> set:
    out = set()
    for p in partidos:
        if p.get("categoria") != cat:
            continue
        fase = (p.get("fase") or "").upper()
        if pred(fase):
            out.add(p.get("local") or "")
            out.add(p.get("visitante") or "")
    out.discard("")
    return out


def _ganadores_17a32(partidos: List[dict], boxscores: Dict[str, dict]) -> Tuple[List[dict], List[str], List[str]]:
    """Devuelve (cruces, ganadores, perdedores) del playoff 17 a 32."""
    cruces: List[dict] = []
    winners: List[str] = []
    losers: List[str] = []
    for p in partidos:
        if p.get("categoria") != "METRO":
            continue
        fase = (p.get("fase") or "").upper()
        if "17" not in fase or "32" not in fase:
            continue
        local = p.get("local") or ""
        visitante = p.get("visitante") or ""
        pl, pv = _marcador_box(boxscores.get(p["id_partido"]), local, visitante)
        if pl is None or pv is None:
            raise SystemExit(
                f"Sin marcador para 17 a 32: {local} vs {visitante} ({p['id_partido']})"
            )
        if pl > pv:
            g, l = local, visitante
        elif pv > pl:
            g, l = visitante, local
        else:
            raise SystemExit(f"Empate en 17 a 32: {local} {pl}-{pv} {visitante}")
        cruces.append(
            {
                "id_partido": p["id_partido"],
                "local": local,
                "visitante": visitante,
                "pts_local": pl,
                "pts_visitante": pv,
                "ganador": g,
                "perdedor": l,
            }
        )
        winners.append(g)
        losers.append(l)
    return cruces, winners, losers


def _standings_fase(
    partidos: List[dict],
    boxscores: Dict[str, dict],
    *,
    categoria: str,
    fase_pred,
) -> Dict[str, dict]:
    """Standings por equipo (clave_equipo → fila) para una fase filtrada."""
    stats: Dict[str, dict] = {}

    def row(eq: str, zona: str) -> dict:
        ck = clave_equipo(eq)
        if ck not in stats:
            stats[ck] = {
                "equipo": eq,
                "clave": ck,
                "zona": zona,
                "pj": 0,
                "g": 0,
                "p": 0,
                "pts": 0,
                "pf": 0,
                "pc": 0,
            }
        return stats[ck]

    for p in partidos:
        if p.get("categoria") != categoria:
            continue
        if not fase_pred(p.get("fase") or ""):
            continue
        local = p.get("local") or ""
        visitante = p.get("visitante") or ""
        zona = (p.get("zona") or "").strip()
        pl, pv = _marcador_box(boxscores.get(p["id_partido"]), local, visitante)
        if pl is None or pv is None:
            continue
        rl = row(local, zona)
        rv = row(visitante, zona)
        rl["pj"] += 1
        rv["pj"] += 1
        rl["pf"] += pl
        rl["pc"] += pv
        rv["pf"] += pv
        rv["pc"] += pl
        if pl > pv:
            rl["g"] += 1
            rl["pts"] += PUNTOS_GANADO
            rv["p"] += 1
            rv["pts"] += PUNTOS_PERDIDO
        elif pv > pl:
            rv["g"] += 1
            rv["pts"] += PUNTOS_GANADO
            rl["p"] += 1
            rl["pts"] += PUNTOS_PERDIDO
        else:
            rl["pts"] += 1
            rv["pts"] += 1

    for f in stats.values():
        f["pct"] = (f["g"] / f["pj"]) if f["pj"] else 0.0
        f["diff"] = f["pf"] - f["pc"]
    return stats


def _sort_key_rendimiento(fila: Optional[dict], nombre: str) -> tuple:
    """Mejor rendimiento primero (% , pts, G, diff, nombre)."""
    if not fila:
        return (1, 0.0, 0, 0, 0, clave_equipo(nombre))
    return (
        0,
        -fila["pct"],
        -fila["pts"],
        -fila["g"],
        -fila["diff"],
        fila["clave"],
    )


def armar_metro(
    partidos: List[dict], boxscores: Dict[str, dict]
) -> Dict[str, Any]:
    """
    LF 2027 = 16 de PLAY OFF 2 + 8 ganadores del cruce 17 a 32.
    Metro F1 2027 = resto del pool Clasificación LF (24).
    Orden Metro F1: 1) perdedores reubicación (17 a 32), 2) no llegaron a octavos;
    dentro de cada grupo, por rendimiento en fase regular (Clasificación LF).
    """
    pool_clf = _equipos_fase(
        partidos, "METRO", lambda f: "CLASIFICACION LF" in f
    )
    po2 = _equipos_fase(partidos, "METRO", lambda f: f.startswith("PLAY OFF 2"))
    cruces, win_17, lose_17 = _ganadores_17a32(partidos, boxscores)
    pool_17 = set(win_17) | set(lose_17)
    lose_set = set(lose_17)

    regular = _standings_fase(
        partidos,
        boxscores,
        categoria="METRO",
        fase_pred=lambda f: "CLASIFICACION LF" in (f or "").upper(),
    )

    lf_por_playoff = sorted(po2 | set(win_17), key=lambda x: clave_equipo(x))
    metro_pool = pool_clf - set(lf_por_playoff)

    reubicacion = [eq for eq in metro_pool if eq in lose_set]
    no_octavos = [eq for eq in metro_pool if eq not in lose_set]

    reubicacion.sort(
        key=lambda eq: _sort_key_rendimiento(regular.get(clave_equipo(eq)), eq)
    )
    no_octavos.sort(
        key=lambda eq: _sort_key_rendimiento(regular.get(clave_equipo(eq)), eq)
    )
    metro_f1 = reubicacion + no_octavos

    equipos_metro = []
    for i, eq in enumerate(metro_f1, 1):
        fila = regular.get(clave_equipo(eq))
        if eq in lose_set:
            origen = "perdedor_reubicacion"
            grupo = 1
            grupo_label = "Perdió reubicación (17 a 32)"
        else:
            origen = "no_llego_octavos"
            grupo = 2
            grupo_label = "No llegó a octavos"
        equipos_metro.append(
            {
                "equipo": eq,
                "clave": clave_equipo(eq),
                "origen_2026": "METRO",
                "fase_2026": "CLASIFICACION LF 1RA FASE",
                "detalle": origen,
                "grupo_orden": grupo,
                "grupo_label": grupo_label,
                "pos_lista": i,
                "zona_2026": (fila or {}).get("zona") or "",
                "rank_zona": None,
                "pj": (fila or {}).get("pj"),
                "g": (fila or {}).get("g"),
                "p": (fila or {}).get("p"),
                "pts": (fila or {}).get("pts"),
                "pct": round((fila or {}).get("pct") or 0.0, 6) if fila else None,
                "diff": (fila or {}).get("diff"),
                "nivel_2027": "METRO",
                "status": "metro_f1",
            }
        )

    # Rank dentro de zona en fase regular (informativo).
    by_zona: Dict[str, List[dict]] = {}
    for e in equipos_metro:
        z = e.get("zona_2026") or "?"
        by_zona.setdefault(z, []).append(e)
    for z, filas in by_zona.items():
        orden = sorted(
            filas,
            key=lambda e: _sort_key_rendimiento(
                {
                    "pct": e.get("pct") or 0.0,
                    "pts": e.get("pts") or 0,
                    "g": e.get("g") or 0,
                    "diff": e.get("diff") or 0,
                    "clave": e["clave"],
                },
                e["equipo"],
            ),
        )
        for j, e in enumerate(orden, 1):
            e["rank_zona"] = j

    equipos_lf = []
    for eq in lf_por_playoff:
        if eq in po2:
            det = "play_off_2_octavos"
            fase = "PLAY OFF 2"
        else:
            det = "ganador_17_a_32"
            fase = "17 a 32"
        equipos_lf.append(
            {
                "equipo": eq,
                "clave": clave_equipo(eq),
                "origen_2026": "METRO",
                "fase_2026": fase,
                "detalle": det,
                "destino": "Liga Federal 2027",
                "status": "liga_federal",
            }
        )

    return {
        "n_clasificacion_lf": len(pool_clf),
        "n_play_off_2": len(po2),
        "n_17_a_32": len(pool_17),
        "cruces_17_a_32": cruces,
        "liga_federal": equipos_lf,
        "liga_metropolitana": equipos_metro,
        "conteos": {
            "pool_clasificacion_lf": len(pool_clf),
            "play_off_2": len(po2),
            "ganadores_17_a_32": len(win_17),
            "liga_federal_2027": len(equipos_lf),
            "liga_metropolitana_f1": len(equipos_metro),
            "metro_reubicacion": len(reubicacion),
            "metro_no_octavos": len(no_octavos),
        },
    }


def _copa_canon(fase: str) -> Optional[str]:
    f = (fase or "").upper().strip()
    for canon, aliases in COPA_FASE_MATCH.items():
        if f in aliases:
            return canon
    return None


def _standings_copa(
    partidos: List[dict], boxscores: Dict[str, dict], copa: str
) -> List[dict]:
    """Tabla unificada de una copa (todas las zonas)."""
    stats: Dict[str, dict] = {}

    def row(eq: str, zona: str) -> dict:
        if eq not in stats:
            stats[eq] = {
                "equipo": eq,
                "clave": clave_equipo(eq),
                "zona": zona,
                "pj": 0,
                "g": 0,
                "p": 0,
                "pts": 0,
                "pf": 0,
                "pc": 0,
            }
        return stats[eq]

    for p in partidos:
        if p.get("categoria") != "SUP":
            continue
        if _copa_canon(p.get("fase") or "") != copa:
            continue
        local = p.get("local") or ""
        visitante = p.get("visitante") or ""
        zona = (p.get("zona") or "").strip()
        pl, pv = _marcador_box(boxscores.get(p["id_partido"]), local, visitante)
        if pl is None or pv is None:
            continue
        rl = row(local, zona)
        rv = row(visitante, zona)
        rl["pj"] += 1
        rv["pj"] += 1
        rl["pf"] += pl
        rl["pc"] += pv
        rv["pf"] += pv
        rv["pc"] += pl
        if pl > pv:
            rl["g"] += 1
            rl["pts"] += PUNTOS_GANADO
            rv["p"] += 1
            rv["pts"] += PUNTOS_PERDIDO
        elif pv > pl:
            rv["g"] += 1
            rv["pts"] += PUNTOS_GANADO
            rl["p"] += 1
            rl["pts"] += PUNTOS_PERDIDO
        else:
            # Empate: 1 punto cada uno (raro).
            rl["pts"] += 1
            rv["pts"] += 1

    filas = list(stats.values())
    for f in filas:
        f["pct"] = (f["g"] / f["pj"]) if f["pj"] else 0.0
        f["diff"] = f["pf"] - f["pc"]
        f["copa"] = copa
        f["copa_label"] = COPA_LABEL[copa]

    filas.sort(
        key=lambda x: (
            -x["pct"],
            -x["pts"],
            -x["g"],
            -x["diff"],
            x["clave"],
        )
    )
    for i, f in enumerate(filas, 1):
        f["rank_copa"] = i
    return filas


def _prefs_desde_zona(zona: str) -> List[str]:
    """Regiones mencionadas en la zona GES, en orden de aparición."""
    z = _norm(zona)
    hits: List[Tuple[int, str]] = []
    for r in REGIONES:
        idx = z.find(r)
        if idx >= 0:
            hits.append((idx, r))
    hits.sort()
    return [r for _, r in hits]


def _region_competida(zona: str) -> str:
    """Región donde compitió (primera región mencionada en zona GES)."""
    prefs = _prefs_desde_zona(zona)
    return prefs[0] if prefs else "CENTRO"


def _rank_key(e: dict) -> tuple:
    return (
        e.get("rank_global") or 10**9,
        -(e.get("pct") or 0.0),
        -(e.get("pts") or 0),
        -(e.get("g") or 0),
        e.get("clave") or "",
    )


def _asignar_regiones(equipos: List[dict], *, forzar_cupo8: bool) -> Dict[str, int]:
    """
    Región preferida = donde compitió (zona GES), salvo override explícito.

    Si forzar_cupo8 (niveles de 32, no el remanente): cupo 8 por región.
    Quedan los mejores ranking de cada preferencia; el excedente (peores)
    completa regiones cortas. Los overrides no se mueven.
    Si no se fuerza cupo: todos quedan en su región preferida.
    Orden final dentro de cada región: ranking.
    """
    if not equipos:
        return {r: 0 for r in REGIONES}

    fijados: Dict[str, List[dict]] = {r: [] for r in REGIONES}
    libres: List[dict] = []

    for e in equipos:
        override = REGION_OVERRIDES_2027.get(e.get("clave") or "")
        if override and override in REGIONES:
            e["region_override"] = override
            e["region_pref"] = override
            fijados[override].append(e)
        else:
            e.pop("region_override", None)
            pref = _region_competida(e.get("zona_2026") or "")
            e["region_pref"] = pref
            libres.append(e)

    assigned: Dict[str, List[dict]] = {r: list(fijados[r]) for r in REGIONES}

    if not forzar_cupo8:
        for e in libres:
            assigned[e["region_pref"]].append(e)
    else:
        cupos = {r: CUPO_REGIONAL for r in REGIONES}
        # Overrides pueden saturar una región: se quedan; se reduce cupo libre.
        for r in REGIONES:
            if len(assigned[r]) > cupos[r]:
                # No recortar overrides; el excedente se absorbe bajando otras.
                extra = len(assigned[r]) - cupos[r]
                cupos[r] = len(assigned[r])
                for _ in range(extra):
                    donors = [
                        rr
                        for rr in REGIONES
                        if rr != r and cupos[rr] > len(fijados[rr])
                    ]
                    if not donors:
                        break
                    donors.sort(
                        key=lambda rr: (cupos[rr] - len(fijados[rr]), rr),
                        reverse=True,
                    )
                    cupos[donors[0]] -= 1

        buckets: Dict[str, List[dict]] = {r: [] for r in REGIONES}
        for e in sorted(libres, key=_rank_key):
            buckets[e["region_pref"]].append(e)

        overflow: List[dict] = []
        for r in REGIONES:
            cupo_restante = max(0, cupos[r] - len(assigned[r]))
            # Mejores ranking de la preferencia se quedan.
            take = buckets[r][:cupo_restante]
            assigned[r].extend(take)
            # Peores de la preferencia van al pool de relleno (nunca overrides).
            for e in buckets[r][cupo_restante:]:
                if e.get("region_override"):
                    assigned[r].append(e)  # se quedan aunque sature
                    continue
                e["migrado_cupo"] = True
                overflow.append(e)

        overflow.sort(key=_rank_key)
        for e in overflow:
            placed = False
            # Preferir completar regiones cortas; no forzar otra pref geográfica.
            cortas = sorted(
                REGIONES,
                key=lambda rr: (cupos[rr] - len(assigned[rr]), rr),
                reverse=True,
            )
            for r in cortas:
                if len(assigned[r]) < cupos[r]:
                    assigned[r].append(e)
                    placed = True
                    break
            if not placed:
                r_min = min(REGIONES, key=lambda rr: len(assigned[rr]))
                assigned[r_min].append(e)

        # Limpiar flag en quienes no migraron.
        for r in REGIONES:
            for e in assigned[r]:
                if e.get("region_pref") == r:
                    e.pop("migrado_cupo", None)

    for r in REGIONES:
        filas = sorted(assigned[r], key=_rank_key)
        for i, e in enumerate(filas, 1):
            e["region"] = r
            e["pos_region"] = i

    orden: List[dict] = []
    for r in REGIONES:
        orden.extend(sorted(assigned[r], key=lambda x: x.get("pos_region") or 0))
    equipos[:] = orden
    return {r: sum(1 for e in equipos if e.get("region") == r) for r in REGIONES}


def _pref_region_equipo(clave: str, zona: str) -> Tuple[str, Optional[str]]:
    """Devuelve (región_pref, override|None)."""
    override = REGION_OVERRIDES_2027.get(clave or "")
    if override and override in REGIONES:
        return override, override
    return _region_competida(zona), None


def _fila_equipo(
    f: dict,
    letter: str,
    region: str,
    pos_region: int,
    rank_region: int,
    *,
    zona_label: Optional[str] = None,
    zona_idx: Optional[int] = None,
) -> dict:
    row = {
        "equipo": f["equipo"],
        "clave": f["clave"],
        "origen_2026": f["copa"],
        "copa_label": f["copa_label"],
        "zona_2026": f["zona"],
        "rank_copa": f["rank_copa"],
        "rank_global": f["rank_global"],
        "rank_region": rank_region,
        "pj": f["pj"],
        "g": f["g"],
        "p": f["p"],
        "pts": f["pts"],
        "pct": round(f["pct"], 6),
        "region": region,
        "region_pref": region,
        "region_override": f.get("_override"),
        "pos_region": pos_region,
        "nivel_2027": letter,
        "status": f"nivel_{letter.lower()}",
        "es_equipo_b": bool(f.get("es_equipo_b")),
        "equipo_a_metro": f.get("equipo_a_metro") or "",
    }
    if zona_label is not None:
        row["zona_label"] = zona_label
    if zona_idx is not None:
        row["zona_idx"] = zona_idx
    return row


def _marcar_equipos_b_copa(
    ranking: List[dict], metro_claves: set
) -> List[str]:
    """
    Si un club de Copa comparte clave con un equipo de Metro, en Copa es el
    plantel B (p.ej. Imperio, Huracán San Justo). Renombra a \"… B\" y recalcula clave.
    Devuelve lista de nombres marcados.
    """
    marcados: List[str] = []
    if not metro_claves:
        return marcados
    for f in ranking:
        ck = f.get("clave") or clave_equipo(f.get("equipo") or "")
        if ck not in metro_claves:
            continue
        nombre = (f.get("equipo") or "").rstrip(" .")
        up = nombre.upper()
        if up.endswith(" B") or " CELESTE" in up or up.endswith(" CELESTE"):
            # Ya distinguido (Celeste, sufijo B, etc.)
            continue
        nuevo = nombre + " B"
        f["equipo_a_metro"] = nombre
        f["equipo"] = nuevo
        f["clave"] = clave_equipo(nuevo)
        f["es_equipo_b"] = True
        marcados.append(nuevo)
    return marcados




def _ranking_base_copa(
    partidos: List[dict],
    boxscores: Dict[str, dict],
    *,
    metro_claves: Optional[set] = None,
) -> Tuple[List[dict], Dict[str, List[dict]], Dict[str, List[dict]], List[dict]]:
    """Ranking global + regional + marcados B. Devuelve (ranking, por_copa, por_region_rank, marcados_b)."""
    ranking: List[dict] = []
    por_copa: Dict[str, List[dict]] = {}
    for copa in COPA_ORDER:
        filas = _standings_copa(partidos, boxscores, copa)
        por_copa[copa] = filas
        ranking.extend(filas)

    for i, f in enumerate(ranking, 1):
        f["rank_global"] = i

    marcados_b = _marcar_equipos_b_copa(ranking, metro_claves or set())

    for f in ranking:
        pref, ov = _pref_region_equipo(f["clave"], f.get("zona") or "")
        if f.get("es_equipo_b"):
            pref = _region_competida(f.get("zona") or "")
            ov = None
        f["_region_pref"] = pref
        f["_override"] = ov

    por_region_rank: Dict[str, List[dict]] = {r: [] for r in REGIONES}
    for f in ranking:
        por_region_rank[f["_region_pref"]].append(f)
    for r in REGIONES:
        por_region_rank[r].sort(key=_rank_key)
        for i, f in enumerate(por_region_rank[r], 1):
            f["_rank_region"] = i

    return ranking, por_copa, por_region_rank, marcados_b


def _pack_ranking_salida(
    ranking: List[dict],
    por_region_rank: Dict[str, List[dict]],
    marcados_b: List[dict],
    por_copa: Dict[str, List[dict]],
    niveles: Dict[str, dict],
) -> Dict[str, Any]:
    ranking_regional = {
        r: [
            {
                "rank_region": f.get("_rank_region"),
                "rank_global": f["rank_global"],
                "equipo": f["equipo"],
                "clave": f["clave"],
                "zona": f.get("zona"),
                "copa_label": f.get("copa_label"),
                "pct": round(f["pct"], 6),
                "override": f.get("_override"),
                "es_equipo_b": bool(f.get("es_equipo_b")),
            }
            for f in por_region_rank[r]
        ]
        for r in REGIONES
    }
    return {
        "ranking_global": [
            {
                "rank_global": f["rank_global"],
                "equipo": f["equipo"],
                "copa": f["copa"],
                "copa_label": f["copa_label"],
                "zona": f["zona"],
                "region_pref": f.get("_region_pref"),
                "rank_copa": f["rank_copa"],
                "pj": f["pj"],
                "g": f["g"],
                "p": f["p"],
                "pts": f["pts"],
                "pct": round(f["pct"], 6),
                "es_equipo_b": bool(f.get("es_equipo_b")),
                "equipo_a_metro": f.get("equipo_a_metro") or "",
            }
            for f in ranking
        ],
        "ranking_regional": ranking_regional,
        "equipos_b_marcados": marcados_b,
        "por_copa": {
            k: {
                "n_equipos": len(v),
                "label": COPA_LABEL[k],
            }
            for k, v in por_copa.items()
        },
        "niveles": niveles,
    }




def armar_niveles_copas(
    partidos: List[dict],
    boxscores: Dict[str, dict],
    *,
    metro_claves: Optional[set] = None,
) -> Dict[str, Any]:
    """
    Opción 2 — Primera Fase niveles (regional por bloques de 8):
      B/C/D: 4×8; E remanente. Movilidad al finalizar Primera Fase → REGLAS_OPCION2.
    """
    ranking, por_copa, por_region_rank, marcados_b = _ranking_base_copa(
        partidos, boxscores, metro_claves=metro_claves
    )

    n_full_levels = min(len(por_region_rank[r]) // CUPO_REGIONAL for r in REGIONES)
    n_full_levels = max(0, min(n_full_levels, len(NIVEL_LETTERS) - 1))

    niveles: Dict[str, dict] = {}
    cursors = {r: 0 for r in REGIONES}

    for li in range(n_full_levels):
        letter = NIVEL_LETTERS[li]
        equipos: List[dict] = []
        por_region_count: Dict[str, int] = {r: 0 for r in REGIONES}
        for r in REGIONES:
            chunk = por_region_rank[r][cursors[r] : cursors[r] + CUPO_REGIONAL]
            cursors[r] += len(chunk)
            for j, f in enumerate(chunk, 1):
                equipos.append(
                    _fila_equipo(
                        f,
                        letter,
                        r,
                        j,
                        int(f.get("_rank_region") or j),
                    )
                )
            por_region_count[r] = len(chunk)

        detalle = " · ".join(f"{r} {por_region_count[r]}" for r in REGIONES)
        niveles[letter] = {
            "id": letter,
            "nombre": f"Nivel {letter}",
            "cupo": CUPO_NIVEL,
            "cupo_regional": CUPO_REGIONAL,
            "formato": f"4 zonas × 8 (ranking regional) · {detalle}",
            "n_equipos": len(equipos),
            "por_region": por_region_count,
            "equipos": equipos,
        }

    rem_equipos: List[dict] = []
    rem_count: Dict[str, int] = {r: 0 for r in REGIONES}
    letter_rem = NIVEL_LETTERS[n_full_levels] if n_full_levels < len(NIVEL_LETTERS) else "Z"
    for r in REGIONES:
        rest = por_region_rank[r][cursors[r] :]
        for j, f in enumerate(rest, 1):
            rem_equipos.append(
                _fila_equipo(
                    f,
                    letter_rem,
                    r,
                    j,
                    int(f.get("_rank_region") or 0),
                )
            )
        rem_count[r] = len(rest)

    if rem_equipos:
        detalle = " · ".join(f"{r} {rem_count[r]}" for r in REGIONES if rem_count[r])
        niveles[letter_rem] = {
            "id": letter_rem,
            "nombre": f"Nivel {letter_rem}",
            "cupo": CUPO_NIVEL,
            "cupo_regional": CUPO_REGIONAL,
            "formato": (
                f"4 zonas regionales (remanente; formato TBD) · {detalle}"
            ),
            "n_equipos": len(rem_equipos),
            "por_region": rem_count,
            "equipos": rem_equipos,
        }

    out = _pack_ranking_salida(ranking, por_region_rank, marcados_b, por_copa, niveles)
    out["reglas"] = REGLAS_OPCION2
    return out


def _h2h_olimpico(
    partidos: List[dict],
    boxscores: Dict[str, dict],
    eq_a: str,
    eq_b: str,
) -> Dict[str, Any]:
    """
    Desempate olímpico 1v1: victorias H2H, luego diferencia de puntos H2H,
    luego puntos a favor H2H. Devuelve ganador/perdedor y detalle.
    """
    ca, cb = clave_equipo(eq_a), clave_equipo(eq_b)
    wins = {ca: 0, cb: 0}
    diff = {ca: 0, cb: 0}
    pf = {ca: 0, cb: 0}
    juegos: List[dict] = []

    for p in partidos:
        if p.get("categoria") != "SUP":
            continue
        loc = p.get("local") or ""
        vis = p.get("visitante") or ""
        cl, cv = clave_equipo(loc), clave_equipo(vis)
        if {cl, cv} != {ca, cb}:
            continue
        pl, pv = _marcador_box(boxscores.get(p["id_partido"]), loc, vis)
        if pl is None or pv is None:
            continue
        juegos.append(
            {
                "local": loc,
                "visitante": vis,
                "pts_local": pl,
                "pts_visitante": pv,
                "fase": p.get("fase"),
                "fecha": p.get("fecha"),
            }
        )
        if pl > pv:
            wins[cl] += 1
            diff[cl] += pl - pv
            diff[cv] += pv - pl
            pf[cl] += pl
            pf[cv] += pv
        elif pv > pl:
            wins[cv] += 1
            diff[cv] += pv - pl
            diff[cl] += pl - pv
            pf[cv] += pv
            pf[cl] += pl

    def key(c: str) -> tuple:
        return (wins[c], diff[c], pf[c])

    if key(ca) >= key(cb):
        ganador, perdedor = eq_a, eq_b
        g_c, p_c = ca, cb
    else:
        ganador, perdedor = eq_b, eq_a
        g_c, p_c = cb, ca

    return {
        "ganador": ganador,
        "perdedor": perdedor,
        "clave_ganador": g_c,
        "clave_perdedor": p_c,
        "wins": {eq_a: wins[ca], eq_b: wins[cb]},
        "diff": {eq_a: diff[ca], eq_b: diff[cb]},
        "pf": {eq_a: pf[ca], eq_b: pf[cb]},
        "juegos": juegos,
    }


def _match_equipo(pool: List[dict], *needles: str) -> Optional[dict]:
    """Busca equipo por substrings en nombre/clave (mayúsculas)."""
    ns = [n.upper() for n in needles if n]
    for e in pool:
        blob = f"{e.get('equipo') or ''} {e.get('clave') or ''}".upper()
        if all(n in blob for n in ns):
            return e
    return None


def armar_opcion2(
    metro: dict,
    copas: dict,
    partidos: List[dict],
    boxscores: Dict[str, dict],
) -> dict:
    """
    Opción 2: Liga Metropolitana 32 (4×8 regionales) subiendo equipos por ranking;
    niveles B–D 4×8; Nivel E remanente (11).
    """
    # Universo: Metro O1 + todos los de niveles O1.
    pool: List[dict] = []
    for e in metro["liga_metropolitana"]:
        row = dict(e)
        row["_fuente"] = "METRO"
        pool.append(row)
    for letter, bloque in (copas.get("niveles") or {}).items():
        for e in bloque.get("equipos") or []:
            row = dict(e)
            row["_fuente"] = letter
            pool.append(row)

    by_clave = {e["clave"]: e for e in pool}

    # --- Ascensos a Metro: finalistas regionales de Copa Oro (2 por región) ---
    lf_claves = {
        e.get("clave") or clave_equipo(e.get("equipo") or "")
        for e in (metro.get("liga_federal") or [])
    }
    bloqueados = {clave_equipo(x) for x in BLOQUEADOS_ASCENSO_METRO} | lf_claves
    metro_claves_o1 = {
        e["clave"] for e in metro["liga_metropolitana"]
    }
    finalistas_oro: Dict[str, List[dict]] = {r: [] for r in REGIONES}
    ascenso_info: List[dict] = []
    for region in REGIONES:
        info = FINALES_REGIONALES_2026["ORO"][region]
        for nombre in info["finalistas"]:
            ck = clave_equipo(nombre)
            row = by_clave.get(ck)
            if row is None:
                raise SystemExit(f"Finalista Oro {region} no encontrado: {nombre}")
            if ck in bloqueados:
                ascenso_info.append(
                    {
                        "region": region,
                        "equipo": row["equipo"],
                        "estado": "bloqueado",
                        "motivo": "ya tiene plantel en Liga Federal 2027",
                    }
                )
                continue
            finalistas_oro[region].append(row)
            ascenso_info.append(
                {"region": region, "equipo": row["equipo"], "estado": "asciende",
                 "motivo": f"Finalista regional Copa Oro {region.title()}"}
            )

    # --- Armado Metro 32 por región (listas pedidas) ---
    def take(region: str, *needles: str, fuente_ok=None) -> dict:
        e = _match_equipo(pool, *needles)
        if e is None:
            raise SystemExit(f"Opción 2: no se encontró equipo {needles} para {region}")
        return e

    metro_grupos: Dict[str, List[dict]] = {r: [] for r in REGIONES}

    # CENTRO: GEVP A = Villa del Parque (no GEVP Celeste = equipo B),
    # Echagüe, Imperio, JH, Vélez, Italiano, Copello + olímpico Crovara/Mitre.
    for needles in (
        ("VILLA DEL PARQUE",),  # GEVP A
        ("ECHAGUE",),
        ("IMPERIO",),
        ("JOSE HERNANDEZ",),
        ("VELEZ", "SARSFIELD"),
        ("CLUB ITALIANO",),
    ):
        # Evitar VELEZ B / ITALIANO B / ECHAGUE B / GEVP CELESTE
        if needles == ("VILLA DEL PARQUE",):
            e = next(
                (
                    x
                    for x in pool
                    if "VILLA DEL PARQUE" in (x.get("equipo") or "").upper()
                    and "CELESTE" not in (x.get("equipo") or "").upper()
                ),
                None,
            )
            if e is None:
                e = take("CENTRO", "VILLA DEL PARQUE")
        elif needles == ("VELEZ", "SARSFIELD"):
            e = next(
                (
                    x
                    for x in pool
                    if "VELEZ" in (x.get("equipo") or "").upper()
                    and "SARSFIELD" in (x.get("equipo") or "").upper()
                    and " B" not in f" {(x.get('equipo') or '')} ".upper().replace("- B", " B")
                    and not (x.get("equipo") or "").upper().endswith(" B")
                    and " - B" not in (x.get("equipo") or "").upper()
                ),
                None,
            )
            if e is None:
                e = take("CENTRO", "VELEZ", "SARSFIELD")
        elif needles == ("CLUB ITALIANO",):
            e = next(
                (
                    x
                    for x in pool
                    if clave_equipo(x.get("equipo") or "") == clave_equipo("CLUB ITALIANO")
                    or (
                        "ITALIANO" in (x.get("equipo") or "").upper()
                        and "JOSE" not in (x.get("equipo") or "").upper()
                        and " B" not in f" {x.get('equipo')} ".upper()
                        and x.get("_fuente") == "METRO"
                    )
                ),
                None,
            )
            if e is None:
                e = take("CENTRO", "ITALIANO")
        elif needles == ("ECHAGUE",):
            e = next(
                (
                    x
                    for x in pool
                    if "ECHAGUE" in (x.get("equipo") or "").upper()
                    and " B" not in f" {x.get('equipo')} ".upper()
                    and x.get("_fuente") == "METRO"
                ),
                None,
            )
            if e is None:
                e = take("CENTRO", "ECHAGUE")
        elif needles == ("IMPERIO",):
            e = next(
                (
                    x
                    for x in pool
                    if "IMPERIO" in (x.get("equipo") or "").upper()
                    and x.get("_fuente") == "METRO"
                ),
                None,
            )
            if e is None:
                e = take("CENTRO", "IMPERIO")
        else:
            e = take("CENTRO", *needles)
        metro_grupos["CENTRO"].append(e)

    # NORTE (6 de Metro; los 2 restantes = finalistas Copa Oro Norte)
    for needles in (
        ("COLEGIALES",),
        ("BUCHARDO",),
        ("CIUDAD DE BUENOS AIRES",),
        ("LAS HERAS",),
        ("BECCAR",),
        ("SAN ANDRES",),
    ):
        e = take("NORTE", *needles)
        metro_grupos["NORTE"].append(e)

    # OESTE (6 de Metro; los 2 restantes = finalistas Copa Oro Oeste)
    for needles in (
        ("LEANDRO N. ALEM",),
        ("CLARIDAD",),
        ("HURACAN DE SAN JUSTO",),
        ("DEPORTIVO MORON",),
        ("SARMIENTO",),
        ("SAN MIGUEL",),
    ):
        if needles == ("CLARIDAD",):
            e = next(
                (
                    x
                    for x in pool
                    if "CLARIDAD" in (x.get("equipo") or "").upper()
                    and x.get("_fuente") == "METRO"
                ),
                None,
            ) or take("OESTE", "CLARIDAD")
        elif needles == ("SAN MIGUEL",):
            e = next(
                (
                    x
                    for x in pool
                    if "SAN MIGUEL" in (x.get("equipo") or "").upper()
                    and x.get("_fuente") == "METRO"
                ),
                None,
            ) or take("OESTE", "SAN MIGUEL")
        else:
            e = take("OESTE", *needles)
        metro_grupos["OESTE"].append(e)

    # SUR (6 de Metro; los 2 restantes = finalistas Copa Oro Sur)
    sur_fijos = []
    for needles in (
        ("LOMAS DE ZAMORA",),
        ("INDEPENDIENTE DE BURZACO",),
        ("LUZ Y ARTE",),
        ("GIMNASIA Y ESGRIMA LA PLATA",),
        ("MONTE GRANDE LM",),
        ("TALLERES",),
    ):
        sur_fijos.append(take("SUR", *needles))
    metro_grupos["SUR"].extend(sur_fijos)

    claves_metro: set = set()
    for r, lst in metro_grupos.items():
        for e in lst:
            claves_metro.add(e["clave"])

    # Ascensos: finalistas regionales de Copa Oro (región = donde se jugó la final).
    ascensos_metro: List[dict] = []
    for r in REGIONES:
        for row in finalistas_oro[r]:
            if row["clave"] in claves_metro:
                continue
            row["_ascenso_motivo"] = f"Finalista regional Copa Oro {r.title()}"
            metro_grupos[r].append(row)
            claves_metro.add(row["clave"])
            ascensos_metro.append(
                {"region": r, "equipo": row["equipo"], "motivo": row["_ascenso_motivo"]}
            )

    # Finalista bloqueado (plantel A en LF): lo reemplaza el siguiente del
    # ranking regional que no esté ya en Metro ni bloqueado.
    for r in REGIONES:
        if len(metro_grupos[r]) >= 8:
            continue
        for cand in (copas.get("ranking_regional") or {}).get(r) or []:
            if len(metro_grupos[r]) >= 8:
                break
            ck = cand["clave"]
            if ck in claves_metro or ck in bloqueados:
                continue
            row = by_clave.get(ck)
            if not row:
                continue
            row["_ascenso_motivo"] = (
                f"Reemplazo por finalista bloqueado ({r.title()}): "
                "siguiente en ranking regional"
            )
            metro_grupos[r].append(row)
            claves_metro.add(ck)
            ascensos_metro.append(
                {"region": r, "equipo": row["equipo"], "motivo": row["_ascenso_motivo"]}
            )

    # Validar 8 por región y sin duplicados
    for r in REGIONES:
        if len(metro_grupos[r]) != 8:
            raise SystemExit(
                f"Opción 2 Metro {r}: {len(metro_grupos[r])} equipos (esperado 8): "
                + ", ".join(e["equipo"] for e in metro_grupos[r])
            )
    if len(claves_metro) != 32:
        raise SystemExit(f"Opción 2 Metro: {len(claves_metro)} claves únicas (esperado 32)")

    # Equipos Metro O2 tipados
    equipos_metro_o2: List[dict] = []
    for r in REGIONES:
        for i, e in enumerate(metro_grupos[r], 1):
            sube = e.get("_fuente") not in (None, "METRO")
            equipos_metro_o2.append(
                {
                    "equipo": e["equipo"],
                    "clave": e["clave"],
                    "region": r,
                    "pos_region": i,
                    "region_pref": r,
                    "origen_2026": e.get("origen_2026") or e.get("_fuente") or "METRO",
                    "copa_label": e.get("copa_label") or "",
                    "zona_2026": e.get("zona_2026") or e.get("zona") or "",
                    "rank_global": e.get("rank_global"),
                    "rank_region": e.get("rank_region"),
                    "pj": e.get("pj"),
                    "g": e.get("g"),
                    "p": e.get("p"),
                    "pts": e.get("pts"),
                    "pct": e.get("pct"),
                    "detalle": (
                        "ascenso_finalista_regional"
                        if sube
                        else (e.get("detalle") or "permanece_metro")
                    ),
                    "ascenso_motivo": e.get("_ascenso_motivo") or "",
                    "fuente_opcion1": e.get("_fuente") or "METRO",
                    "nivel_2027": "METRO",
                    "status": "metro_f1_o2",
                    "grupo_label": f"Zona {r}",
                }
            )

    # Remanente → niveles por ranking regional (igual lógica O1)
    restantes = [e for e in pool if e["clave"] not in claves_metro]
    # Asegurar región_pref (overrides siempre ganan).
    for e in restantes:
        pref, ov = _pref_region_equipo(
            e.get("clave") or "", e.get("zona_2026") or e.get("zona") or ""
        )
        e["region_pref"] = pref
        if ov:
            e["region_override"] = ov
        else:
            e.pop("region_override", None)
        # Villa del Parque u otros Metro sin rank_global: al final de su región
        if e.get("rank_global") is None:
            e["rank_global"] = 10**6
            e["pct"] = e.get("pct") or 0.0
            e["pts"] = e.get("pts") or 0
            e["g"] = e.get("g") or 0

    por_reg: Dict[str, List[dict]] = {r: [] for r in REGIONES}
    for e in restantes:
        por_reg[e["region_pref"]].append(e)
    for r in REGIONES:
        por_reg[r].sort(key=_rank_key)
        for i, e in enumerate(por_reg[r], 1):
            e["rank_region"] = i

    # B/C/D: siempre 4×8. Si una región no llega a 24, se completa con el
    # excedente de otras (peores ranking) solo para cupo; el resto → E.
    # Overrides no se usan como donantes de cupo.
    n_full = 3  # B, C, D
    queues: Dict[str, List[dict]] = {r: list(por_reg[r]) for r in REGIONES}

    def _row_nivel(e: dict, letter: str, region: str, pos: int, migrado: bool = False) -> dict:
        return {
            "equipo": e["equipo"],
            "clave": e["clave"],
            "origen_2026": e.get("origen_2026") or e.get("_fuente"),
            "copa_label": e.get("copa_label") or "",
            "zona_2026": e.get("zona_2026") or "",
            "rank_copa": e.get("rank_copa"),
            "rank_global": e.get("rank_global"),
            "rank_region": e.get("rank_region"),
            "pj": e.get("pj"),
            "g": e.get("g"),
            "p": e.get("p"),
            "pts": e.get("pts"),
            "pct": e.get("pct"),
            "region": region,
            "region_pref": e.get("region_pref") or region,
            "region_override": e.get("region_override"),
            "pos_region": pos,
            "migrado_cupo": migrado,
            "nivel_2027": letter,
            "status": f"nivel_{letter.lower()}_o2",
            "fuente_opcion1": e.get("_fuente"),
            "es_equipo_b": bool(e.get("es_equipo_b")),
            "equipo_a_metro": e.get("equipo_a_metro") or "",
        }

    def _protegido_no_migra(e: dict) -> bool:
        ck = e.get("clave") or clave_equipo(e.get("equipo") or "")
        return bool(e.get("region_override")) or ck in REGION_OVERRIDES_2027

    niveles_o2: Dict[str, Any] = {
        "METRO": {
            "id": "METRO",
            "nombre": "Liga Metropolitana",
            "cupo": 32,
            "cupo_regional": 8,
            "formato": "4 regiones × 8",
            "n_equipos": 32,
            "por_region": {r: 8 for r in REGIONES},
            "equipos": equipos_metro_o2,
        }
    }

    for li in range(n_full):
        letter = NIVEL_LETTERS[li]
        equipos: List[dict] = []
        counts = {r: 0 for r in REGIONES}
        for r in REGIONES:
            take_n = min(CUPO_REGIONAL, len(queues[r]))
            chunk = queues[r][:take_n]
            queues[r] = queues[r][take_n:]
            for j, e in enumerate(chunk, 1):
                equipos.append(_row_nivel(e, letter, r, j, migrado=False))
            counts[r] = len(chunk)

        # Completar regiones cortas sin migrar overrides (p.ej. 9 de Julio SUR).
        while any(counts[r] < CUPO_REGIONAL for r in REGIONES):
            corta = next(r for r in REGIONES if counts[r] < CUPO_REGIONAL)
            donantes = [r for r in REGIONES if len(queues[r]) > 0]
            if not donantes:
                break
            donantes.sort(key=lambda rr: (len(queues[rr]), rr), reverse=True)
            elegido = None
            d_reg = None
            for d in donantes:
                for idx in range(len(queues[d]) - 1, -1, -1):
                    cand = queues[d][idx]
                    if _protegido_no_migra(cand):
                        continue
                    elegido = queues[d].pop(idx)
                    d_reg = d
                    break
                if elegido is not None:
                    break
            if elegido is None:
                break
            counts[corta] += 1
            equipos.append(
                _row_nivel(elegido, letter, corta, counts[corta], migrado=True)
            )

        # Ordenar por región / pos
        equipos.sort(
            key=lambda x: (
                REGIONES.index(x["region"]) if x["region"] in REGIONES else 99,
                x.get("pos_region") or 0,
            )
        )
        # Renumerar pos_region
        pos_c = {r: 0 for r in REGIONES}
        for e in equipos:
            pos_c[e["region"]] += 1
            e["pos_region"] = pos_c[e["region"]]

        detalle = " · ".join(f"{r} {counts[r]}" for r in REGIONES)
        niveles_o2[letter] = {
            "id": letter,
            "nombre": f"Nivel {letter}",
            "cupo": CUPO_NIVEL,
            "cupo_regional": CUPO_REGIONAL,
            "formato": f"4 regiones × 8 · {detalle}",
            "n_equipos": len(equipos),
            "por_region": counts,
            "equipos": equipos,
        }

    rem: List[dict] = []
    rem_c = {r: 0 for r in REGIONES}
    letter_rem = "E"
    for r in REGIONES:
        for j, e in enumerate(queues[r], 1):
            rem.append(_row_nivel(e, letter_rem, r, j, migrado=False))
        rem_c[r] = len(queues[r])
    if rem:
        detalle = " · ".join(f"{r} {rem_c[r]}" for r in REGIONES if rem_c[r])
        niveles_o2[letter_rem] = {
            "id": letter_rem,
            "nombre": f"Nivel {letter_rem}",
            "cupo": CUPO_NIVEL,
            "cupo_regional": CUPO_REGIONAL,
            "formato": f"Remanente Opción 2 (sin forzar 8) · {detalle}",
            "n_equipos": len(rem),
            "por_region": rem_c,
            "equipos": rem,
        }

    _aplicar_cadena_relleno_cupo(niveles_o2)
    _fusionar_e_en_d(niveles_o2)
    _marcar_finalistas(niveles_o2)

    total = sum(b["n_equipos"] for b in niveles_o2.values())
    return {
        "id": "opcion2",
        "nombre": "Liga Metropolitana 32 · Niveles B–D",
        "meta": {
            "total_equipos": total,
            "cupo_metro": 32,
            "nota": (
                "Primera Fase: Metro 32 en 4×8 = 24 que no clasificaron a Liga Federal + "
                "los 8 finalistas de las finales regionales de Copa Oro (2 por región). "
                "B y C 4×8; Nivel D de 43 equipos (Sur en 2 subzonas). "
                "Al finalizar Primera Fase: ver REGLAS (ascensos, descensos y cruces por nivel). "
                "Segunda Fase pendiente de desarrollo; finalistas de B → Metro 2028."
            ),
            "reglas": REGLAS_OPCION2,
            "ascensos_metro": ascensos_metro,
            "ascenso_estado": ascenso_info,
            "bloqueados_ascenso": [
                f"{x['equipo']} ({x['motivo']})"
                for x in ascenso_info
                if x["estado"] == "bloqueado"
            ],
            "finales_regionales": FINALES_REGIONALES_2026,
            "final_four": FINAL_FOUR_2026,
        },
        "niveles": niveles_o2,
    }


# Ajustes de región al absorber el Nivel E en el D (definición del Consejo).
AJUSTES_REGION_NIVEL_D: Dict[str, str] = {
    "JUVENCIA": "CENTRO",
    "ALL BOYS SAAVEDRA": "NORTE",
}
ZONAS_SUR_D = 2


def _fusionar_e_en_d(niveles: Dict[str, Any]) -> None:
    """
    El Nivel D absorbe al Nivel E (los equipos mantienen su región).
    Juvencia pasa a CENTRO y All Boys de Saavedra a NORTE. Sur queda en 2 zonas
    (serpentina por ranking global para que queden parejas).
    """
    d = niveles.get("D")
    e = niveles.get("E")
    if not d:
        return
    if e:
        for row in e.get("equipos") or []:
            row["nivel_2027"] = "D"
            row["status"] = "nivel_d_o2"
            row["origen_nivel"] = "E"
            d["equipos"].append(row)
        del niveles["E"]

    ajustes = {clave_equipo(k): v for k, v in AJUSTES_REGION_NIVEL_D.items()}
    for row in d["equipos"]:
        ck = row.get("clave") or clave_equipo(row.get("equipo") or "")
        nueva = ajustes.get(ck)
        if nueva and row.get("region") != nueva:
            row["region_pref"] = nueva
            row["region_override"] = nueva
            row["region"] = nueva
            row["migrado_cupo"] = False

    por: Dict[str, int] = {r: 0 for r in REGIONES}
    zonas: Dict[str, int] = {r: 1 for r in REGIONES}
    nuevos: List[dict] = []
    for r in REGIONES:
        miembros = sorted(
            [x for x in d["equipos"] if x.get("region") == r],
            key=lambda x: (x.get("rank_global") or 10**9, x.get("equipo") or ""),
        )
        por[r] = len(miembros)
        if r == "SUR" and len(miembros) > CUPO_REGIONAL + 1:
            zonas[r] = ZONAS_SUR_D
            serp = [[] for _ in range(ZONAS_SUR_D)]
            for i, row in enumerate(miembros):
                ciclo, off = divmod(i, ZONAS_SUR_D)
                z = off if ciclo % 2 == 0 else ZONAS_SUR_D - 1 - off
                serp[z].append(row)
            for z, grupo in enumerate(serp, 1):
                for j, row in enumerate(grupo, 1):
                    row["zona_d"] = f"{r.title()} · Zona {z}"
                    row["zona_d_idx"] = z
                    row["pos_zona"] = j
                    row["pos_region"] = j
                    nuevos.append(row)
        else:
            for j, row in enumerate(miembros, 1):
                row["zona_d"] = r.title()
                row["zona_d_idx"] = 1
                row["pos_zona"] = j
                row["pos_region"] = j
                nuevos.append(row)

    d["equipos"] = nuevos
    d["n_equipos"] = len(nuevos)
    d["por_region"] = por
    d["zonas_por_region"] = zonas
    d["cupo"] = len(nuevos)
    d["formato"] = (
        "4 regiones · Sur en 2 subzonas · "
        + " · ".join(f"{r} {por[r]}" + (" (2 zonas)" if zonas[r] > 1 else "") for r in REGIONES)
    )


def _marcar_finalistas(niveles: Dict[str, Any]) -> None:
    """Agrega `finalista_regional` (p.ej. "Copa Oro · Centro") a cada fila."""
    mapa: Dict[str, str] = {}
    for copa, regs in FINALES_REGIONALES_2026.items():
        label = {"ORO": "Copa Oro", "PLATA": "Copa Plata", "BRONCE": "Copa de Bronce"}[copa]
        for reg, info in regs.items():
            for nombre in info["finalistas"]:
                mapa[clave_equipo(nombre)] = f"{label} · {reg.title()}"
    for bloque in niveles.values():
        for e in bloque.get("equipos") or []:
            ck = e.get("clave") or clave_equipo(e.get("equipo") or "")
            e["finalista_regional"] = mapa.get(ck, "")


def _aplicar_cadena_relleno_cupo(niveles: Dict[str, Any]) -> None:
    """
    9 de Julio de Lanús queda en SUR.
    Si estaba (o hubiera estado) como relleno de cupo en otra región, ese lugar
    lo completa All Boys Saavedra; el lugar de All Boys lo toma Estrella de Boedo.
    """
    ck_a = clave_equipo("CLUB ATLETICO 9 DE JULIO DE LANUS")
    ck_b_opts = set(RELLENO_CUPO_CADENA) | {clave_equipo("ALL BOYS SAAVEDRA")}
    ck_c = clave_equipo("ESTRELLA DE BOEDO")

    def _ck(e: dict) -> str:
        return e.get("clave") or clave_equipo(e.get("equipo") or "")

    def _find(claves: set) -> Optional[Tuple[str, int, dict]]:
        for nk, bloque in niveles.items():
            if nk == "METRO":
                continue
            eqs = bloque.get("equipos") or []
            for i, e in enumerate(eqs):
                if _ck(e) in claves:
                    return nk, i, e
        return None

    def _renumerar(bloque: dict) -> None:
        eqs = bloque.get("equipos") or []
        eqs.sort(
            key=lambda x: (
                REGIONES.index(x["region"]) if x.get("region") in REGIONES else 99,
                x.get("rank_global") or 10**9,
                x.get("equipo") or "",
            )
        )
        pos_c = {r: 0 for r in REGIONES}
        por = {r: 0 for r in REGIONES}
        for e in eqs:
            r = e.get("region") or "CENTRO"
            pos_c[r] = pos_c.get(r, 0) + 1
            e["pos_region"] = pos_c[r]
            por[r] = por.get(r, 0) + 1
        bloque["equipos"] = eqs
        bloque["n_equipos"] = len(eqs)
        bloque["por_region"] = por

    loc_a = _find({ck_a, clave_equipo("9 DE JULIO DE LANUS")})
    loc_b = _find(ck_b_opts)
    loc_c = _find({ck_c})
    if not loc_a or not loc_b or not loc_c:
        return

    nk_a, i_a, row_a = loc_a
    nk_b, i_b, row_b = loc_b
    nk_c, i_c, row_c = loc_c

    a_mal = bool(row_a.get("migrado_cupo")) or (row_a.get("region") != "SUR")

    # Caso: A migrado (u otra región) → B toma ese slot; C toma el de B; A → SUR remanente.
    if a_mal:
        region_slot = row_a.get("region")
        # Quitar A del slot incorrecto e insertar B ahí.
        niveles[nk_a]["equipos"].pop(i_a)
        # Re-find B/C indices after pop if same list
        loc_b = _find(ck_b_opts)
        loc_c = _find({ck_c})
        if not loc_b or not loc_c:
            return
        nk_b, i_b, row_b = loc_b
        nk_c, i_c, row_c = loc_c

        b_region_orig = row_b.get("region")
        # Sacar B y C
        niveles[nk_b]["equipos"].pop(i_b)
        loc_c = _find({ck_c})
        if not loc_c:
            return
        nk_c, i_c, row_c = loc_c
        niveles[nk_c]["equipos"].pop(i_c)

        # B → slot que ocupaba A
        b_new = dict(row_b)
        b_new["region"] = region_slot
        b_new["region_pref"] = row_b.get("region_pref") or b_region_orig
        b_new["migrado_cupo"] = True
        b_new["nivel_2027"] = nk_a
        b_new["status"] = f"nivel_{nk_a.lower()}_o2"
        niveles[nk_a]["equipos"].append(b_new)

        # C → slot que ocupaba B
        c_new = dict(row_c)
        c_new["region"] = b_region_orig
        c_new["region_pref"] = "CENTRO"
        c_new["region_override"] = "CENTRO"
        c_new["migrado_cupo"] = False
        c_new["nivel_2027"] = nk_b
        c_new["status"] = f"nivel_{nk_b.lower()}_o2"
        niveles[nk_b]["equipos"].append(c_new)

        # A → SUR en remanente (E) o en su nivel si ya es remanente SUR
        a_new = dict(row_a)
        a_new["region"] = "SUR"
        a_new["region_pref"] = "SUR"
        a_new["region_override"] = "SUR"
        a_new["migrado_cupo"] = False
        letter_rem = "E" if "E" in niveles else nk_a
        if letter_rem not in niveles:
            niveles[letter_rem] = {
                "id": letter_rem,
                "nombre": f"Nivel {letter_rem}",
                "cupo": CUPO_NIVEL,
                "cupo_regional": CUPO_REGIONAL,
                "formato": "Remanente Opción 2",
                "n_equipos": 0,
                "por_region": {r: 0 for r in REGIONES},
                "equipos": [],
            }
        a_new["nivel_2027"] = letter_rem
        a_new["status"] = f"nivel_{letter_rem.lower()}_o2"
        niveles[letter_rem]["equipos"].append(a_new)

        for nk in {nk_a, nk_b, nk_c, letter_rem}:
            if nk in niveles:
                _renumerar(niveles[nk])
        return

    # Caso: A ya está bien en SUR. Si hubo otro migrado de cupo, B lo reemplaza
    # y C toma el lugar de B (cadena de relleno pedida).
    migrado = None
    for nk, bloque in niveles.items():
        if nk == "METRO":
            continue
        for i, e in enumerate(bloque.get("equipos") or []):
            if e.get("migrado_cupo") and _ck(e) not in ck_b_opts:
                migrado = (nk, i, e)
                break
        if migrado:
            break
    if not migrado:
        return

    nk_m, i_m, row_m = migrado
    region_slot = row_m.get("region")
    b_region_orig = row_b.get("region")

    # Sacar migrado, B y C
    niveles[nk_m]["equipos"].pop(i_m)
    loc_b = _find(ck_b_opts)
    loc_c = _find({ck_c})
    if not loc_b or not loc_c:
        return
    nk_b, i_b, row_b = loc_b
    niveles[nk_b]["equipos"].pop(i_b)
    loc_c = _find({ck_c})
    if not loc_c:
        return
    nk_c, i_c, row_c = loc_c
    niveles[nk_c]["equipos"].pop(i_c)

    # B → slot del migrado
    b_new = dict(row_b)
    b_new["region"] = region_slot
    b_new["migrado_cupo"] = True
    b_new["nivel_2027"] = nk_m
    b_new["status"] = f"nivel_{nk_m.lower()}_o2"
    niveles[nk_m]["equipos"].append(b_new)

    # C → lugar de B
    c_new = dict(row_c)
    c_new["region"] = b_region_orig
    c_new["region_pref"] = "CENTRO"
    c_new["region_override"] = "CENTRO"
    c_new["migrado_cupo"] = False
    c_new["nivel_2027"] = nk_b
    c_new["status"] = f"nivel_{nk_b.lower()}_o2"
    niveles[nk_b]["equipos"].append(c_new)

    # Migrado original vuelve a su región preferida en remanente E
    m_new = dict(row_m)
    m_new["region"] = m_new.get("region_pref") or m_new.get("region")
    m_new["migrado_cupo"] = False
    letter_rem = "E" if "E" in niveles else nk_m
    if letter_rem not in niveles:
        niveles[letter_rem] = {
            "id": letter_rem,
            "nombre": f"Nivel {letter_rem}",
            "equipos": [],
            "por_region": {r: 0 for r in REGIONES},
            "n_equipos": 0,
        }
    m_new["nivel_2027"] = letter_rem
    m_new["status"] = f"nivel_{letter_rem.lower()}_o2"
    # Evitar duplicar si ya está
    if not any(_ck(x) == _ck(m_new) for x in niveles[letter_rem]["equipos"]):
        niveles[letter_rem]["equipos"].append(m_new)

    for nk in {nk_m, nk_b, nk_c, letter_rem}:
        if nk in niveles:
            _renumerar(niveles[nk])




def calcular() -> dict:
    partidos, boxscores = _cargar()
    metro = armar_metro(partidos, boxscores)
    metro_claves = {
        e.get("clave") or clave_equipo(e.get("equipo") or "")
        for e in metro["liga_metropolitana"]
    }
    # Base regional B/C/D/E (armar_opcion2 sube 8 finalistas a Metro 32)
    copas = armar_niveles_copas(partidos, boxscores, metro_claves=metro_claves)
    opcion = armar_opcion2(metro, copas, partidos, boxscores)
    o_meta = opcion["meta"]
    niveles_out = opcion["niveles"]

    total = sum(b["n_equipos"] for b in niveles_out.values())
    payload = {
        "meta": {
            "fecha": date.today().isoformat(),
            "competencia": "Primera División / Mayores FeBAMBA",
            "alcance": "Primera Fase 2027 + movilidad",
            "formato": "Liga Metropolitana 32 + Niveles B–D",
            "total_equipos": total,
            "cupo_metro": 32,
            "cupo_nivel": CUPO_NIVEL,
            "cupo_regional": CUPO_REGIONAL,
            "reglas": REGLAS_OPCION2,
            "nota": o_meta["nota"],
            "ascensos_metro": o_meta["ascensos_metro"],
            "ascenso_estado": o_meta["ascenso_estado"],
            "bloqueados_ascenso": o_meta["bloqueados_ascenso"],
            "finales_regionales": o_meta["finales_regionales"],
            "final_four": o_meta["final_four"],
            "regiones": list(REGIONES),
            "equipos_b_copa": copas.get("equipos_b_marcados") or [],
            "fuentes": {
                "partidos": str(PARTIDOS_JSON.relative_to(ROOT)),
                "boxscores": str(BOXSCORES_JSON.relative_to(ROOT)),
                "finales_regionales": "GES comp. 2013 / cat. 5074 (relevado 15/12/2026)",
            },
            "conteos_metro": metro["conteos"],
            "conteos_copa": copas["por_copa"],
        },
        "liga_federal_2027": {
            "n": len(metro["liga_federal"]),
            "equipos": metro["liga_federal"],
            "nota": (
                "Clasificados a Liga Federal 2027 (no juegan Primera Fase FeBAMBA): "
                "16 de PLAY OFF 2 + 8 ganadores del cruce 17 a 32."
            ),
        },
        "cruces_17_a_32": metro["cruces_17_a_32"],
        "niveles": niveles_out,
        "ranking_copas": copas["ranking_global"],
        "ranking_regional": copas.get("ranking_regional") or {},
    }
    return payload


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=OUT_JSON)
    ap.add_argument("--detalle", type=Path, default=OUT_DETALLE)
    args = ap.parse_args()

    payload = calcular()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.detalle.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    args.out.write_text(texto, encoding="utf-8")
    args.detalle.write_text(texto, encoding="utf-8")

    meta = payload["meta"]
    print(f"Escrito {args.out}")
    print(f"Total equipos Primera Fase: {meta['total_equipos']}")
    for bloque in payload["niveles"].values():
        print(f"  {bloque['nombre']}: {bloque['n_equipos']}")
    print(f"Liga Federal 2027 (excluidos): {payload['liga_federal_2027']['n']}")
    print("Ascensos a Metro (finalistas regionales Copa Oro):")
    for a in meta["ascensos_metro"]:
        print(f"  {a['region']:7} {a['equipo']}  <- {a['motivo']}")
    for a in meta["ascenso_estado"]:
        if a["estado"] == "bloqueado":
            print(f"  BLOQUEADO {a['region']}: {a['equipo']} ({a['motivo']})")


if __name__ == "__main__":
    main()

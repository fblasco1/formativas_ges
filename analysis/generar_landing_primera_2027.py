# -*- coding: utf-8 -*-
"""
Landing pública: Propuesta de Competencias Primera División FeBAMBA 2027.

Formato elegido: Metro 32 (4×8) = 24 no-LF + 8 finalistas regionales de Copa Oro;
B/C 4×8 + D 43 (Sur en 2 subzonas); movilidad post–Primera Fase;
playoffs B–D; finalistas del Nivel B → Metro 2028; Prefederal 24 + 24.

  python analysis/generar_landing_primera_2027.py
  python analysis/generar_landing_primera_2027.py --recalcular
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NIVELES_JSON = ROOT / "data" / "niveles_primera_2027.json"
OUT_HTML = ROOT / "docs" / "propuesta_primera_2027.html"

DEFAULT_PROPUESTA_PASSWORD = "ConsejoPrimera2027"
AUTH_STORAGE_KEY = "febamba_propuesta_primera_2027_auth"

NIVEL_ORDER = ("METRO", "B", "C", "D", "E", "F", "G", "H")


def _password_sha256(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _cargar_niveles(*, recalcular: bool) -> dict:
    if recalcular:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from analysis.calcular_niveles_primera_2027 import calcular

        payload = calcular()
        NIVELES_JSON.parent.mkdir(parents=True, exist_ok=True)
        NIVELES_JSON.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return payload
    if not NIVELES_JSON.exists():
        raise SystemExit(
            f"Falta {NIVELES_JSON}. Corré con --recalcular o "
            "analysis/calcular_niveles_primera_2027.py."
        )
    with NIVELES_JSON.open(encoding="utf-8") as f:
        return json.load(f)


def _niveles_ui(niveles_raw: dict, *, metro_con_region: bool = False) -> list:
    niveles_ui = []
    for key in NIVEL_ORDER:
        bloque = (niveles_raw or {}).get(key)
        if not bloque:
            continue
        equipos = []
        for e in bloque.get("equipos") or []:
            if key == "METRO":
                origen = e.get("grupo_label") or (
                    "Metro · " + (e.get("detalle") or "").replace("_", " ")
                )
            else:
                origen = e.get("copa_label") or e.get("origen_2026") or ""
            equipos.append(
                {
                    "equipo": e.get("equipo") or "",
                    "origen": origen,
                    "zona": e.get("zona_2026") or "",
                    "zona_label": e.get("zona_label") or "",
                    "zona_idx": e.get("zona_idx"),
                    "region": e.get("region") or "",
                    "region_pref": e.get("region_pref") or "",
                    "region_override": e.get("region_override") or "",
                    "migrado_cupo": bool(e.get("migrado_cupo")),
                    "pos_region": e.get("pos_region"),
                    "pos_grupo": e.get("pos_grupo"),
                    "grupo": e.get("grupo"),
                    "grupo_orden": e.get("grupo_orden"),
                    "grupo_label": e.get("grupo_label") or "",
                    "rank_copa": e.get("rank_copa"),
                    "rank_global": e.get("rank_global"),
                    "rank_region": e.get("rank_region"),
                    "rank_zona": e.get("rank_zona"),
                    "pj": e.get("pj"),
                    "g": e.get("g"),
                    "p": e.get("p"),
                    "pts": e.get("pts"),
                    "pct": e.get("pct"),
                    "diff": e.get("diff"),
                    "detalle": e.get("detalle") or "",
                    "fuente_opcion1": e.get("fuente_opcion1") or "",
                    "finalista": e.get("finalista_regional") or "",
                    "ascenso_motivo": e.get("ascenso_motivo") or "",
                    "es_equipo_b": bool(e.get("es_equipo_b")),
                    "equipo_a_metro": e.get("equipo_a_metro") or "",
                    "zona_d": e.get("zona_d") or "",
                    "zona_d_idx": e.get("zona_d_idx"),
                    "pos_zona": e.get("pos_zona"),
                    "origen_nivel": e.get("origen_nivel") or "",
                }
            )
        # Orden: Metro por grupo; B con zonas por zona_idx; resto por región
        if key == "METRO" and any(e.get("grupo") for e in equipos):
            equipos.sort(key=lambda x: (x.get("grupo") or 99, x.get("pos_grupo") or 99))
        elif any(e.get("zona_idx") for e in equipos):
            equipos.sort(
                key=lambda x: (x.get("zona_idx") or 99, x.get("pos_region") or 99)
            )
        niveles_ui.append(
            {
                "id": key,
                "nombre": bloque.get("nombre") or key,
                "cupo": bloque.get("cupo"),
                "cupo_regional": bloque.get("cupo_regional"),
                "n_grupos": bloque.get("n_grupos") or bloque.get("n_zonas"),
                "formato": bloque.get("formato") or "",
                "por_region": bloque.get("por_region") or {},
                "zonas_por_region": bloque.get("zonas_por_region") or {},
                "n_equipos": bloque.get("n_equipos") or len(equipos),
                "metro_con_region": bool(metro_con_region and key == "METRO"),
                "tiene_zonas_ranking": bool(
                    key == "B" and any(e.get("zona_idx") for e in equipos)
                ),
                "equipos": equipos,
            }
        )
    return niveles_ui


def _reglas_ui(reglas: dict) -> dict:
    if not reglas:
        return {}
    pf = reglas.get("primera_fase") or {}
    af = reglas.get("al_finalizar_primera_fase") or {}
    bullets = []
    if pf:
        for k in ("metro", "nivel_b", "nivel_c", "nivel_d"):
            if pf.get(k):
                bullets.append(pf[k])
    if af:
        for k in ("metro", "nivel_b", "nivel_c", "nivel_d", "segunda_fase"):
            if af.get(k):
                bullets.append(af[k])
    for k in ("playoffs", "metro_2028", "prefederal"):
        if reglas.get(k):
            bullets.append(reglas[k])
    return {
        "id": reglas.get("id") or "",
        "nombre": reglas.get("nombre") or "",
        "bullets": bullets,
        "repechaje_cuadro": reglas.get("repechaje_cuadro") or [],
        "primera_fase": pf,
        "al_finalizar_primera_fase": af,
    }


# Destinos por puesto al cerrar Fase 1 (clase CSS: up / mid / play / down / tbd).


def _p(pid, pos, frm, to, destino, cls, stake, cruce=None, **extra):
    d = {
        "id": pid,
        "pos": pos,
        "from": frm,
        "to": to,
        "destino": destino,
        "cls": cls,
        "stake": stake,
    }
    if cruce:
        d["cruce"] = cruce
    d.update(extra)
    return d


ESQUEMA_FORMATO = {
    "titulo": "Esquema Fase 1 → Fase 2",
    "resumen": (
        "Fase 1: cómo se juega, calendario y cruces de cierre (tocá un cruce para pintar "
        "los puestos que lo juegan; el de abajo juega por ASCENSO, el de arriba por permanencia). "
        "Fase 2: la segunda mitad del año, cómo queda cada nivel y los Playoff."
    ),
    "fases": [
        {
            "id": "f1",
            "nombre": "Fase 1",
            "hint": "Marzo a julio · cierra antes del receso de invierno",
            "items": [
                "5/3 al 16/7 (con semana de reprogramación previa a las series)",
                "Zonas por región · 14 fechas (zonas de 8)",
                "Series 1-1-1 de ascenso y permanencia al cierre (lun · mié · vie)",
            ],
        },
        {
            "id": "f2",
            "nombre": "Fase 2",
            "hint": "Agosto a diciembre · Liga Metropolitana 48 + Playoff",
            "items": [
                "Liga Metropolitana – Prefederal: 48 equipos desde el 6/8",
                "Niveles B, C y D: fase regular + Playoff",
                "Un partido por semana; dobles solo en Playoff (lun · mié)",
                "Sin duelos de permanencia (chocan con los Playoff)",
            ],
        },
    ],
    "cruces": [
        {
            "id": "o2-prefederal",
            "fase": "f2",
            "titulo": "Prefederal directo",
            "formato": "Clasificación automática",
            "slots": ["m-14"],
            "nota": (
                "1º al 4º de cada región Metro (16) + 8 ganadores de la serie de permanencia "
                "= 24 de FeBAMBA, que se suman a los 24 que bajan de Liga Federal: Prefederal "
                "de 48. Si un equipo de FeBAMBA asciende a Liga Argentina desde Liga Federal "
                "en la primera mitad del año, se agrega un cupo 25 a Liga Metropolitana para "
                "completar los 48."
            ),
        },
        {
            "id": "o2-reclas-metro",
            "fase": "f2",
            "titulo": "Metro ↔ Nivel B",
            "formato": "3 partidos · 1-1-1 · misma región",
            "slots": ["m-56", "b-12"],
            "arriba": {
                "slot": "m-56",
                "label": "5º–6º Metro",
                "enjuego": "Juega por PERMANENCIA en Liga Metropolitana – Prefederal",
                "stake": "permanencia",
            },
            "abajo": {
                "slot": "b-12",
                "label": "1º–2º Nivel B",
                "enjuego": "Juega por ASCENSO a Liga Metropolitana – Prefederal",
                "stake": "ascenso",
            },
        },
        {
            "id": "o2-directo",
            "fase": "f2",
            "titulo": "Ascenso directo",
            "formato": "Automático",
            "slots": ["c-1", "d-1"],
            "nota": (
                "Nivel C: el 1º de cada región asciende directo a Nivel B. "
                "Nivel D: el 1º de cada región asciende a Nivel C; en Sur, los 1º de cada "
                "subzona se enfrentan por el ascenso."
            ),
        },
        {
            "id": "o2-perm-bc",
            "fase": "f2",
            "titulo": "Nivel B ↔ Nivel C",
            "formato": "3 partidos · 1-1-1 · misma región",
            "slots": ["b-45", "c-23"],
            "arriba": {
                "slot": "b-45",
                "label": "4º–5º Nivel B",
                "enjuego": "Juega por PERMANENCIA en B",
                "stake": "permanencia",
            },
            "abajo": {
                "slot": "c-23",
                "label": "2º–3º Nivel C",
                "enjuego": "Juega por ASCENSO a Nivel B",
                "stake": "ascenso",
            },
        },
        {
            "id": "o2-perm-cd",
            "fase": "f2",
            "titulo": "Nivel C ↔ Nivel D",
            "formato": "3 partidos · 1-1-1 · misma región",
            "slots": ["c-45", "d-23"],
            "arriba": {
                "slot": "c-45",
                "label": "4º–5º Nivel C",
                "enjuego": "Juega por PERMANENCIA en C",
                "stake": "permanencia",
            },
            "abajo": {
                "slot": "d-23",
                "label": "2º–3º Nivel D (Sur: mejor 2º de subzona y perdedor de la final)",
                "enjuego": "Juega por ASCENSO a Nivel C",
                "stake": "ascenso",
            },
        },
        {
            "id": "o2-desc",
            "fase": "f2",
            "titulo": "Descensos directos",
            "formato": "Automático",
            "slots": ["m-78", "b-68", "c-68"],
            "nota": (
                "7º–8º de Metro y 6º–8º de B y C descienden al nivel inmediato inferior. "
                "El Nivel D es el último: no tiene descenso."
            ),
        },
    ],
    "bloques": [
        {
            "nivel": "METRO",
            "titulo": "Liga Metropolitana",
            "unidad": "región",
            "puestos": [
                _p("m-14", "1º–4º", 1, 4, "Liga Metropolitana – Prefederal", "up", "ascenso", "o2-prefederal"),
                _p("m-56", "5º–6º", 5, 6, "Permanencia vs 1º–2º B", "play", "permanencia", "o2-reclas-metro"),
                _p("m-78", "7º–8º", 7, 8, "Descienden a Nivel B", "down", "descenso", "o2-desc"),
            ],
        },
        {
            "nivel": "B",
            "titulo": "Nivel B",
            "unidad": "región",
            "puestos": [
                _p("b-12", "1º–2º", 1, 2, "Vs Metro 5º–6º · por ASCENSO al Prefederal", "play", "ascenso", "o2-reclas-metro"),
                _p("b-3", "3º", 3, 3, "Mantiene Nivel B", "mid", "continua"),
                _p("b-45", "4º–5º", 4, 5, "Permanencia vs 2º–3º C", "play", "permanencia", "o2-perm-bc"),
                _p("b-68", "6º–8º", 6, 8, "Descienden a Nivel C", "down", "descenso", "o2-desc"),
            ],
        },
        {
            "nivel": "C",
            "titulo": "Nivel C",
            "unidad": "región",
            "puestos": [
                _p("c-1", "1º", 1, 1, "Asciende directo a Nivel B", "up", "ascenso", "o2-directo"),
                _p("c-23", "2º–3º", 2, 3, "Vs B 4º–5º · por ASCENSO", "play", "ascenso", "o2-perm-bc"),
                _p("c-45", "4º–5º", 4, 5, "Permanencia vs 2º–3º D", "play", "permanencia", "o2-perm-cd"),
                _p("c-68", "6º–8º", 6, 8, "Descienden a Nivel D", "down", "descenso", "o2-desc"),
            ],
        },
        {
            "nivel": "D",
            "titulo": "Nivel D",
            "unidad": "región / subzona",
            "max_pos": 9,
            "puestos": [
                _p(
                    "d-1", "1º", 1, 1,
                    "Asciende a Nivel C (Sur: final entre los 1º de cada subzona)",
                    "up", "ascenso", "o2-directo", zd_from=1, zd_to=1,
                ),
                _p(
                    "d-23", "2º–3º", 2, 3,
                    "Vs C 4º–5º · por ASCENSO (Sur: mejor 2º de subzona + perdedor de la final)",
                    "play", "ascenso", "o2-perm-cd", zd_from=2, zd_to=2,
                ),
                _p(
                    "d-rest", "4º–9º", 4, 9,
                    "Continúan en Nivel D (último nivel, sin descenso)",
                    "mid", "continua", zd_from=3, zd_to=9,
                ),
            ],
        },
    ],
}


def _fase2_pasos(nivel: str, por_region: dict) -> list:
    """Cómo queda cada nivel en Fase 2 (por región y en total)."""
    regs = ["NORTE", "CENTRO", "SUR", "OESTE"]

    def _fmt(fn):
        vals = {r: fn(int(por_region.get(r) or 0)) for r in regs}
        det = " · ".join(f"{r.title()} {vals[r]}" for r in regs)
        return f"{det} = {sum(vals.values())}"

    if nivel == "METRO":
        return [
            "Confirmados: 1º–4º → Liga Metropolitana – Prefederal.",
            "Serie de permanencia: 5º–6º vs 1º–2º de B (los ganadores quedan en el Prefederal).",
            "Bajan a Nivel B: 7º–8º.",
            "Queda en Prefederal (FeBAMBA): " + _fmt(lambda n: n - 2) + " + 24 de Liga Federal.",
        ]
    if nivel == "B":
        return [
            "Se mantiene: 3º.",
            "Llegan: 7º–8º de Metro y 1º de C (ascenso directo).",
            "Series: 1º–2º vs Metro 5º–6º (ascenso) y 4º–5º vs C 2º–3º (permanencia).",
            "Bajan a Nivel C: 6º–8º.",
            "Queda en Nivel B: " + _fmt(lambda n: n) + ".",
        ]
    if nivel == "C":
        return [
            "Asciende directo a B: 1º.",
            "Llegan: 6º–8º de B y 1º de D (ascenso).",
            "Series: 2º–3º vs B 4º–5º (ascenso) y 4º–5º vs D 2º–3º (permanencia).",
            "Bajan a Nivel D: 6º–8º.",
            "Queda en Nivel C: " + _fmt(lambda n: n) + ".",
        ]
    if nivel == "D":
        return [
            "Asciende a C: 1º (Sur: ganador de la final entre los 1º de cada subzona).",
            "Serie vs C 4º–5º: 2º–3º (Sur: mejor 2º de subzona y perdedor de la final).",
            "Llegan: 6º–8º de Nivel C. No hay descenso.",
            "Queda en Nivel D (se acomoda según disponibilidad): " + _fmt(lambda n: n + 2) + ".",
        ]
    return []


PLAYOFF_DESTINO = {
    "B": "Los 2 finalistas de cada región (8 en total) clasifican a Liga Metropolitana 2028.",
    "C": "Los 2 finalistas de cada región (8 en total) ascienden a Nivel B (propuesta).",
    "D": "Los 2 finalistas de cada región (8 en total) ascienden a Nivel C (propuesta).",
}


def _playoff_metro() -> dict:
    """Cuadro de la Liga Metropolitana – Prefederal (48 equipos, 2 llaves)."""
    llaves = ("Llave Norte–Oeste", "Llave Centro–Sur")
    nor_oe = ("Norte", "Oeste")
    cen_sur = ("Centro", "Sur")
    return {
        "nivel": "METRO",
        "titulo": "Playoff Liga Metropolitana – Prefederal",
        "lead": (
            "48 equipos en 4 zonas de 12. Se arman 2 llaves, Norte–Oeste y Centro–Sur. En cada una "
            "juegan los 8 que clasificaron por tabla (1º a 4º de cada zona) más los 8 ganadores del "
            "Play In (5º a 12º de cada zona). Las series de octavos, cuartos, semifinales y final de "
            "llave son a 3 juegos; la Superfinal es a juego único en cancha neutral."
        ),
        "destino": (
            "Liga Federal 2028: los 16 ganadores de octavos + los 8 ganadores del Playoff "
            "Reubicación (24)."
        ),
        "nota": "Play In a 1 juego en cancha del mejor ubicado. Series a 3 juegos: lunes y miércoles, viernes si hace falta.",
        "rondas": [
            {
                "id": "playin", "nombre": "Play In",
                "sub": "1 juego en cancha del mejor ubicado · 4 partidos por zona",
                "partidos": [
                    {"reg": "Cada zona de 12", "l": "5º vs 12º · 6º vs 11º", "v": "7º vs 10º · 8º vs 9º"},
                ],
            },
            {
                "id": "octavos", "nombre": "Octavos de final",
                "sub": "Series a 3 juegos · 8 series por llave",
                "partidos": [
                    {"reg": llaves[0], "l": "8 por tabla (1º–4º de Norte y Oeste)", "v": "8 ganadores del Play In"},
                    {"reg": llaves[1], "l": "8 por tabla (1º–4º de Centro y Sur)", "v": "8 ganadores del Play In"},
                ],
            },
            {
                "id": "cuartos", "nombre": "Cuartos de final",
                "sub": "Series a 3 juegos · 4 series por llave",
                "partidos": [
                    {"reg": llaves[0], "l": "8 ganadores de octavos", "v": "4 series"},
                    {"reg": llaves[1], "l": "8 ganadores de octavos", "v": "4 series"},
                ],
            },
            {
                "id": "semis", "nombre": "Semifinales de llave",
                "sub": "Series a 3 juegos · 2 series por llave",
                "partidos": [
                    {"reg": llaves[0], "l": "Ganador cuarto 1–2", "v": "Ganador cuarto 3–4"},
                    {"reg": llaves[1], "l": "Ganador cuarto 1–2", "v": "Ganador cuarto 3–4"},
                ],
            },
            {
                "id": "final", "nombre": "Final de llave",
                "sub": "Serie a 3 juegos",
                "partidos": [
                    {"reg": llaves[0], "l": "Ganador semifinal 1", "v": "Ganador semifinal 2"},
                    {"reg": llaves[1], "l": "Ganador semifinal 1", "v": "Ganador semifinal 2"},
                ],
            },
            {
                "id": "superfinal", "nombre": "SUPERFINAL",
                "sub": "Juego único en cancha neutral",
                "partidos": [{"reg": "", "l": "Campeón Norte–Oeste", "v": "Campeón Centro–Sur"}],
            },
            {
                "id": "reub", "nombre": "Playoff Reubicación",
                "sub": "Series a 3 juegos · perdedores de octavos (puestos 17 a 32)",
                "partidos": [
                    {"reg": llaves[0], "l": "8 perdedores de octavos", "v": "4 series · 4 ganadores"},
                    {"reg": llaves[1], "l": "8 perdedores de octavos", "v": "4 series · 4 ganadores"},
                ],
            },
        ],
    }


def _playoff_cuadros() -> list:
    """Cuadros de playoff de la Segunda Fase para los Niveles B, C y D.

    Los 4 mejores de cada región (en D Sur, los 2 mejores de cada subzona) juegan
    octavos y cuartos (final regional); los 4 campeones regionales, el Final Four.
    """
    regs = [("NORTE", "Norte"), ("CENTRO", "Centro"), ("SUR", "Sur"), ("OESTE", "Oeste")]
    out = [_playoff_metro()]
    for nivel in ("B", "C", "D"):
        octavos = []
        cuartos = []
        for rid, rn in regs:
            if nivel == "D" and rid == "SUR":
                octavos.append({"reg": rn, "l": "1º Subzona 1", "v": "2º Subzona 2"})
                octavos.append({"reg": rn, "l": "1º Subzona 2", "v": "2º Subzona 1"})
            else:
                octavos.append({"reg": rn, "l": f"1º {rn}", "v": f"4º {rn}"})
                octavos.append({"reg": rn, "l": f"2º {rn}", "v": f"3º {rn}"})
            cuartos.append(
                {
                    "reg": rn,
                    "l": f"Ganador octavos 1 · {rn}",
                    "v": f"Ganador octavos 2 · {rn}",
                    "final_regional": True,
                }
            )
        out.append(
            {
                "nivel": nivel,
                "titulo": f"Playoff Nivel {nivel}",
                "lead": (
                    "Los 4 mejores de cada región de la Segunda Fase"
                    + (" (en Sur, los 2 mejores de cada subzona)" if nivel == "D" else "")
                    + " juegan octavos y cuartos (final regional); los 4 campeones regionales "
                    "juegan el Final Four."
                ),
                "destino": PLAYOFF_DESTINO[nivel],
                "rondas": [
                    {
                        "id": "octavos",
                        "nombre": "Octavos de final",
                        "sub": "Por región · 8 partidos",
                        "partidos": octavos,
                    },
                    {
                        "id": "cuartos",
                        "nombre": "Cuartos de final · Final regional",
                        "sub": "Los 2 equipos de cada final regional son los finalistas",
                        "partidos": cuartos,
                    },
                    {
                        "id": "semis",
                        "nombre": "Semifinales · Final Four",
                        "sub": "Campeones regionales",
                        "partidos": [
                            {"reg": "", "l": "Campeón Sur", "v": "Campeón Centro"},
                            {"reg": "", "l": "Campeón Oeste", "v": "Campeón Norte"},
                        ],
                    },
                    {
                        "id": "final",
                        "nombre": "Final",
                        "sub": "Campeón del nivel",
                        "partidos": [
                            {"reg": "", "l": "Ganador semifinal 1", "v": "Ganador semifinal 2"}
                        ],
                    },
                ],
            }
        )
    return out


def _grupos_esquema(nivel_ui: dict, *, opcion_id: str) -> list:
    """Arma grupos/zonas/regiones con equipos ordenados para el esquema visual."""
    equipos = list(nivel_ui.get("equipos") or [])
    nid = nivel_ui.get("id")
    grupos: dict = {}

    def _bucket(key: str, label: str, e: dict, orden: int) -> None:
        if key not in grupos:
            grupos[key] = {"id": key, "label": label, "equipos": []}
        grupos[key]["equipos"].append(
            {
                "equipo": e.get("equipo") or "",
                "orden": orden,
                "es_equipo_b": bool(e.get("es_equipo_b")),
            }
        )

    if nid == "METRO":
        if opcion_id == "opcion2" or nivel_ui.get("metro_con_region"):
            for e in equipos:
                r = e.get("region") or "—"
                _bucket(r, f"Zona {r}", e, int(e.get("pos_region") or 99))
        else:
            for e in equipos:
                g = e.get("grupo") or e.get("grupo_label") or "—"
                key = str(g)
                label = e.get("grupo_label") or f"Grupo {g}"
                _bucket(key, label, e, int(e.get("pos_grupo") or e.get("pos_region") or 99))
    elif nivel_ui.get("tiene_zonas_ranking"):
        for e in equipos:
            zi = e.get("zona_idx") or 0
            _bucket(str(zi), e.get("zona_label") or f"Zona {zi}", e, int(e.get("pos_region") or 99))
    elif nid == "D" and any(e.get("zona_d") for e in equipos):
        zpr = nivel_ui.get("zonas_por_region") or {}
        ro = {"NORTE": 0, "CENTRO": 1, "SUR": 2, "OESTE": 3}
        for e in equipos:
            r = e.get("region") or "—"
            key = e.get("zona_d") or r
            _bucket(key, key, e, int(e.get("pos_zona") or e.get("pos_region") or 99))
            g = grupos[key]
            g["zd"] = (zpr.get(r) or 1) > 1
            g["sort"] = [ro.get(r, 9), int(e.get("zona_d_idx") or 1)]
    else:
        for e in equipos:
            r = e.get("region") or "—"
            _bucket(r, r, e, int(e.get("pos_region") or 99))

    out = []
    for g in grupos.values():
        g["equipos"].sort(key=lambda x: x["orden"])
        out.append(g)
    # Orden estable
    region_order = {"NORTE": 0, "CENTRO": 1, "SUR": 2, "OESTE": 3}

    def _gk(g):
        if g.get("sort"):
            return (0, g["sort"][0] * 10 + g["sort"][1])
        lab = g["label"]
        if lab in region_order or g["id"] in region_order:
            return (0, region_order.get(g["id"], region_order.get(lab, 9)))
        try:
            return (1, int("".join(c for c in str(g["id"]) if c.isdigit()) or 99))
        except ValueError:
            return (2, str(g["label"]))

    out.sort(key=_gk)
    return out


_DIAS_ES = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]

# Feriados 2027 (fuente: calendario oficial; los días no laborables turísticos de 2027
# todavía no fueron fijados por decreto y el traslado del 20/11 está por confirmarse).
FERIADOS_2027 = [
    ("2027-02-08", "Carnaval"),
    ("2027-02-09", "Carnaval"),
    ("2027-03-24", "Día de la Memoria"),
    ("2027-03-25", "Jueves Santo (no laborable)"),
    ("2027-03-26", "Viernes Santo"),
    ("2027-04-02", "Día de Malvinas"),
    ("2027-05-25", "Revolución de Mayo"),
    ("2027-06-20", "Paso a la Inmortalidad de Belgrano"),
    ("2027-06-21", "Güemes (trasladado del 17/6)"),
    ("2027-07-09", "Día de la Independencia"),
    ("2027-08-16", "San Martín (trasladado del 17/8)"),
    ("2027-10-11", "Diversidad Cultural (trasladado del 12/10)"),
    ("2027-11-20", "Soberanía Nacional (sábado; traslado a confirmar)"),
    ("2027-12-08", "Inmaculada Concepción"),
]
RECESO_INVIERNO_2027 = ("2027-07-19", "2027-07-30")

# Regla de la propuesta: máximo 1 partido por semana por equipo en fase regular.
# Dos partidos en la misma semana solo en series/playoff (lun · mié, vie si hace falta)
# y, por excepción, en pocas "semanas dobles" (mié o vie + domingo) que figuran marcadas.

# Fase 1: fechas 1 a 14 (zonas de 8) un partido por semana, viernes (mié 31/3 por Malvinas).
CAL_F1_FECHAS = [
    "2027-03-05", "2027-03-12", "2027-03-19", "2027-03-31", "2027-04-09", "2027-04-16",
    "2027-04-23", "2027-04-30", "2027-05-07", "2027-05-14", "2027-05-21", "2027-05-28",
    "2027-06-04", "2027-06-11",
]
# Semanas de reprogramación: siempre ANTES de las series/Playoff de cada nivel.
CAL_F1_REPROG_ABC = ("2027-06-21", "2027-06-25")   # Metro · B · C, antes de las series
CAL_F1_REPROG_D = ("2027-06-28", "2027-07-02")     # Nivel D, antes de la final de Sur
CAL_F1_SERIES_A = ["2027-06-28", "2027-06-30", "2027-07-02"]    # Metro↔B y B↔C (lun·mié·vie)
# Nivel D, zonas de 9 (fechas 15 a 18): dos semanas dobles (viernes + domingo).
CAL_F1_D9_EXTRA = ["2027-06-13", "2027-06-18", "2027-06-25", "2027-06-27"]
CAL_F1_FINAL_D = ["2027-07-05", "2027-07-07", "2027-07-08"]     # final D Sur (vie 9/7 feriado → jue 8)
CAL_F1_SERIES_C = ["2027-07-12", "2027-07-14", "2027-07-16"]    # C↔D (lun·mié·vie)

# Fase 2 (agosto a diciembre). Cada semana: (miércoles, viernes). Semana 16: solo miércoles
# (el sábado 20/11 es feriado con traslado a confirmar).
CAL_F2_SEMANAS = [
    ("2027-08-04", "2027-08-06"), ("2027-08-11", "2027-08-13"), ("2027-08-18", "2027-08-20"),
    ("2027-08-25", "2027-08-27"), ("2027-09-01", "2027-09-03"), ("2027-09-08", "2027-09-10"),
    ("2027-09-15", "2027-09-17"), ("2027-09-22", "2027-09-24"), ("2027-09-29", "2027-10-01"),
    ("2027-10-06", "2027-10-08"), ("2027-10-13", "2027-10-15"), ("2027-10-20", "2027-10-22"),
    ("2027-10-27", "2027-10-29"), ("2027-11-03", "2027-11-05"), ("2027-11-10", "2027-11-12"),
    ("2027-11-17", None),
]
# Semanas dobles (vie + domingo) para completar las 22 fechas de Liga Metropolitana y Nivel D (zonas de 11).
CAL_F2_DOBLES = {2, 4, 5, 7, 9, 11, 12, 14}
# Playoff / series: (lunes, miércoles, viernes si hace falta).
# Una sola semana de reprogramación (8 al 12/11), previa a todos los Playoff.
CAL_F2_REPROG = ("2027-11-08", "2027-11-12")
CAL_F2_PO_BC = [
    ("2027-11-15", "2027-11-17", "2027-11-19"), ("2027-11-22", "2027-11-24", "2027-11-26"),
    ("2027-11-29", "2027-12-01", "2027-12-03"), ("2027-12-06", "2027-12-09", "2027-12-10"),
]
CAL_F2_PO_D = CAL_F2_PO_BC
# Liga Metropolitana – Prefederal: Play In a 1 juego; luego series a 3 juegos por llave.
CAL_F2_PO_METRO = {
    "play_in": "2027-11-12",   # viernes, cierra la semana de reprogramación (lun a jue)
    "octavos": ("2027-11-15", "2027-11-17", "2027-11-19"),
    "cuartos": ("2027-11-22", "2027-11-24", "2027-11-26"),
    "reub": ("2027-11-22", "2027-11-24", "2027-11-26"),
    "semis": ("2027-11-29", "2027-12-01", "2027-12-03"),
    "final": ("2027-12-06", "2027-12-09", "2027-12-10"),
    "superfinal": "2027-12-15",
}


def _slots_f2(n_fechas: int, n_semanas: int, dobles: set) -> list:
    out: list = []
    for i, (mie, vie) in enumerate(CAL_F2_SEMANAS[:n_semanas], 1):
        if i in dobles and vie:
            dom = (date.fromisoformat(vie) + timedelta(days=2)).isoformat()
            out += [vie, dom]
        else:
            out.append(vie or mie)
    return out[:n_fechas]


def _cal_row(fecha: str, tipo: str, titulo: str, niveles: str = "", detalle: str = "",
             hasta: str | None = None) -> dict:
    d0 = date.fromisoformat(fecha)
    r = {
        "fecha": fecha,
        "dia": _DIAS_ES[d0.weekday()],
        "tipo": tipo,
        "titulo": titulo,
        "niveles": niveles,
        "detalle": detalle,
    }
    if hasta:
        r["hasta"] = hasta
        r["dia_hasta"] = _DIAS_ES[date.fromisoformat(hasta).weekday()]
    return r


def _fecha_larga(iso: str) -> str:
    d0 = date.fromisoformat(iso)
    return f"{d0.day}/{d0.month}"


def _calendario_2027(niveles_ui: list) -> dict:
    """Calendario tentativo 2027: Fase 1 (marzo–julio) y Fase 2 (agosto–noviembre)."""
    by_id = {n["id"]: n for n in niveles_ui}
    d_pr = (by_id.get("D") or {}).get("por_region") or {}
    regs = ("NORTE", "CENTRO", "SUR", "OESTE")

    # ---------------- Fase 1 ----------------
    f1: list = []
    for i, f in enumerate(CAL_F1_FECHAS, 1):
        det = ""
        if i == 1:
            det = "Inicio de la Primera Fase."
        elif i == 14:
            det = ("Cierra la fase regular de las zonas de 8 (Metro, B, C y D). "
                   "Zonas de 9 de D: semana doble, viernes 11 + domingo 13/6.")
        f1.append(_cal_row(f, "regular", f"Fecha {i}", "Metro · B · C · D", det))
    for n, f in enumerate(CAL_F1_D9_EXTRA, 15):
        det = ""
        if n == 17:
            det = "Semana doble: viernes 25/6 + domingo 27/6."
        if n == 18:
            det = "Cierra la fase regular del Nivel D (zonas de 9)."
        f1.append(_cal_row(f, "regular", f"Fecha {n}", "Nivel D (zonas de 9)", det))
    f1 += [
        _cal_row("2027-03-22", "libre", "Semana Santa · sin fecha", "",
                 "Feriados 24/3 y 26/3 y Jueves Santo 25/3.", hasta="2027-03-28"),
        _cal_row("2027-04-02", "libre", "Día de Malvinas · sin fecha", "",
                 "Fin de semana largo 2 al 4/4.", hasta="2027-04-04"),
        _cal_row("2027-05-25", "feriado", "Revolución de Mayo (martes)", "", "Sin partidos ese día."),
        _cal_row("2027-06-19", "feriado", "Fin de semana largo Belgrano/Güemes", "",
                 "Sin partidos sáb 19 a lun 21.", hasta="2027-06-21"),
        _cal_row("2027-07-09", "libre", "Día de la Independencia · sin fecha", "",
                 "Fin de semana largo 9 al 11/7.", hasta="2027-07-11"),
    ]
    for k, f in enumerate(CAL_F1_SERIES_A, 1):
        f1.append(_cal_row(
            f, "serie", f"Series 1-1-1 · partido {k}", "Metro ↔ B · B ↔ C",
            "Ascenso y permanencia: Metro 5º–6º vs B 1º–2º; B 4º–5º vs C 2º–3º."
            + (" Solo si hace falta." if k == 3 else "")))
    for k, f in enumerate(CAL_F1_FINAL_D, 1):
        f1.append(_cal_row(
            f, "serie", f"Final Nivel D Sur 1-1-1 · partido {k}", "Nivel D (Sur)",
            "Los 1º de cada subzona definen el ascenso a C; el perdedor juega la serie vs C."
            + (" Solo si hace falta (viernes 9/7 es feriado: se juega el jueves 8/7)." if k == 3 else "")))
    for k, f in enumerate(CAL_F1_SERIES_C, 1):
        f1.append(_cal_row(
            f, "serie", f"Series 1-1-1 · partido {k}", "C ↔ D",
            "Ascenso y permanencia: C 4º–5º vs D 2º–3º (Sur: mejor 2º y perdedor de la final)."
            + (" Solo si hace falta." if k == 3 else "")))
    f1.append(_cal_row(CAL_F1_REPROG_ABC[0], "reserva", "Semana de reprogramación", "Metro · B · C",
                       "Partidos suspendidos o postergados, antes de las series de ascenso y permanencia.",
                       hasta=CAL_F1_REPROG_ABC[1]))
    f1.append(_cal_row(CAL_F1_REPROG_D[0], "reserva", "Semana de reprogramación", "Nivel D",
                       "Partidos suspendidos o postergados, antes de la final de D Sur y las series C ↔ D.",
                       hasta=CAL_F1_REPROG_D[1]))
    f1.append(_cal_row(RECESO_INVIERNO_2027[0], "receso", "Receso de invierno (CABA)", "",
                       "La Provincia de Buenos Aires aún no publicó su calendario 2027.",
                       hasta=RECESO_INVIERNO_2027[1]))
    f1.sort(key=lambda r: (r["fecha"], r["tipo"]))

    # ---------------- Fase 2 ----------------
    por_fecha: dict = {}
    dobles_fechas = {d for i, (m, v) in enumerate(CAL_F2_SEMANAS, 1) if i in CAL_F2_DOBLES and v
                     for d in (v, (date.fromisoformat(v) + timedelta(days=2)).isoformat())}

    def _put(slots: list, etiqueta: str) -> None:
        for n, f in enumerate(slots, 1):
            por_fecha.setdefault(f, []).append(f"{etiqueta} · fecha {n}")

    s_metro = _slots_f2(22, 14, CAL_F2_DOBLES)
    s_bc = _slots_f2(14, 14, set())
    _put(s_metro, "Liga Metropolitana – Prefederal")
    _put(s_bc, "Niveles B y C")
    _put(s_metro, "Nivel D")
    f2: list = []
    for f, parts in por_fecha.items():
        det = ""
        if f == s_metro[0]:
            det = "Inicio de la Segunda Fase."
        if f in dobles_fechas:
            det = (det + " " if det else "") + (
                "Semana doble (viernes + domingo) para Liga Metropolitana y Nivel D: única forma de "
                "completar 22 fechas en el año.")
        f2.append(_cal_row(f, "regular", " · ".join(parts), "", det))

    def _trio(t: tuple, tit: str, niveles: str, det: str = "") -> dict:
        lun, mie, vie = t
        dia = lambda x: _DIAS_ES[date.fromisoformat(x).weekday()]
        dd = (f"{dia(lun)} {_fecha_larga(lun)} · {dia(mie)} {_fecha_larga(mie)} · "
              f"({dia(vie)} {_fecha_larga(vie)} si hace falta)")
        return _cal_row(lun, "playoff", tit, niveles, (det + " " if det else "") + dd, hasta=vie)

    nom = ["Octavos de final", "Cuartos de final · Final regional", "Semifinales · Final Four", "Final"]
    det_po = [
        "Por región: 1º vs 4º y 2º vs 3º.",
        "Los 2 finalistas de cada región ascienden.",
        "Campeones regionales: Sur–Centro y Oeste–Norte.",
        "Campeón de cada nivel.",
    ]
    for k in range(4):
        f2.append(_trio(CAL_F2_PO_BC[k], nom[k], "Nivel B · Nivel C", det_po[k]))
        f2.append(_trio(CAL_F2_PO_D[k], nom[k], "Nivel D", det_po[k]))
    f2 += [
        _cal_row(CAL_F2_PO_METRO["play_in"], "playoff", "Play In", "Liga Metropolitana",
                 "1 juego en cancha del mejor ubicado: 5º–12º de cada zona (5º vs 12º, 6º vs 11º, "
                 "7º vs 10º, 8º vs 9º). Pasan 4 por zona = 8 por llave. Si se posterga, sábado 13/11."),
        _trio(CAL_F2_PO_METRO["octavos"], "Octavos de final · series a 3 juegos", "Liga Metropolitana",
              "Llaves Norte–Oeste y Centro–Sur: 8 por tabla (1º–4º de cada zona) + 8 ganadores del "
              "Play In = 16 por llave."),
        _trio(CAL_F2_PO_METRO["cuartos"], "Cuartos de final · series a 3 juegos", "Liga Metropolitana"),
        _trio(CAL_F2_PO_METRO["reub"], "Playoff Reubicación · series a 3 juegos", "Liga Metropolitana",
              "Los 16 perdedores de octavos (8 por llave) definen los puestos 17 a 32; "
              "los 8 ganadores completan los 24 de Liga Federal 2028."),
        _trio(CAL_F2_PO_METRO["semis"], "Semifinales de llave · series a 3 juegos", "Liga Metropolitana"),
        _trio(CAL_F2_PO_METRO["final"], "Final de llave · series a 3 juegos", "Liga Metropolitana"),
        _cal_row(CAL_F2_PO_METRO["superfinal"], "playoff", "SUPERFINAL", "Liga Metropolitana",
                 "Juego único en cancha neutral: campeón Norte–Oeste vs campeón Centro–Sur."),
        _cal_row(CAL_F2_REPROG[0], "reserva", "Semana de reprogramación",
                 "Liga Metropolitana · B · C · D",
                 "Partidos suspendidos o postergados, antes del Play In y de los Playoff. "
                 "En Liga Metropolitana llega hasta el jueves 11/11: el viernes 12/11 se juega el Play In.",
                 hasta=CAL_F2_REPROG[1]),
        _cal_row("2027-08-16", "feriado", "San Martín (lunes)", "", "Sin partidos ese día."),
        _cal_row("2027-10-11", "feriado", "Diversidad Cultural (lunes)", "", "Sin partidos ese día."),
        _cal_row("2027-11-20", "feriado", "Soberanía Nacional (sábado)", "",
                 "Traslado a confirmar (viernes 19 o lunes 22)."),
        _cal_row("2027-12-08", "feriado", "Inmaculada Concepción (miércoles)", "",
                 "Los partidos de esa semana pasan a jueves 9/12."),
    ]
    f2.sort(key=lambda r: (r["fecha"], r["tipo"]))

    # ---------------- Formatos ----------------
    d_f1 = {r: int(d_pr.get(r) or 0) for r in regs}
    sur_f1 = d_f1.get("SUR", 0)
    sur_a, sur_b = (sur_f1 + 1) // 2, sur_f1 // 2
    d2 = {r: int(d_pr.get(r) or 0) + 2 for r in regs}
    sur2 = d2.get("SUR", 0)
    s2a, s2b = (sur2 + 1) // 2, sur2 // 2

    fase1 = {
        "titulo": "Cómo se juega la Fase 1",
        "lead": (
            "Del viernes 5/3 al viernes 16/7, con una semana de reprogramación antes de las series de cada nivel. "
            "Termina antes del receso de invierno (19 al 30/7)."
        ),
        "formatos": [
            {"nivel": "METRO", "titulo": "Metro · B · C",
             "items": ["4 zonas de 8 por nivel (una por región)",
                       "Todos contra todos, ida y vuelta: 14 fechas, una por semana (5/3 al 11/6)",
                       "Semana de reprogramación 21 al 25/6",
                       "Series de ascenso y permanencia 28/6 al 2/7 (lun · mié · vie si hace falta)"]},
            {"nivel": "D", "titulo": "Nivel D",
             "items": [f"Norte {d_f1['NORTE']} · Centro {d_f1['CENTRO']} · Sur {sur_a}+{sur_b} (2 subzonas) · Oeste {d_f1['OESTE']}",
                       "Zonas de 8: 14 fechas (hasta el 11/6)",
                       "Zonas de 9: 18 fechas; las fechas 15 a 18 se juegan en 2 semanas dobles "
                       "(vie 11 + dom 13/6 y vie 25 + dom 27/6)",
                       "Semana de reprogramación 28/6 al 2/7",
                       "Final de D Sur 5 al 8/7; series C ↔ D 12 al 16/7"]},
        ],
        "eventos": f1,
    }
    fase2 = {
        "titulo": "Cómo se juega la Fase 2",
        "lead": (
            "De agosto a diciembre. La Liga Metropolitana arranca el 6/8 (en 2026 arrancó el 19/8) "
            "para repartir la carga de partidos. No hay duelos de permanencia: ya se resolvieron al "
            "cierre de la Fase 1 y chocarían con los Playoff."
        ),
        "formatos": [
            {"nivel": "METRO", "titulo": "Liga Metropolitana – Prefederal · 48 equipos",
             "items": ["24 de FeBAMBA + 24 que bajan de Liga Federal",
                       "4 zonas de 12, ida y vuelta: 22 fechas (6/8 al 7/11), con 8 semanas dobles (vie + dom)",
                       "Reprogramación del 8 al 11/11 (lun a jue)",
                       "2 llaves: Norte–Oeste y Centro–Sur (24 equipos cada una)",
                       "Play In viernes 12/11: 1 juego en cancha del mejor ubicado (5º–12º de cada zona)",
                       "Por llave: 8 por tabla + 8 ganadores del Play In; octavos, cuartos, semis y "
                       "final a 3 juegos (15/11 al 10/12)",
                       "Superfinal: juego único en cancha neutral (miércoles 15/12)",
                       "Playoff Reubicación a 3 juegos: los 16 perdedores de octavos (22 al 26/11)",
                       "24 a Liga Federal 2028: 16 ganadores de octavos + 8 de la Reubicación"]},
            {"nivel": "B", "titulo": "Nivel B · 32 equipos",
             "items": ["4 zonas de 8, ida y vuelta: 14 fechas, una por semana (6/8 al 5/11)",
                       "Semana de reprogramación 8 al 12/11",
                       "Playoff entre los 4 mejores de cada región (15/11 al 10/12)",
                       "Finalistas → Liga Metropolitana 2028"]},
            {"nivel": "C", "titulo": "Nivel C · 32 equipos",
             "items": ["4 zonas de 8, ida y vuelta: 14 fechas, una por semana (6/8 al 5/11)",
                       "Semana de reprogramación 8 al 12/11",
                       "Playoff entre los 4 mejores de cada región (15/11 al 10/12)",
                       "Finalistas → Nivel B"]},
            {"nivel": "D", "titulo": f"Nivel D · {sum(d2.values())} equipos",
             "items": [f"Norte {d2['NORTE']} · Centro {d2['CENTRO']} · Sur {s2a}+{s2b} (2 subzonas) · Oeste {d2['OESTE']}",
                       "Ida y vuelta: zonas de 11 = 22 fechas (con 8 semanas dobles: vie + dom), de 10 = 20, de 9 = 18 (6/8 al 7/11)",
                       "Semana de reprogramación 8 al 12/11",
                       "Playoff: 4 mejores por región (Sur: 2 por subzona), 15/11 al 10/12",
                       "Finalistas → Nivel C"]},
        ],
        "eventos": f2,
    }
    return {
        "feriados": [{"fecha": f, "nombre": n} for f, n in FERIADOS_2027],
        "receso_invierno": {"desde": RECESO_INVIERNO_2027[0], "hasta": RECESO_INVIERNO_2027[1]},
        "nota": (
            "Fechas tentativas. Un partido por semana en fase regular; en las semanas dobles de Liga Metropolitana y "
            "Nivel D, miércoles o viernes + domingo; en series y Playoff lunes y "
            "miércoles (viernes si hace falta). Feriados 2027 según calendario oficial; los días no "
            "laborables turísticos 2027 aún no fueron fijados."
        ),
        "fase1": fase1,
        "fase2": fase2,
    }


def _esquema_ui(esquema: dict, niveles_ui: list, *, opcion_id: str) -> dict:
    by_id = {n["id"]: n for n in niveles_ui}
    bloques = []
    for b in esquema.get("bloques") or []:
        nui = by_id.get(b["nivel"]) or {}
        bloques.append(
            {
                **b,
                "n_equipos": nui.get("n_equipos") or 0,
                "grupos": _grupos_esquema(nui, opcion_id=opcion_id) if nui else [],
                "fase2_extra": {
                    "titulo": "Segunda Fase · cómo queda el nivel (por región)",
                    "pasos": _fase2_pasos(b["nivel"], nui.get("por_region") or {}),
                },
            }
        )
    return {
        "titulo": esquema.get("titulo") or "",
        "resumen": esquema.get("resumen") or "",
        "fases": esquema.get("fases") or [],
        "cruces": esquema.get("cruces") or [],
        "bloques": bloques,
        "playoffs": _playoff_cuadros(),
        "calendario": _calendario_2027(niveles_ui),
    }


def _finales_ui(meta: dict) -> dict:
    """Finales regionales + Final Four para la sección de finalistas."""
    fr = meta.get("finales_regionales") or {}
    label = {"ORO": "Copa Oro", "PLATA": "Copa Plata", "BRONCE": "Copa de Bronce"}
    copas = []
    for copa, regs in fr.items():
        copas.append(
            {
                "id": copa,
                "label": label.get(copa, copa),
                "sube_metro": copa == "ORO",
                "regiones": [
                    {
                        "region": reg,
                        "fase": info.get("fase") or "",
                        "fecha": info.get("fecha") or "",
                        "finalistas": info.get("finalistas") or [],
                    }
                    for reg, info in regs.items()
                ],
            }
        )
    return {
        "copas": copas,
        "final_four": meta.get("final_four") or {},
        "ascensos": meta.get("ascensos_metro") or [],
        "estado": meta.get("ascenso_estado") or [],
    }


def _payload_ui(raw: dict) -> dict:
    meta = raw.get("meta") or {}
    reglas = _reglas_ui(meta.get("reglas") or {})
    niveles_ui = _niveles_ui(raw.get("niveles") or {}, metro_con_region=True)

    lf = raw.get("liga_federal_2027") or raw.get("liga_federal_2026") or {}
    lf_equipos = [
        {
            "equipo": e.get("equipo") or "",
            "fase": e.get("fase_2026") or "",
            "detalle": (e.get("detalle") or "").replace("_", " "),
        }
        for e in (lf.get("equipos") or [])
    ]

    finales = _finales_ui(meta)
    opcion = {
        "id": "formato",
        "label": "Liga Metropolitana 32",
        "titulo": "Metro 32 (4×8) · Niveles B–D",
        "lead": (
            "Liga Metropolitana 32 en 4 regiones: los 24 que no clasificaron a Liga "
            "Federal más los 8 finalistas de las finales regionales de Copa Oro. "
            "Al cerrar la Primera Fase: Prefederal (24 + 24 de Liga Federal), reclasificación "
            "1-1-1, descensos y playoffs B–D; los finalistas del Nivel B ascienden a Metro 2028."
        ),
        "meta": {
            "total_equipos": meta.get("total_equipos") or 0,
            "cupo_metro": meta.get("cupo_metro") or 32,
            "nota": meta.get("nota") or "",
            "ascensos_metro": meta.get("ascensos_metro") or [],
            "bloqueados_ascenso": meta.get("bloqueados_ascenso") or [],
        },
        "reglas": reglas,
        "niveles": niveles_ui,
        "esquema": _esquema_ui(ESQUEMA_FORMATO, niveles_ui, opcion_id="opcion2"),
        "finales": finales,
    }

    return {
        "meta": {
            "fecha": meta.get("fecha") or "",
            "total_equipos": meta.get("total_equipos") or 0,
            "cupo_metro": meta.get("cupo_metro") or 32,
            "cupo_nivel": meta.get("cupo_nivel") or 32,
            "cupo_regional": meta.get("cupo_regional") or 8,
            "regiones": meta.get("regiones") or ["NORTE", "CENTRO", "SUR", "OESTE"],
            "reglas": reglas,
            "conteos_metro": meta.get("conteos_metro") or {},
            "conteos_copa": meta.get("conteos_copa") or {},
        },
        "opciones": [opcion],
        "niveles": niveles_ui,
        "finales": finales,
        "liga_federal": {
            "n": lf.get("n") or len(lf_equipos),
            "nota": lf.get("nota") or "",
            "equipos": lf_equipos,
        },
        "cruces_17_a_32": raw.get("cruces_17_a_32") or [],
    }


def generar(
    raw: dict,
    out: Path = OUT_HTML,
    *,
    password: str = DEFAULT_PROPUESTA_PASSWORD,
) -> Path:
    data = _payload_ui(raw)
    data_js = json.dumps(data, ensure_ascii=False)
    auth_hash = _password_sha256(password)
    total = data["meta"]["total_equipos"]
    n_niveles = len(data["niveles"])
    n_opciones = len(data.get("opciones") or [])

    html = (
        _HTML_TEMPLATE.replace("__TOTAL_EQUIPOS__", str(total))
        .replace("__N_NIVELES__", str(n_niveles))
        .replace("__N_OPCIONES__", str(n_opciones))
        .replace("__DATA_JS__", data_js)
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
  <title>FeBAMBA · Propuesta Primera División 2027</title>
  <meta name="description" content="Propuesta Primera División 2027: Liga Metropolitana 32 + Niveles B–D desde Copas Oro/Plata/Bronce."/>
  <meta name="robots" content="noindex,nofollow"/>
  <link rel="preconnect" href="https://fonts.googleapis.com"/>
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400;0,9..40,500;0,9..40,600;0,9..40,700;1,9..40,400&family=Outfit:wght@600;700;800&display=swap" rel="stylesheet"/>
  <style>
    :root {
      --bg: #e8eef6;
      --bg-deep: #0b1220;
      --paper: #ffffff;
      --ink: #0f172a;
      --muted: #64748b;
      --line: #d7e0ec;
      --brand: #0f766e;
      --brand-deep: #134e4a;
      --ok: #166534;
      --ok-bg: #dcfce7;
      --warn: #92400e;
      --warn-bg: #fef3c7;
      --bad: #991b1b;
      --bad-bg: #fee2e2;
      --metro: #0f766e;
      --nb: #1d4ed8;
      --nc: #7c3aed;
      --nd: #c2410c;
      --ne: #475569;
    }
    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      font-family: "DM Sans", "Segoe UI", system-ui, sans-serif;
      color: var(--ink);
      background:
        radial-gradient(1100px 480px at 8% -8%, rgba(15,118,110,.14), transparent 55%),
        radial-gradient(900px 420px at 92% 0%, rgba(14,165,233,.10), transparent 55%),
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

    .topnav {
      position: sticky; top: 0; z-index: 40;
      backdrop-filter: blur(10px);
      background: rgba(11,18,32,.88);
      border-bottom: 1px solid rgba(255,255,255,.08);
    }
    .topnav .inner {
      display: flex; align-items: center; justify-content: space-between;
      gap: 16px; padding: 12px 22px; max-width: 1280px; margin: 0 auto;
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

    .hero {
      background:
        linear-gradient(145deg, rgba(11,18,32,.94) 0%, rgba(19,78,74,.90) 48%, rgba(15,118,110,.84) 100%),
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
      background: radial-gradient(circle, rgba(45,212,191,.28), transparent 65%);
      pointer-events: none;
    }
    .hero .wrap { position: relative; z-index: 1; }
    .eyebrow {
      text-transform: uppercase; letter-spacing: .18em; font-size: 11px;
      font-weight: 700; color: #99f6e4; margin: 0 0 14px;
    }
    .brand-name {
      margin: 0 0 10px; font-size: clamp(2.2rem, 5vw, 3.4rem); font-weight: 800;
    }
    .hero h1 {
      margin: 0 0 14px; font-size: clamp(1.35rem, 3vw, 1.85rem); font-weight: 600;
      color: #e2e8f0; max-width: 34ch;
    }
    .lede {
      margin: 0 0 22px; max-width: 52ch; color: #cbd5e1; font-size: 1.05rem;
    }
    .cta-row { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 28px; }
    .btn {
      display: inline-flex; align-items: center; justify-content: center;
      padding: 11px 18px; border-radius: 10px; font-weight: 700; font-size: 14px;
      text-decoration: none; border: 1px solid transparent;
    }
    .btn-primary { background: #fff; color: var(--brand-deep); }
    .btn-ghost { background: transparent; color: #fff; border-color: rgba(255,255,255,.35); }
    .kpi-strip {
      display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px; max-width: 560px;
    }
    .kpi {
      background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.12);
      border-radius: 12px; padding: 12px 14px;
    }
    .kpi b { display: block; font-size: 1.45rem; font-family: Outfit, sans-serif; }
    .kpi span { font-size: 12px; color: #94a3b8; }

    .block { padding: 56px 0; }
    .block.alt { background: rgba(255,255,255,.55); }
    .sec-kicker {
      text-transform: uppercase; letter-spacing: .16em; font-size: 11px;
      font-weight: 700; color: var(--brand); margin: 0 0 8px;
    }
    .sec-title { margin: 0 0 10px; font-size: clamp(1.5rem, 3vw, 2rem); }
    .sec-lead { margin: 0 0 28px; color: var(--muted); max-width: 62ch; }

    .flow {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 14px;
    }
    .flow-card {
      background: var(--paper); border: 1px solid var(--line); border-radius: 14px;
      padding: 18px 16px;
    }
    .flow-card .tag {
      display: inline-block; font-size: 11px; font-weight: 700; letter-spacing: .06em;
      text-transform: uppercase; padding: 3px 8px; border-radius: 999px; margin-bottom: 8px;
    }
    .tag-metro { background: #ccfbf1; color: #115e59; }
    .tag-b { background: #dbeafe; color: #1e40af; }
    .tag-c { background: #ede9fe; color: #5b21b6; }
    .tag-d { background: #ffedd5; color: #9a3412; }
    .tag-e { background: #e2e8f0; color: #334155; }
    .tag-warn { background: var(--warn-bg); color: var(--warn); }
    .flow-card h3 { margin: 0 0 6px; font-size: 1.05rem; }
    .flow-card p, .flow-card li { margin: 0; font-size: 14px; color: var(--muted); }
    .flow-card ul { margin: 8px 0 0; padding-left: 18px; }
    .note {
      margin-top: 18px; padding: 12px 14px; border-radius: 10px;
      background: var(--warn-bg); color: var(--warn); font-size: 14px;
    }
    .reglas-box {
      margin-top: 22px; padding: 18px 20px; border-radius: 14px;
      background: var(--paper); border: 1px solid var(--line);
    }
    .reglas-box h3 {
      margin: 0 0 10px; font-size: 1rem; color: var(--ink);
    }
    .reglas-box ol {
      margin: 0; padding-left: 1.25rem; color: var(--muted); font-size: 14px;
      line-height: 1.45;
    }
    .reglas-box ol li { margin-bottom: 8px; }
    .reglas-box .cuadro {
      margin-top: 12px; font-size: 13px; color: var(--muted);
    }
    .reglas-box .cuadro code {
      font-family: ui-monospace, monospace; font-size: 12px;
      background: var(--bg); padding: 2px 6px; border-radius: 4px;
      margin-right: 4px;
    }

    .fase-tabs {
      display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 0 0 14px;
    }
    .fase-tab {
      text-align: left; border: 1px solid var(--line); background: var(--paper);
      border-radius: 14px; padding: 14px 16px; cursor: pointer; transition:
        border-color .15s, box-shadow .15s, transform .15s;
    }
    .fase-tab:hover { border-color: #99f6e4; transform: translateY(-1px); }
    .fase-tab.active {
      border-color: var(--brand); box-shadow: 0 0 0 3px rgba(15,118,110,.12);
      background: linear-gradient(180deg, #f0fdfa, #fff);
    }
    .fase-tab .ft-k { font-size: 11px; font-weight: 700; color: var(--brand); text-transform: uppercase; letter-spacing: .06em; }
    .fase-tab .ft-t { display: block; font-family: Outfit, sans-serif; font-size: 1.15rem; margin: 2px 0 4px; }
    .fase-tab .ft-h { margin: 0; color: var(--muted); font-size: 13px; }
    .fase-tab ul { margin: 8px 0 0; padding-left: 1.1rem; color: var(--muted); font-size: 12px; }
    .nivel-pills {
      display: flex; flex-wrap: wrap; gap: 8px; margin: 18px 0 14px;
    }
    .nivel-pill {
      border: 1px solid var(--line); background: var(--paper); border-radius: 999px;
      padding: 8px 16px; font-size: 14px; font-weight: 600; cursor: pointer; color: #334155;
      transition: border-color .15s, box-shadow .15s;
    }
    .nivel-pill:hover { border-color: #99f6e4; }
    .nivel-pill.active {
      border-color: var(--brand); color: var(--brand); background: #f0fdfa;
      box-shadow: 0 0 0 3px rgba(15,118,110,.12);
    }
    .nivel-pill.hot::after { content: " ●"; color: #ea580c; font-size: 10px; vertical-align: middle; }
    .esq-bloque.nv-hide, .po-card.nv-hide { display: none; }
    .esq-legend {
      display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px;
    }
    .esq-legend .leg {
      font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 999px;
      border: 1px solid var(--line);
    }
    .leg.up, .leg.ascenso { background: #ecfdf5; color: #047857; }
    .leg.play, .leg.permanencia { background: #fff7ed; color: #c2410c; }
    .leg.mid, .leg.continua { background: #f1f5f9; color: #475569; }
    .leg.down, .leg.descenso { background: #fef2f2; color: #b91c1c; }
    .leg.tbd { background: #f8fafc; color: #94a3b8; }

    .esq-cruces {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 10px; margin-bottom: 16px;
    }
    .esq-cruce {
      border: 1px solid var(--line); background: var(--paper); border-radius: 14px;
      padding: 12px 14px; cursor: pointer; text-align: left; transition:
        border-color .15s, box-shadow .15s, background .15s;
    }
    .esq-cruce:hover { border-color: #fdba74; }
    .esq-cruce.active {
      border-color: #ea580c; box-shadow: 0 0 0 3px rgba(234,88,12,.14);
      background: #fff7ed;
    }
    .esq-cruce .ec-t { font-family: Outfit, sans-serif; font-size: 1rem; margin: 0 0 4px; }
    .esq-cruce .ec-f { margin: 0; font-size: 12px; color: var(--muted); }
    .esq-vs {
      display: grid; grid-template-columns: 1fr auto 1fr; gap: 8px; margin-top: 10px;
      align-items: stretch;
    }
    .esq-side {
      border-radius: 10px; padding: 8px 10px; font-size: 12px; border: 1px solid var(--line);
    }
    .esq-side.ascenso { background: #ecfdf5; border-color: #6ee7b7; }
    .esq-side.permanencia { background: #fff7ed; border-color: #fdba74; }
    .esq-side strong { display: block; font-size: 12px; }
    .esq-side span { color: var(--muted); }
    .esq-vs-mid {
      display: flex; align-items: center; font-weight: 800; color: #ea580c; font-size: 12px;
    }
    .esq-detail {
      margin: 0 0 16px; padding: 12px 14px; border-radius: 12px;
      background: #0f172a; color: #e2e8f0; font-size: 13px;
      display: none;
    }
    .esq-detail.show { display: block; }
    .esq-detail b { color: #5eead4; }

    .esq-bloque {
      background: var(--paper); border: 1px solid var(--line); border-radius: 16px;
      padding: 16px; margin-bottom: 14px; transition: opacity .2s, filter .2s;
    }
    .esq-bloque.dim { opacity: .45; filter: grayscale(.25); }
    .esq-bloque.hot { opacity: 1; filter: none; box-shadow: 0 0 0 2px rgba(15,118,110,.2); }
    .esq-bloque-head {
      display: flex; flex-wrap: wrap; align-items: baseline; gap: 10px;
      margin-bottom: 10px;
    }
    .esq-bloque-head h3 { margin: 0; font-size: 1.05rem; }
    .esq-ladder {
      display: grid; gap: 6px; margin-bottom: 12px;
    }
    .esq-slot {
      display: grid; grid-template-columns: 72px 1fr auto; gap: 8px; align-items: center;
      border: 1px solid var(--line); border-radius: 10px; padding: 8px 10px;
      background: #f8fafc; cursor: pointer; transition: background .15s, border-color .15s, transform .15s;
      font-size: 13px;
    }
    .esq-slot:hover { transform: translateX(2px); }
    .esq-slot .sp { font-weight: 800; font-variant-numeric: tabular-nums; }
    .esq-slot .sd { color: var(--muted); }
    .esq-slot .sk {
      font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em;
      padding: 3px 7px; border-radius: 999px; border: 1px solid transparent;
    }
    .esq-slot.up, .esq-slot.ascenso { background: #ecfdf5; border-color: #a7f3d0; }
    .esq-slot.play, .esq-slot.permanencia { background: #fff7ed; border-color: #fed7aa; }
    .esq-slot.mid, .esq-slot.continua { background: #f8fafc; }
    .esq-slot.down, .esq-slot.descenso { background: #fef2f2; border-color: #fecaca; }
    .esq-slot.tbd { color: var(--muted); }
    .esq-slot .sk.ascenso { background: #d1fae5; color: #047857; }
    .esq-slot .sk.permanencia { background: #ffedd5; color: #c2410c; }
    .esq-slot .sk.continua { background: #e2e8f0; color: #475569; }
    .esq-slot .sk.descenso { background: #fee2e2; color: #b91c1c; }
    .esq-slot.on {
      outline: 2px solid #0f766e; outline-offset: 1px;
      box-shadow: 0 8px 20px -12px rgba(15,118,110,.55);
    }
    .esq-slot.pulse {
      animation: esqPulse .9s ease-in-out 1;
    }
    @keyframes esqPulse {
      0%, 100% { transform: scale(1); }
      50% { transform: scale(1.015); }
    }
    .esq-paint {
      display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px;
    }
    .esq-paint i {
      width: 22px; height: 22px; border-radius: 6px; display: inline-flex;
      align-items: center; justify-content: center; font-style: normal;
      font-size: 10px; font-weight: 800; border: 1px solid var(--line);
      background: #fff; color: var(--muted);
    }
    .esq-paint i.on-ascenso { background: #059669; color: #fff; border-color: #047857; }
    .esq-paint i.on-permanencia { background: #ea580c; color: #fff; border-color: #c2410c; }
    .esq-paint i.on-descenso { background: #dc2626; color: #fff; border-color: #b91c1c; }
    .esq-paint i.on-continua { background: #64748b; color: #fff; border-color: #475569; }
    .esq-paint i.on-up { background: #059669; color: #fff; border-color: #047857; }
    .esq-paint i.on-play { background: #ea580c; color: #fff; border-color: #c2410c; }
    .esq-paint i.on-mid { background: #64748b; color: #fff; }
    .esq-paint i.on-down { background: #dc2626; color: #fff; }

    .esq-grupos {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 8px;
    }
    .esq-grupo {
      border: 1px solid var(--line); border-radius: 12px; padding: 10px 12px;
      background: var(--bg);
    }
    .esq-grupo h4 {
      margin: 0 0 8px; font-size: 11px; text-transform: uppercase;
      letter-spacing: .04em; color: var(--muted);
    }
    .esq-grupo ol { margin: 0; padding: 0; list-style: none; font-size: 12.5px; }
    .esq-grupo li {
      display: grid; grid-template-columns: 22px 1fr; gap: 6px;
      padding: 2px 0; border-top: 1px solid var(--line);
    }
    .esq-grupo li:first-child { border-top: 0; }
    .esq-grupo .pos {
      font-weight: 700; color: var(--muted); font-variant-numeric: tabular-nums;
    }
    .esq-grupo li.hi-ascenso .pos { color: #047857; }
    .esq-grupo li.hi-permanencia .pos { color: #c2410c; }
    .esq-grupo li.hi-descenso .pos { color: #b91c1c; }
    .esq-grupo li.hi-ascenso,
    .esq-grupo li.hi-permanencia,
    .esq-grupo li.hi-descenso,
    .esq-grupo li.hi-continua {
      background: rgba(15,118,110,.06); border-radius: 6px; padding-left: 4px;
    }
    .esq-extra {
      margin-top: 10px; padding: 10px 12px; border-radius: 10px;
      background: #eff6ff; border: 1px solid #bfdbfe; font-size: 12.5px;
    }
    .esq-extra h4 { margin: 0 0 6px; font-size: 12px; color: #1d4ed8; }
    .esq-extra ol { margin: 0; padding-left: 1.2rem; color: var(--muted); }
    .esq-f1-only { display: none; }
    .esq-view-f1 .esq-f1-only { display: block; }
    .esq-f2-only { display: none; }
    .esq-view-f2 .esq-f2-only { display: block; }
    .esq-view-f1 .esq-slot.oculto-f1 { display: none; }
    .esq-view-f2 .esq-grupos-wrap { display: none; }
    #esq-cruces.is-hidden, #esq-legend.is-hidden { display: none; }
    .cal-panel { margin: 36px 0 18px; }
    .cal-head h3 { margin: 0 0 4px; font-size: 20px; }
    .cal-head p { margin: 0 0 12px; color: var(--muted); font-size: 13.5px; }
    .cal-formatos {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 12px; margin-bottom: 14px;
    }
    .cal-fmt {
      background: var(--paper); border: 1px solid var(--line); border-radius: 14px; padding: 12px 14px;
    }
    .cal-fmt h4 { margin: 0 0 6px; font-size: 14px; }
    .cal-fmt ul { margin: 0; padding-left: 1.1rem; color: var(--muted); font-size: 12.5px; }
    .cal-fmt li { margin-bottom: 3px; }
    .cal-wrap {
      background: var(--paper); border: 1px solid var(--line); border-radius: 14px;
      overflow: auto; max-height: 520px;
    }
    .cal-table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
    .cal-table th {
      position: sticky; top: 0; background: #f1f5f9; text-align: left; padding: 8px 10px;
      font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: #475569;
    }
    .cal-table td { padding: 6px 10px; border-top: 1px solid var(--line); vertical-align: top; }
    .cal-table td.cal-d { white-space: nowrap; font-weight: 600; }
    .cal-table td.cal-n { color: var(--muted); }
    .cal-table tr.cal-mes td {
      background: #e2e8f0; font-weight: 700; font-size: 11.5px; text-transform: uppercase;
      letter-spacing: .05em; color: #334155;
    }
    .cal-table tr.t-feriado td, .cal-table tr.t-libre td { background: #f8fafc; color: #64748b; }
    .cal-table tr.t-receso td { background: #dbeafe; color: #1e3a8a; font-weight: 600; }
    .cal-table tr.t-serie td { background: #fff7ed; }
    .cal-table tr.t-serie td.cal-t { color: #c2410c; font-weight: 600; }
    .cal-table tr.t-playoff td { background: #ecfdf5; }
    .cal-table tr.t-playoff td.cal-t { color: #047857; font-weight: 600; }
    .cal-table tr.t-reserva td { color: #64748b; font-style: italic; }
    .cal-nota { margin: 8px 0 0; font-size: 12px; color: var(--muted); }
    .esq-playoffs { margin-top: 28px; }
    .esq-playoffs.is-hidden { display: none; }
    .po-head h3 { font-family: var(--font-display, inherit); margin: 0 0 4px; font-size: 20px; }
    .po-head p { margin: 0 0 14px; color: var(--muted); font-size: 13.5px; }
    .po-card {
      background: var(--paper); border: 1px solid var(--line); border-radius: 16px;
      padding: 16px 18px; margin-bottom: 18px;
    }
    .po-card h4 { margin: 0 0 4px; font-size: 16px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
    .po-lead { margin: 0 0 6px; font-size: 13px; color: var(--muted); }
    .po-dest {
      display: inline-block; margin: 0 0 12px; padding: 4px 10px; border-radius: 999px;
      background: #dcfce7; color: #166534; font-size: 12px; font-weight: 600;
    }
    .po-bracket {
      display: grid; grid-template-columns: repeat(4, minmax(170px, 1fr));
      gap: 14px; overflow-x: auto; align-items: stretch;
    }
    .po-round { display: flex; flex-direction: column; gap: 8px; min-width: 170px; }
    .po-round > h5 { margin: 0; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; color: #1d4ed8; }
    .po-round > small { color: var(--muted); font-size: 11px; margin-top: -4px; }
    .po-matches { display: flex; flex-direction: column; justify-content: space-around; gap: 8px; flex: 1; }
    .po-match {
      border: 1px solid var(--line); border-radius: 10px; background: #f8fafc;
      font-size: 12.5px; overflow: hidden;
    }
    .po-match .po-reg {
      display: block; padding: 2px 8px; font-size: 10.5px; font-weight: 700; letter-spacing: .04em;
      text-transform: uppercase; background: #e2e8f0; color: #334155;
    }
    .po-match.fin-reg-m .po-reg { background: #dcfce7; color: #166534; }
    .po-match .po-t { display: block; padding: 5px 8px; }
    .po-match .po-t + .po-t { border-top: 1px dashed var(--line); }
    .po-note { margin: 10px 0 0; font-size: 12px; color: var(--muted); }
    @media (max-width: 760px) { .po-bracket { grid-template-columns: repeat(4, 200px); } }

    .tag-fin { background: #dcfce7; color: #166534; }
    .fin-metro {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
      gap: 12px; margin-bottom: 14px;
    }
    .fin-reg {
      background: var(--paper); border: 1px solid var(--line); border-radius: 14px;
      padding: 14px 16px;
    }
    .fin-reg h4 {
      margin: 0 0 8px; font-size: 12px; letter-spacing: .06em; color: var(--brand);
      text-transform: uppercase;
    }
    .fin-reg ul { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; }
    .fin-reg li {
      border-radius: 10px; padding: 8px 10px; font-size: 13px; display: grid; gap: 2px;
      border: 1px solid #a7f3d0; background: #ecfdf5;
    }
    .fin-reg li span { color: var(--muted); font-size: 12px; }
    .fin-reg li.bad { background: #fef2f2; border-color: #fecaca; }
    .fin-reg li.bad strong { text-decoration: line-through; color: #991b1b; }
    .fin-reg li.rep { background: #fff7ed; border-color: #fed7aa; }
    .fin-alert {
      margin-bottom: 18px; padding: 12px 14px; border-radius: 12px;
      background: var(--warn-bg); color: var(--warn); font-size: 14px;
    }
    .fin-sub { margin: 18px 0 10px; font-size: 1rem; }
    .fin-copas {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px;
    }
    .fin-copa {
      background: var(--paper); border: 1px solid var(--line); border-radius: 14px; padding: 14px 16px;
    }
    .fin-copa h4 { margin: 0 0 8px; font-size: 14px; display: flex; gap: 8px; align-items: center; }
    .fin-row {
      display: grid; grid-template-columns: 92px 1fr auto; gap: 8px; align-items: baseline;
      padding: 6px 0; border-top: 1px solid var(--line); font-size: 13px;
    }
    .fin-row:first-of-type { border-top: 0; }
    .fin-row .fr-reg { font-weight: 700; color: var(--muted); font-size: 11px; text-transform: uppercase; }
    .fin-row .fr-teams em { color: var(--muted); font-style: normal; font-size: 11px; padding: 0 4px; }
    .fin-row .fr-fase { color: var(--muted); font-size: 11px; white-space: nowrap; }

    .dual {
      display: grid; grid-template-columns: 1fr 1fr; gap: 16px;
    }
    .panel {
      background: var(--paper); border: 1px solid var(--line); border-radius: 14px;
      padding: 18px;
    }
    .panel h3 { margin: 0 0 8px; font-size: 1.05rem; }
    .panel p, .panel li { font-size: 14px; color: var(--muted); }
    .panel ul { margin: 8px 0 0; padding-left: 18px; }

    .tabs {
      display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px;
    }
    .tabs button {
      border: 1px solid var(--line); background: var(--paper); color: var(--ink);
      border-radius: 999px; padding: 8px 14px; font: inherit; font-weight: 600;
      font-size: 13px; cursor: pointer;
    }
    .tabs button.active {
      background: var(--bg-deep); color: #fff; border-color: var(--bg-deep);
    }
    .opt-tabs {
      display: flex; flex-wrap: wrap; gap: 10px; margin: 0 0 22px;
    }
    .opt-tabs button {
      border: 1px solid rgba(255,255,255,.28); background: rgba(255,255,255,.08);
      color: #e2e8f0; border-radius: 12px; padding: 12px 16px; font: inherit;
      font-weight: 700; font-size: 14px; cursor: pointer; text-align: left;
      min-width: min(260px, 100%);
    }
    .opt-tabs button small {
      display: block; font-weight: 500; font-size: 12px; color: #94a3b8; margin-top: 4px;
    }
    .opt-tabs button.active {
      background: #fff; color: var(--brand-deep); border-color: #fff;
    }
    .opt-tabs button.active small { color: #64748b; }
    .opt-banner {
      margin: 0 0 18px; padding: 12px 14px; border-radius: 10px;
      background: #ecfeff; color: #155e75; font-size: 14px;
    }
    .table-wrap {
      overflow: auto; background: var(--paper); border: 1px solid var(--line);
      border-radius: 14px;
    }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { padding: 10px 12px; text-align: left; border-bottom: 1px solid var(--line); }
    th {
      position: sticky; top: 0; background: #f8fafc; font-size: 11px;
      text-transform: uppercase; letter-spacing: .04em; color: var(--muted);
    }
    tr:last-child td { border-bottom: 0; }
    .num { text-align: right; font-variant-numeric: tabular-nums; }
    .muted { color: var(--muted); }
    .nivel-head {
      display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between;
      gap: 8px; margin-bottom: 12px;
    }
    .nivel-head h3 { margin: 0; }
    .nivel-head p { margin: 0; color: var(--muted); font-size: 14px; }

    .gate {
      position: fixed; inset: 0; z-index: 10000;
      display: flex; align-items: center; justify-content: center;
      background: linear-gradient(160deg, #0b1220 0%, #134e4a 55%, #0f766e 120%);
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

    @media (max-width: 800px) {
      .dual { grid-template-columns: 1fr; }
      .kpi-strip { grid-template-columns: 1fr; max-width: 280px; }
      .topnav nav { display: none; }
      .fase-tabs { grid-template-columns: 1fr; }
      .esq-vs { grid-template-columns: 1fr; }
      .esq-vs-mid { justify-content: center; }
    }
  </style>
</head>
<body class="is-locked">
  <div class="gate" id="gate" role="dialog" aria-modal="true" aria-labelledby="gate-title">
    <div class="gate-card">
      <h2 id="gate-title">Acceso restringido</h2>
      <p>Ingresá la contraseña para ver la propuesta Primera División 2027.</p>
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
      <span class="logo">FeBAMBA · Primera</span>
      <nav>
        <a href="#formato">Formato</a>
        <a href="#finalistas">Finalistas</a>
        <a href="#esquema">Esquema F1–F2</a>
        <a href="#armado">Armado</a>
        <a href="#niveles">Niveles</a>
        <a href="#lf">Liga Federal</a>
      </nav>
    </div>
  </div>

  <header class="hero">
    <div class="wrap">
      <p class="eyebrow">Federación de Básquetbol del Área Metropolitana de Buenos Aires</p>
      <p class="brand-name">FeBAMBA 2027</p>
      <h1>Propuesta de competencias de Primera División</h1>
      <p class="lede">
        Liga Metropolitana de 32 equipos (4 regiones × 8) y Niveles B a D.
        Los 8 finalistas de las finales regionales de Copa Oro ascienden a Liga Metropolitana.
      </p>
      <div class="cta-row">
        <a class="btn btn-primary" href="#finalistas">Ver finalistas regionales</a>
        <a class="btn btn-ghost" href="#esquema">Esquema F1–F2</a>
        <a class="btn btn-ghost" href="#niveles">Ver listas</a>
      </div>
      <div class="kpi-strip">
        <div class="kpi"><b id="kpi-total">__TOTAL_EQUIPOS__</b><span>Equipos en Primera Fase</span></div>
        <div class="kpi"><b id="kpi-niveles">__N_NIVELES__</b><span>Niveles (Metro + B…)</span></div>
        <div class="kpi"><b id="kpi-finalistas">8</b><span>Finalistas → Metro</span></div>
      </div>
    </div>
  </header>

  <section class="block" id="formato">
    <div class="wrap">
      <p class="sec-kicker">Formato 2027 · Primera Fase</p>
      <h2 class="sec-title" id="fmt-title">Metro + niveles regionales</h2>
      <p class="sec-lead" id="fmt-lead"></p>
      <div class="opt-banner" id="opt-banner" hidden></div>
      <div class="flow" id="flow-cards"></div>
      <div class="reglas-box" id="reglas-box"></div>
    </div>
  </section>

  <section class="block alt" id="finalistas">
    <div class="wrap-wide">
      <p class="sec-kicker">Finales regionales 2026</p>
      <h2 class="sec-title">Finalistas que ascienden a Liga Metropolitana</h2>
      <p class="sec-lead" id="fin-lead"></p>
      <div class="fin-metro" id="fin-metro"></div>
      <div class="fin-alert" id="fin-alert" hidden></div>
      <h3 class="fin-sub">Todas las finales regionales</h3>
      <div class="fin-copas" id="fin-copas"></div>
      <h3 class="fin-sub">Final Four</h3>
      <div class="fin-copas" id="fin-ff"></div>
    </div>
  </section>

  <section class="block" id="esquema">
    <div class="wrap-wide">
      <p class="sec-kicker">Clasificación interactiva</p>
      <h2 class="sec-title" id="esq-title">Esquema Fase 1 → Fase 2</h2>
      <p class="sec-lead" id="esq-lead"></p>
      <div class="fase-tabs" id="fase-tabs" role="tablist" aria-label="Fases"></div>
      <div class="esq-legend" id="esq-legend">
        <span class="leg ascenso">Por ASCENSO</span>
        <span class="leg permanencia">Por PERMANENCIA</span>
        <span class="leg continua">Continúa / directo</span>
        <span class="leg descenso">Desciende</span>
      </div>
      <div class="esq-cruces" id="esq-cruces"></div>
      <div class="esq-detail" id="esq-detail"></div>
      <div class="nivel-pills" id="esq-nivel-tabs" role="tablist" aria-label="Niveles"></div>
      <div id="esq-host" class="esq-view-f1"></div>
      <div id="esq-playoffs" class="esq-playoffs is-hidden"></div>
      <div id="esq-cal" class="cal-panel"></div>
    </div>
  </section>

  <section class="block alt" id="armado">
    <div class="wrap">
      <p class="sec-kicker">Criterio de armado</p>
      <h2 class="sec-title">De dónde sale cada lista</h2>
      <div class="dual">
        <div class="panel">
          <span class="tag tag-metro">Liga Metropolitana</span>
          <h3 id="armado-metro-title">Metro</h3>
          <p id="armado-metro-p"></p>
          <ul id="armado-metro-stats"></ul>
        </div>
        <div class="panel">
          <span class="tag tag-b">Niveles inferiores</span>
          <h3 id="armado-niveles-title">Ranking · zonas</h3>
          <p id="armado-niveles-p"></p>
          <ul id="armado-copa-stats"></ul>
        </div>
      </div>
    </div>
  </section>

  <section class="block" id="niveles">
    <div class="wrap-wide">
      <p class="sec-kicker">Listas 2027</p>
      <h2 class="sec-title">Equipos por nivel · Primera Fase</h2>
      <p class="sec-lead" id="niveles-lead">
        Elegí un nivel para ver el listado proyectado desde el rendimiento 2026.
      </p>
      <div class="tabs" id="nivel-tabs" role="tablist"></div>
      <div class="nivel-head">
        <h3 id="nivel-title">—</h3>
        <p id="nivel-sub">—</p>
      </div>
      <div class="table-wrap">
        <table>
          <thead id="nivel-thead"></thead>
          <tbody id="nivel-tbody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section class="block alt" id="lf">
    <div class="wrap-wide">
      <p class="sec-kicker">Fuera de Primera Fase</p>
      <h2 class="sec-title">Clasificados a Liga Federal 2027</h2>
      <p class="sec-lead" id="lf-lead"></p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Equipo</th>
              <th>Vía</th>
              <th>Fase 2026</th>
            </tr>
          </thead>
          <tbody id="lf-tbody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <footer class="block">
    <div class="wrap">
      <p class="muted" style="margin:0;font-size:13px">
        FeBAMBA · Propuesta Primera División 2027 · datos al <span id="meta-fecha">—</span>.
        Documento de trabajo interno.
      </p>
    </div>
  </footer>
  </div><!-- #site -->

<script>
const DATA = __DATA_JS__;
let optIdx = 0;
let nivelIdx = 0;

function activeOpt() {
  const ops = DATA.opciones || [];
  return ops[optIdx] || { niveles: DATA.niveles || [], meta: DATA.meta || {}, titulo: "", lead: "" };
}
function nivelesActivos() {
  return activeOpt().niveles || [];
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  })[c]);
}
function pct(v) {
  if (v == null || v === "") return "—";
  return (Number(v) * 100).toFixed(1) + "%";
}
function tagClass(id) {
  if (id === "METRO") return "tag-metro";
  if (id === "B") return "tag-b";
  if (id === "C") return "tag-c";
  if (id === "D") return "tag-d";
  return "tag-e";
}

function renderOptTabs() {
  const host = document.getElementById("opt-tabs");
  if (host) host.innerHTML = "";
}

function renderFlow() {
  const op = activeOpt();
  const niveles = nivelesActivos();
  document.getElementById("fmt-title").textContent = op.titulo || "Formato";
  document.getElementById("fmt-lead").textContent = op.lead || "";
  const banner = document.getElementById("opt-banner");
  if (op.meta && (op.meta.ascensos_metro || []).length) {
    banner.hidden = false;
    const bl = (op.meta.bloqueados_ascenso || []).map(x => esc(x)).join(" · ");
    banner.innerHTML = `<strong>Ascensos a Metro.</strong> Los 8 finalistas de las finales regionales de Copa Oro suben a Liga Metropolitana.` +
      (bl ? ` <strong>Bloqueado:</strong> ${bl}.` : "");
  } else {
    banner.hidden = true;
    banner.innerHTML = "";
  }

  const cupoMetro = (op.meta && op.meta.cupo_metro) || DATA.meta.cupo_metro || 24;
  document.getElementById("kpi-total").textContent = String((op.meta && op.meta.total_equipos) || DATA.meta.total_equipos || "—");
  document.getElementById("kpi-niveles").textContent = String(niveles.length);
  const kf = document.getElementById("kpi-finalistas");
  if (kf) kf.textContent = String(((op.meta && op.meta.ascensos_metro) || []).length);

  const host = document.getElementById("flow-cards");
  const cards = niveles.map(n => {
    let cupo = n.cupo;
    if (cupo == null) {
      if (n.id === "METRO") cupo = cupoMetro;
      else cupo = DATA.meta.cupo_nivel || 32;
    }
    const fmt = n.formato || (n.id === "METRO" ? "Liga Metropolitana" : "zonas × 8");
    const reg = n.por_region && Object.keys(n.por_region).length
      ? Object.keys(n.por_region).map(r => `${r} ${n.por_region[r]}`).join(" · ")
      : "";
    return `<div class="flow-card">
      <span class="tag ${tagClass(n.id)}">${esc(n.nombre)}</span>
      <h3>${n.n_equipos} equipos</h3>
      <p>${cupo != null ? `Cupo: ${cupo}. ` : ""}${esc(fmt)}</p>
      ${reg ? `<p style="margin-top:6px">${esc(reg)}</p>` : ""}
    </div>`;
  });
  host.innerHTML = cards.join("");

  const rb = document.getElementById("reglas-box");
  const reglas = op.reglas || {};
  const bullets = reglas.bullets || [];
  if (bullets.length) {
    const titulo = "Formato y movilidad · Primera Fase";
    const cuadro = (reglas.repechaje_cuadro || []).length
      ? `<p class="cuadro"><strong>Cuadro Repechaje Prefederal:</strong> ${
          (reglas.repechaje_cuadro || []).map(x => `<code>${esc(x)}</code>`).join(" ")
        }</p>`
      : "";
    rb.innerHTML = `<h3>${esc(titulo)}</h3>
      <ol>${bullets.map(t => `<li>${esc(t)}</li>`).join("")}</ol>${cuadro}`;
  } else {
    rb.innerHTML = "";
  }
}

let esqFase = "f1";
let esqCruce = null;
let esqNivel = "METRO";

function stakeLabel(s) {
  if (s === "ascenso") return "Por ASCENSO";
  if (s === "permanencia") return "Por PERMANENCIA";
  if (s === "descenso") return "Desciende";
  if (s === "continua") return "Continúa";
  return "";
}

function slotMatchesPos(slot, orden, zd) {
  let a = Number(slot.from || 0);
  let b = Number(slot.to || 0);
  if (zd && slot.zd_from != null) { a = Number(slot.zd_from); b = Number(slot.zd_to); }
  if (!a && !b) return false;
  return orden >= a && orden <= b;
}

// Puestos que cubren una posición; en Fase 2 con un cruce activo se prioriza el puesto "caliente".
function slotFor(bloque, ord, zd, hotSlots) {
  const cands = ((bloque && bloque.puestos) || []).filter(p => slotMatchesPos(p, ord, zd));
  if (!cands.length) return null;
  if (esqFase === "f1" && hotSlots && hotSlots.size) {
    const hot = cands.find(p => hotSlots.has(p.id));
    if (hot) return hot;
  }
  return cands.find(p => !p.oculto_f1) || cands[0];
}

function activeCruce(esq) {
  return (esq.cruces || []).find(c => c.id === esqCruce) || null;
}

function paintEsquema() {
  const op = activeOpt();
  const esq = op.esquema || {};
  const cruce = activeCruce(esq);
  const host = document.getElementById("esq-host");
  host.classList.toggle("esq-view-f1", esqFase === "f1");
  host.classList.toggle("esq-view-f2", esqFase === "f2");
  const crucesHost = document.getElementById("esq-cruces");
  crucesHost.classList.toggle("is-hidden", esqFase !== "f1");
  const legend = document.getElementById("esq-legend");
  if (legend) legend.classList.toggle("is-hidden", esqFase !== "f1");
  const poHost = document.getElementById("esq-playoffs");
  if (poHost) poHost.classList.toggle("is-hidden", esqFase !== "f2");
  renderCalendario(esq);

  document.querySelectorAll("#fase-tabs .fase-tab").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.fase === esqFase);
  });
  document.querySelectorAll("#esq-cruces .esq-cruce").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.cruce === esqCruce);
  });

  const detail = document.getElementById("esq-detail");
  if (esqFase === "f1" && cruce) {
    let html = `<b>${esc(cruce.titulo)}</b> · ${esc(cruce.formato || "")}`;
    if (cruce.abajo && cruce.arriba) {
      html += `<div style="margin-top:8px">Arriba: <b>${esc(cruce.arriba.label)}</b> — ${esc(cruce.arriba.enjuego)}. `;
      html += `Abajo: <b>${esc(cruce.abajo.label)}</b> — ${esc(cruce.abajo.enjuego)}.</div>`;
    } else if (cruce.nota) {
      html += `<div style="margin-top:8px">${esc(cruce.nota)}</div>`;
    }
    detail.innerHTML = html;
    detail.classList.add("show");
  } else {
    detail.classList.remove("show");
    detail.innerHTML = esqFase === "f1"
      ? "Elegí un cruce de cierre de la Fase 1 para pintar los puestos que lo juegan."
      : "";
    if (esqFase === "f1") detail.classList.add("show");
  }

  const hotSlots = new Set((cruce && cruce.slots) || []);
  const hotNiveles = new Set();
  (esq.bloques || []).forEach(b => {
    (b.puestos || []).forEach(p => {
      if (hotSlots.has(p.id)) hotNiveles.add(b.nivel);
    });
  });

  const tabsHost = document.getElementById("esq-nivel-tabs");
  if (tabsHost) {
    const items = (esq.bloques || []).map(b => ({ id: b.nivel, label: b.titulo }));
    tabsHost.innerHTML = items.map(it => `
      <button type="button" role="tab" class="nivel-pill ${it.id === esqNivel ? "active" : ""} ${esqFase === "f1" && cruce && hotNiveles.has(it.id) ? "hot" : ""}"
              data-nivel="${esc(it.id)}">${esc(it.label)}</button>`).join("");
    tabsHost.querySelectorAll(".nivel-pill").forEach(btn => {
      btn.addEventListener("click", () => {
        esqNivel = btn.dataset.nivel;
        paintEsquema();
      });
    });
  }
  document.querySelectorAll(".esq-bloque, .po-card").forEach(el => {
    el.classList.toggle("nv-hide", el.dataset.nivel !== esqNivel);
  });

  document.querySelectorAll(".esq-bloque").forEach(el => {
    const niv = el.dataset.nivel;
    const dim = esqFase === "f1" && cruce && !hotNiveles.has(niv);
    el.classList.toggle("dim", !!dim);
    el.classList.toggle("hot", !!(esqFase === "f1" && cruce && hotNiveles.has(niv)));
  });

  document.querySelectorAll(".esq-slot").forEach(el => {
    const id = el.dataset.slot;
    const on = esqFase === "f1" && hotSlots.has(id);
    el.classList.toggle("on", on);
    el.classList.toggle("pulse", on);
  });

  document.querySelectorAll(".esq-grupo li[data-ord]").forEach(li => {
    li.className = "";
    const ord = Number(li.dataset.ord);
    const bloque = (esq.bloques || []).find(b => b.nivel === li.dataset.nivel);
    if (!bloque) return;
    const slot = slotFor(bloque, ord, li.dataset.zd === "1", hotSlots);
    if (!slot) return;
    if (esqFase === "f1" && cruce && hotSlots.has(slot.id)) {
      li.classList.add("hi-" + (slot.stake || slot.cls || "continua"));
    }
  });

  // Pintar chips 1–8 según slots activos
  document.querySelectorAll(".esq-paint").forEach(paint => {
    const nivel = paint.dataset.nivel;
    const bloque = (esq.bloques || []).find(b => b.nivel === nivel);
    paint.querySelectorAll("i").forEach(chip => {
      chip.className = "";
      const ord = Number(chip.dataset.ord);
      const slot = slotFor(bloque, ord, false, hotSlots);
      if (!slot) return;
      if (esqFase === "f1" && !cruce) {
        chip.classList.add("on-" + (slot.cls || "mid"));
        chip.title = `${ord}º · ${slot.destino || ""}`;
      } else if (esqFase === "f1" && cruce && hotSlots.has(slot.id)) {
        chip.classList.add("on-" + (slot.stake || slot.cls || "continua"));
        chip.title = `${ord}º · ${stakeLabel(slot.stake) || slot.destino || ""}`;
      } else {
        chip.title = `${ord}º`;
      }
    });
  });
}

const MESES_ES = ["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"];

function fmtDM(iso) {
  const p = iso.split("-");
  return `${Number(p[2])}/${Number(p[1])}`;
}

function renderCalendario(esq) {
  const host = document.getElementById("esq-cal");
  if (!host) return;
  const cal = esq.calendario;
  if (!cal) { host.innerHTML = ""; return; }
  const fase = esqFase === "f2" ? cal.fase2 : cal.fase1;
  const fmts = (fase.formatos || []).map(f => `
    <div class="cal-fmt">
      <h4><span class="tag ${tagClass(f.nivel === "CIERRE" ? "X" : f.nivel)}">${esc(f.titulo)}</span></h4>
      <ul>${(f.items || []).map(t => `<li>${esc(t)}</li>`).join("")}</ul>
    </div>`).join("");
  let mesActual = -1;
  const rows = (fase.eventos || []).map(e => {
    const m = Number(e.fecha.split("-")[1]) - 1;
    let pre = "";
    if (m !== mesActual) {
      mesActual = m;
      pre = `<tr class="cal-mes"><td colspan="3">${esc(MESES_ES[m])} 2027</td></tr>`;
    }
    const fechaTxt = e.hasta
      ? `${esc(e.dia)} ${fmtDM(e.fecha)} al ${esc(e.dia_hasta)} ${fmtDM(e.hasta)}`
      : `${esc(e.dia)} ${fmtDM(e.fecha)}`;
    const det = e.detalle ? `<br><span class="cal-n">${esc(e.detalle)}</span>` : "";
    return pre + `<tr class="t-${esc(e.tipo)}">
      <td class="cal-d">${fechaTxt}</td>
      <td class="cal-t">${esc(e.titulo)}${det}</td>
      <td class="cal-n">${esc(e.niveles || "")}</td>
    </tr>`;
  }).join("");
  host.innerHTML = `
    <div class="cal-head">
      <h3>${esc(fase.titulo)}</h3>
      <p>${esc(fase.lead)}</p>
    </div>
    <div class="cal-formatos">${fmts}</div>
    <div class="cal-wrap">
      <table class="cal-table">
        <thead><tr><th>Fecha</th><th>Qué se juega</th><th>Niveles</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    <p class="cal-nota">${esc(cal.nota || "")}</p>`;
}

function renderPlayoffs(esq) {
  const host = document.getElementById("esq-playoffs");
  if (!host) return;
  const cuadros = esq.playoffs || [];
  if (!cuadros.length) { host.innerHTML = ""; return; }
  const match = (m, r) => `<div class="po-match ${m.final_regional ? "fin-reg-m" : ""}">
      ${m.reg ? `<span class="po-reg">${esc(m.reg)}${m.final_regional ? " · final regional" : ""}</span>` : ""}
      <span class="po-t">${esc(m.l)}</span>
      <span class="po-t">${esc(m.v)}</span>
    </div>`;
  host.innerHTML = `<div class="po-head">
      <h3>Segunda Fase · Playoffs por nivel</h3>
      <p>Liga Metropolitana – Prefederal y Niveles B, C y D. Cada llave se juega en una semana (lunes y miércoles; viernes si hace falta). Niveles B, C y D: 15/11 al 10/12. Liga Metropolitana: Play In 12/11, llaves del 15/11 al 10/12 y Superfinal el 15/12.</p>
    </div>` + cuadros.map(c => `
    <div class="po-card" data-nivel="${esc(c.nivel)}">
      <h4><span class="tag ${tagClass(c.nivel)}">${c.nivel === "METRO" ? "Liga Metropolitana" : "Nivel " + esc(c.nivel)}</span> ${esc(c.titulo)}</h4>
      <p class="po-lead">${esc(c.lead)}</p>
      <span class="po-dest">${esc(c.destino)}</span>
      <div class="po-bracket">
        ${(c.rondas || []).map(r => `<div class="po-round">
          <h5>${esc(r.nombre)}</h5>
          <small>${esc(r.sub || "")}</small>
          <div class="po-matches">${(r.partidos || []).map(m => match(m, r)).join("")}</div>
        </div>`).join("")}
      </div>
      <p class="po-note">${esc(c.nota || "Los 4 mejores de cada región; cruces del Final Four como en 2026 (Sur–Centro y Oeste–Norte). Series a 3 juegos: lunes y miércoles, viernes si hace falta.")}</p>
    </div>`).join("");
}

function renderEsquema() {
  const op = activeOpt();
  const esq = op.esquema || {};
  renderPlayoffs(esq);
  document.getElementById("esq-title").textContent = esq.titulo || "Esquema Fase 1 → Fase 2";
  document.getElementById("esq-lead").textContent = esq.resumen || "";

  const tabs = document.getElementById("fase-tabs");
  tabs.innerHTML = (esq.fases || []).map(f => `
    <button type="button" class="fase-tab ${f.id === esqFase ? "active" : ""}" data-fase="${esc(f.id)}">
      <span class="ft-k">${f.id === "f1" ? "Paso 1" : "Paso 2"}</span>
      <span class="ft-t">${esc(f.nombre)}</span>
      <p class="ft-h">${esc(f.hint || "")}</p>
      <ul>${(f.items || []).slice(0, 3).map(t => `<li>${esc(t)}</li>`).join("")}</ul>
    </button>`).join("");
  tabs.querySelectorAll(".fase-tab").forEach(btn => {
    btn.addEventListener("click", () => {
      esqFase = btn.dataset.fase;
      if (esqFase === "f2") esqCruce = null;
      paintEsquema();
    });
  });

  const crucesHost = document.getElementById("esq-cruces");
  crucesHost.innerHTML = (esq.cruces || []).map(c => {
    const vs = (c.arriba && c.abajo) ? `
      <div class="esq-vs">
        <div class="esq-side ${esc(c.arriba.stake || "")}">
          <strong>${esc(c.arriba.label)}</strong>
          <span>${esc(c.arriba.enjuego)}</span>
        </div>
        <div class="esq-vs-mid">VS</div>
        <div class="esq-side ${esc(c.abajo.stake || "")}">
          <strong>${esc(c.abajo.label)}</strong>
          <span>${esc(c.abajo.enjuego)}</span>
        </div>
      </div>` : (c.nota ? `<p class="ec-f" style="margin-top:8px">${esc(c.nota)}</p>` : "");
    return `<button type="button" class="esq-cruce" data-cruce="${esc(c.id)}">
      <p class="ec-t">${esc(c.titulo)}</p>
      <p class="ec-f">${esc(c.formato || "")}</p>
      ${vs}
    </button>`;
  }).join("");
  crucesHost.querySelectorAll(".esq-cruce").forEach(btn => {
    btn.addEventListener("click", () => {
      esqFase = "f1";
      esqCruce = (esqCruce === btn.dataset.cruce) ? null : btn.dataset.cruce;
      paintEsquema();
    });
  });

  const host = document.getElementById("esq-host");
  host.innerHTML = (esq.bloques || []).map(b => {
    const slots = (b.puestos || []).map(p => `
      <div class="esq-slot ${esc(p.cls || "mid")} ${esc(p.stake || "")}${p.oculto_f1 ? " oculto-f1" : ""}"
           data-slot="${esc(p.id || "")}" data-cruce="${esc(p.cruce || "")}">
        <span class="sp">${esc(p.pos)}</span>
        <span class="sd">${esc(p.destino)}</span>
        <span class="sk ${esc(p.stake || "")}">${esc(stakeLabel(p.stake) || p.cls || "")}</span>
      </div>`).join("");

    const paint = `<div class="esq-paint" data-nivel="${esc(b.nivel)}">
      ${Array.from({ length: b.max_pos || 8 }, (_, k) => k + 1).map(n => `<i data-ord="${n}">${n}</i>`).join("")}
    </div>`;

    const grupos = `<div class="esq-grupos-wrap esq-f1-only">
      <div class="esq-grupos">${(b.grupos || []).map(g => {
        const lis = (g.equipos || []).map((e, idx) => {
          const orden = e.orden || (idx + 1);
          const badge = e.es_equipo_b ? ' <span class="tag tag-warn">B</span>' : "";
          return `<li data-ord="${orden}" data-nivel="${esc(b.nivel)}" data-zd="${g.zd ? 1 : 0}">
            <span class="pos">${orden}</span>
            <span>${esc(e.equipo)}${badge}</span>
          </li>`;
        }).join("");
        return `<div class="esq-grupo">
          <h4>${esc(g.label)} · ${(g.equipos || []).length}</h4>
          <ol>${lis}</ol>
        </div>`;
      }).join("") || '<p class="muted">Sin lista</p>'}
      </div>
    </div>`;

    const extra = b.fase2_extra
      ? `<div class="esq-extra esq-f2-only">
          <h4>${esc(b.fase2_extra.titulo || "Fase 2")}</h4>
          <ol>${(b.fase2_extra.pasos || []).map(t => `<li>${esc(t)}</li>`).join("")}</ol>
        </div>` : "";

    return `<div class="esq-bloque" data-nivel="${esc(b.nivel)}">
      <div class="esq-bloque-head">
        <span class="tag ${tagClass(b.nivel)}">${esc(b.titulo)}</span>
        <h3>${b.n_equipos || 0} · por ${esc(b.unidad || "grupo")}</h3>
        ${paint}
      </div>
      <div class="esq-ladder">${slots}</div>
      ${grupos}
      ${extra}
    </div>`;
  }).join("");

  host.querySelectorAll(".esq-slot").forEach(el => {
    el.addEventListener("click", () => {
      const cid = el.dataset.cruce;
      if (cid) {
        esqFase = "f1";
        esqCruce = cid;
        paintEsquema();
      }
    });
  });

  // Re-render slots visibility depends on fase — rebuild filter on paint via class hides
  // Fix: slots with oculto_f1 already filtered at render; re-render when fase changes
  paintEsquema();
}

function renderArmado() {
  const op = activeOpt();
  const cm = DATA.meta.conteos_metro || {};
  const ulM = document.getElementById("armado-metro-stats");
  const title = document.getElementById("armado-metro-title");
  const pMetro = document.getElementById("armado-metro-p");
  const pNiv = document.getElementById("armado-niveles-p");
  const tNiv = document.getElementById("armado-niveles-title");

  const asc = (op.meta.ascensos_metro || []);
  title.textContent = "32 equipos · 4 zonas × 8";
  pMetro.textContent = op.meta.nota || "";
  ulM.innerHTML = `
      <li>Pool Clasificación LF: <strong>${cm.pool_clasificacion_lf ?? "—"}</strong></li>
      <li>→ Liga Federal 2027: <strong>${cm.liga_federal_2027 ?? "—"}</strong></li>
      <li>→ Metro (no-LF): <strong>${cm.liga_metropolitana_f1 ?? "—"}</strong></li>
      <li>+ Finalistas regionales Copa Oro: <strong>${asc.length}</strong></li>
      <li>Bloqueados: <strong>${esc((op.meta.bloqueados_ascenso || []).join(" · ") || "—")}</strong></li>
    `;
  tNiv.textContent = "B y C 4×8 · D 43";
  pNiv.textContent = "Tras armar Metro 32, el resto se ordena por ranking regional: B y C en 4×8; Nivel D con Norte 9, Centro 8, Oeste 9 y Sur 17 en 2 subzonas. Juvencia pasa a Centro y All Boys de Saavedra a Norte.";

  const cc = DATA.meta.conteos_copa || {};
  const ulC = document.getElementById("armado-copa-stats");
  const rows = Object.keys(cc).map(k => {
    const b = cc[k] || {};
    return `<li>${esc(b.label || k)}: <strong>${b.n_equipos ?? "—"}</strong></li>`;
  });
  ulC.innerHTML = rows.join("") || "<li>Sin datos de copas</li>";
}

function renderNivel(i) {
  const niveles = nivelesActivos();
  if (!niveles.length) return;
  nivelIdx = Math.max(0, Math.min(i, niveles.length - 1));
  const n = niveles[nivelIdx];
  document.querySelectorAll("#nivel-tabs button").forEach((b, j) => {
    b.classList.toggle("active", j === nivelIdx);
  });
  document.getElementById("nivel-title").textContent = n.nombre;
  const subExtra = n.formato ? ` · ${n.formato}` : "";
  document.getElementById("nivel-sub").textContent =
    `${n.n_equipos} equipos · ${activeOpt().label || ""}${subExtra}`;

  const isMetro = n.id === "METRO";
  const metroReg = !!n.metro_con_region;
  const thead = document.getElementById("nivel-thead");
  const tbody = document.getElementById("nivel-tbody");
  if (isMetro && !metroReg) {
    thead.innerHTML = `<tr>
      <th>#</th><th>Grupo</th><th class="num">Pos</th><th>Equipo</th><th>Detalle</th>
      <th class="num">PJ</th><th class="num">G</th><th class="num">P</th>
      <th class="num">Pts</th><th class="num">%</th>
    </tr>`;
    tbody.innerHTML = n.equipos.map((e, idx) => `<tr>
      <td class="num">${idx + 1}</td>
      <td><strong>${esc(e.grupo_label || e.origen || "—")}</strong></td>
      <td class="num">${e.pos_grupo ?? "—"}</td>
      <td>${esc(e.equipo)}</td>
      <td class="muted">${esc((e.detalle || "").replace(/_/g, " "))}</td>
      <td class="num">${e.pj ?? "—"}</td>
      <td class="num">${e.g ?? "—"}</td>
      <td class="num">${e.p ?? "—"}</td>
      <td class="num">${e.pts ?? "—"}</td>
      <td class="num">${pct(e.pct)}</td>
    </tr>`).join("");
  } else if (n.tiene_zonas_ranking) {
    thead.innerHTML = `<tr>
      <th>#</th><th>Zona</th><th class="num">Pos</th><th>Equipo</th><th>Copa</th>
      <th>Región</th>
      <th class="num">Rank global</th>
      <th class="num">PJ</th><th class="num">G</th><th class="num">P</th>
      <th class="num">Pts</th><th class="num">%</th>
    </tr>`;
    tbody.innerHTML = n.equipos.map((e, idx) => `<tr>
      <td class="num">${idx + 1}</td>
      <td><strong>${esc(e.zona_label || "—")}</strong></td>
      <td class="num">${e.pos_region ?? "—"}</td>
      <td>${esc(e.equipo)}${e.es_equipo_b ? ' <span class="tag tag-warn">B</span>' : ""}</td>
      <td>${esc(e.origen)}</td>
      <td class="muted">${esc(e.region || "—")}</td>
      <td class="num">${e.rank_global ?? "—"}</td>
      <td class="num">${e.pj ?? "—"}</td>
      <td class="num">${e.g ?? "—"}</td>
      <td class="num">${e.p ?? "—"}</td>
      <td class="num">${e.pts ?? "—"}</td>
      <td class="num">${pct(e.pct)}</td>
    </tr>`).join("");
  } else if (isMetro && metroReg) {
    thead.innerHTML = `<tr>
      <th>#</th><th>Región</th><th class="num">Pos</th><th>Equipo</th>
      <th>Cómo llega</th>
      <th class="num">Rank global</th><th class="num">%</th>
    </tr>`;
    tbody.innerHTML = n.equipos.map((e, idx) => `<tr>
      <td class="num">${idx + 1}</td>
      <td><strong>${esc(e.region || "—")}</strong></td>
      <td class="num">${e.pos_region ?? "—"}</td>
      <td>${esc(e.equipo)}${e.finalista ? ' <span class="tag tag-fin">Finalista</span>' : ""}</td>
      <td class="muted">${esc(e.ascenso_motivo || (e.detalle || "").replace(/_/g, " ") || "—")}</td>
      <td class="num">${e.rank_global ?? "—"}</td>
      <td class="num">${pct(e.pct)}</td>
    </tr>`).join("");
  } else {
    thead.innerHTML = `<tr>
      <th>#</th><th>Región</th><th class="num">Pos</th><th>Equipo</th><th>Copa</th>
      <th>Zona 2026</th><th>Pref.</th>
      <th class="num">Rank zona</th><th class="num">Rank global</th>
      <th class="num">PJ</th><th class="num">G</th><th class="num">P</th>
      <th class="num">Pts</th><th class="num">%</th>
    </tr>`;
    tbody.innerHTML = n.equipos.map((e, idx) => `<tr>
      <td class="num">${idx + 1}</td>
      <td><strong>${esc(e.zona_d || e.region || "—")}</strong></td>
      <td class="num">${e.pos_region ?? "—"}</td>
      <td>${esc(e.equipo)}${e.finalista ? ` <span class="tag tag-fin" title="${esc(e.finalista)}">Finalista</span>` : ""}</td>
      <td>${esc(e.origen)}</td>
      <td class="muted">${esc(e.zona)}</td>
      <td class="muted">${esc(e.region_override ? (e.region_pref + " (ov)") : (e.region_pref || "—"))}</td>
      <td class="num">${e.rank_region ?? "—"}</td>
      <td class="num">${e.rank_global ?? "—"}</td>
      <td class="num">${e.pj ?? "—"}</td>
      <td class="num">${e.g ?? "—"}</td>
      <td class="num">${e.p ?? "—"}</td>
      <td class="num">${e.pts ?? "—"}</td>
      <td class="num">${pct(e.pct)}</td>
    </tr>`).join("");
  }
}

function renderTabs() {
  const tabs = document.getElementById("nivel-tabs");
  tabs.innerHTML = "";
  nivelesActivos().forEach((n, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = `${n.nombre} (${n.n_equipos})`;
    b.addEventListener("click", () => renderNivel(i));
    tabs.appendChild(b);
  });
  renderNivel(nivelIdx);
}

function renderFinalistas() {
  const f = (activeOpt().finales) || DATA.finales || {};
  const asc = f.ascensos || [];
  const estado = f.estado || [];
  document.getElementById("fin-lead").textContent =
    "Los dos equipos de cada final regional de Copa Oro clasifican a Liga Metropolitana 2027 " +
    "(región = donde se jugó la final). Fuente: GES, relevado al " + (DATA.meta.fecha || "—") + ".";

  const regOrden = ["NORTE", "CENTRO", "SUR", "OESTE"];
  const byReg = {};
  estado.forEach(x => { (byReg[x.region] = byReg[x.region] || []).push(x); });
  document.getElementById("fin-metro").innerHTML = regOrden.map(r => {
    const lis = (byReg[r] || []).map(x => `<li class="${x.estado === "bloqueado" ? "bad" : "ok"}">
        <strong>${esc(x.equipo)}</strong>
        <span>${x.estado === "bloqueado" ? "No asciende · " + esc(x.motivo) : esc(x.motivo)}</span>
      </li>`).join("");
    const rep = asc.filter(a => a.region === r && /Reemplazo/.test(a.motivo)).map(a => `<li class="rep">
        <strong>${esc(a.equipo)}</strong><span>${esc(a.motivo)}</span></li>`).join("");
    return `<div class="fin-reg"><h4>${esc(r)}</h4><ul>${lis}${rep}</ul></div>`;
  }).join("");

  const bl = estado.filter(x => x.estado === "bloqueado");
  const al = document.getElementById("fin-alert");
  if (bl.length) {
    al.hidden = false;
    al.innerHTML = bl.map(x => `<strong>${esc(x.equipo)}</strong> (${esc(x.region)}) ${esc(x.motivo)}: ` +
      "su lugar lo toma el siguiente del ranking regional.").join("<br>");
  } else { al.hidden = true; }

  document.getElementById("fin-copas").innerHTML = (f.copas || []).map(c => `
    <div class="fin-copa">
      <h4>${esc(c.label)} ${c.sube_metro ? '<span class="tag tag-fin">Sube a Metro</span>' : '<span class="tag tag-e">Informativo</span>'}</h4>
      ${(c.regiones || []).map(r => `<div class="fin-row">
        <span class="fr-reg">${esc(r.region)}</span>
        <span class="fr-teams">${(r.finalistas || []).map(esc).join(" <em>vs</em> ")}</span>
        <span class="fr-fase">${esc(r.fecha || "")}</span>
      </div>`).join("")}
    </div>`).join("");

  const ff = f.final_four || {};
  const lab = { ORO: "Copa Oro", PLATA: "Copa Plata", BRONCE: "Copa de Bronce" };
  document.getElementById("fin-ff").innerHTML = Object.keys(ff).map(k => `
    <div class="fin-copa">
      <h4>${esc(lab[k] || k)}</h4>
      ${(ff[k] || []).map(x => `<div class="fin-row">
        <span class="fr-reg">${esc(x.cruce)}</span>
        <span class="fr-teams">${(x.equipos || []).length ? x.equipos.map(esc).join(" <em>vs</em> ") : "A definir"}</span>
        <span class="fr-fase">${esc(x.fecha || "")}</span>
      </div>`).join("")}
    </div>`).join("");
}

function renderAll() {
  renderOptTabs();
  renderFlow();
  renderFinalistas();
  renderEsquema();
  renderArmado();
  renderTabs();
}

function renderLF() {
  document.getElementById("lf-lead").textContent =
    DATA.liga_federal.nota ||
    `${DATA.liga_federal.n} equipos clasificados a Liga Federal 2027.`;
  const tb = document.getElementById("lf-tbody");
  tb.innerHTML = (DATA.liga_federal.equipos || []).map((e, i) => `<tr>
    <td class="num">${i + 1}</td>
    <td>${esc(e.equipo)}</td>
    <td>${esc(e.detalle)}</td>
    <td class="muted">${esc(e.fase)}</td>
  </tr>`).join("");
}

document.getElementById("meta-fecha").textContent = DATA.meta.fecha || "—";
renderAll();
renderLF();
</script>

<script>
(function initGate() {
  const EXPECTED = "__AUTH_SHA256__";
  const KEY = "__AUTH_STORAGE_KEY__";
  const gate = document.getElementById("gate");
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
    try { sessionStorage.setItem(KEY, EXPECTED); } catch (e) {}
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
    ap = argparse.ArgumentParser(description="Genera landing Primera División 2027")
    ap.add_argument("--recalcular", action="store_true")
    ap.add_argument("--output", type=Path, default=OUT_HTML)
    ap.add_argument("--password", default="")
    args = ap.parse_args()
    password = (
        args.password
        or os.environ.get("PROPUESTA_PRIMERA_PASSWORD")
        or os.environ.get("PROPUESTA_PASSWORD")
        or DEFAULT_PROPUESTA_PASSWORD
    )
    raw = _cargar_niveles(recalcular=args.recalcular)
    path = generar(raw, args.output, password=password)
    print(f"Landing: {path}")
    print(f"Equipos Primera Fase: {(raw.get('meta') or {}).get('total_equipos')}")
    print("Acceso: protegido por contraseña (ConsejoPrimera2027 por defecto)")
    for key, bloque in (raw.get("niveles") or {}).items():
        print(f"  {bloque.get('nombre')}: {bloque.get('n_equipos')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# -*- coding: utf-8 -*-
"""Formato compacto y compresión de datos para el buscador (menor RAM y transferencia)."""

from __future__ import annotations

import base64
import gzip
import json
from typing import Dict, List, Sequence, Tuple

from analysis.buscador_metrics import PERFILES, PERFIL_INSUFICIENTE

# Orden fijo de columnas por fila (índice = posición en el array).
ROW_SCHEMA: Tuple[str, ...] = (
    "pid",
    "nombre_completo",
    "equipo",
    "cat",
    "edad",
    "anio_nac",
    "pj",
    "min_p",
    "pts_p",
    "pct_pts",
    "ts_pct",
    "pct_ts",
    "efg_pct",
    "val_min",
    "pct_val",
    "reb_p",
    "ast_p",
    "ast_per",
    "per_p",
    "rob_p",
    "tap_p",
    "val_p",
    "t2a_p",
    "t2i_p",
    "t2_pct",
    "t3a_p",
    "t3i_p",
    "t3_pct",
    "tla_p",
    "tli_p",
    "tl_pct",
    "pf",  # índice de perfil
    "purl",
    "fases",  # índices al catálogo pack["f"]
    "niveles",  # índices al catálogo pack["n"]
)

PERFIL_NAMES: Tuple[str, ...] = tuple(PERFILES) + (PERFIL_INSUFICIENTE,)
_PERFIL_IDX: Dict[str, int] = {n: i for i, n in enumerate(PERFIL_NAMES)}

# Orden preferido de niveles en filtros (el resto se agrega al final).
NIVELES_ORDEN: Tuple[str, ...] = (
    "Interconferencia A",
    "Interconferencia B",
    "Nivel 1",
    "Nivel 2",
    "Nivel 3",
    "Clasificatorio",
    "Reclasificación",
    "Copa Oro",
    "Copa Plata",
    "Copa Bronce",
    "Pre Liga",
    "Reclasificación Superior",
    "Clasificación LF",
    "Playoffs Metro",
    "Fase Regular",
    "Playoffs LF",
    "LFF",
    "Playoffs",
    "Otro",
)


def _cell(value: object) -> object:
    if value is None or value == "":
        return ""
    return value


def _idx_list(values: Sequence[object], catalog_idx: Dict[str, int]) -> List[int]:
    out: List[int] = []
    for raw in values or []:
        key = str(raw)
        i = catalog_idx.get(key)
        if i is not None:
            out.append(i)
    return out


def row_from_jugador(
    j: Dict[str, object],
    *,
    fase_idx: Dict[str, int],
    nivel_idx: Dict[str, int],
) -> List[object]:
    perfil = str(j.get("perfil") or PERFIL_INSUFICIENTE)
    return [
        _cell(j.get("pid")),
        _cell(j.get("nombre_completo")),
        _cell(j.get("equipo")),
        _cell(j.get("cat")),
        _cell(j.get("edad")),
        _cell(j.get("anio_nac")),
        _cell(j.get("pj")),
        _cell(j.get("min_p")),
        _cell(j.get("pts_p")),
        _cell(j.get("pct_pts")),
        _cell(j.get("ts_pct")),
        _cell(j.get("pct_ts")),
        _cell(j.get("efg_pct")),
        _cell(j.get("val_min")),
        _cell(j.get("pct_val")),
        _cell(j.get("reb_p")),
        _cell(j.get("ast_p")),
        _cell(j.get("ast_per")),
        _cell(j.get("per_p")),
        _cell(j.get("rob_p")),
        _cell(j.get("tap_p")),
        _cell(j.get("val_p")),
        _cell(j.get("t2a_p")),
        _cell(j.get("t2i_p")),
        _cell(j.get("t2_pct")),
        _cell(j.get("t3a_p")),
        _cell(j.get("t3i_p")),
        _cell(j.get("t3_pct")),
        _cell(j.get("tla_p")),
        _cell(j.get("tli_p")),
        _cell(j.get("tl_pct")),
        _PERFIL_IDX.get(perfil, len(PERFIL_NAMES) - 1),
        _cell(j.get("purl")),
        _idx_list(j.get("fases") or [], fase_idx),
        _idx_list(j.get("niveles") or [], nivel_idx),
    ]


def _catalogo_fases(jugadores: List[Dict[str, object]]) -> List[str]:
    return sorted({str(f) for j in jugadores for f in (j.get("fases") or []) if f})


def _catalogo_niveles(jugadores: List[Dict[str, object]]) -> List[str]:
    presentes = {str(n) for j in jugadores for n in (j.get("niveles") or []) if n}
    ordenados = [n for n in NIVELES_ORDEN if n in presentes]
    extras = sorted(presentes - set(ordenados))
    return ordenados + extras


def _map_por_cat(
    jugadores: List[Dict[str, object]],
    campo: str,
    catalog_idx: Dict[str, int],
) -> Dict[str, List[int]]:
    por_cat: Dict[str, set] = {}
    for j in jugadores:
        cat = str(j.get("cat") or "")
        if not cat:
            continue
        bucket = por_cat.setdefault(cat, set())
        for raw in j.get(campo) or []:
            i = catalog_idx.get(str(raw))
            if i is not None:
                bucket.add(i)
    return {cat: sorted(idxs) for cat, idxs in sorted(por_cat.items())}


def pack_jugadores(jugadores: List[Dict[str, object]]) -> Dict[str, object]:
    fases = _catalogo_fases(jugadores)
    niveles = _catalogo_niveles(jugadores)
    fase_idx = {f: i for i, f in enumerate(fases)}
    nivel_idx = {n: i for i, n in enumerate(niveles)}
    return {
        "v": 2,
        "s": list(ROW_SCHEMA),
        "p": list(PERFIL_NAMES),
        "f": fases,
        "n": niveles,
        "fc": _map_por_cat(jugadores, "fases", fase_idx),
        "nc": _map_por_cat(jugadores, "niveles", nivel_idx),
        "d": [
            row_from_jugador(j, fase_idx=fase_idx, nivel_idx=nivel_idx)
            for j in jugadores
        ],
    }


def pack_gzip_bytes(jugadores: List[Dict[str, object]]) -> bytes:
    payload = json.dumps(
        pack_jugadores(jugadores), ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return gzip.compress(payload, compresslevel=9)


def cifrar_bytes(
    data: bytes,
    password: str,
    *,
    iteraciones: int,
    dklen: int,
) -> Dict[str, object]:
    """Cifra bytes con AES-256-GCM. Retorna metadatos (sin el ciphertext embebido)."""
    import hashlib
    import os

    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    salt = os.urandom(16)
    iv = os.urandom(12)
    key = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iteraciones, dklen=dklen
    )
    ct = AESGCM(key).encrypt(iv, data, None)
    return {
        "salt": base64.b64encode(salt).decode("ascii"),
        "iv": base64.b64encode(iv).decode("ascii"),
        "ct": ct,
        "iter": iteraciones,
        "dklen": dklen,
    }

from __future__ import annotations

import re
import time
from typing import List

from ecoloop_orchestra.core.types import Claim, Confidence


# Heurísticas simples para detectar afirmaciones factuales ("claims")
KEYWORDS_NEED_CITATION = [
    # Normativa / legal
    "según", "de acuerdo", "ley", "decreto", "resolución", "resolucion", "artículo", "articulo",
    "norma", "nch", "ds ", "d.s.", "rca",
    # Finanzas
    "capex", "opex", "van", "tir", "flujo de caja", "wacc", "tasa de descuento",
    # Operación / ingeniería
    "kw", "kva", "m3", "m³", "ppm", "db", "dB", "ton", "tonel", "kg", "l/s", "m/s",
    "rendimiento", "eficiencia", "capacidad",
    # Costos / moneda
    "clp", "usd", "uf", "$",
]

RE_SPLIT_SENTENCES = re.compile(r"(?<=[\.\!\?])\s+|\n+")
RE_HAS_DIGIT = re.compile(r"\d")
RE_BULLET_PREFIX = re.compile(r"^\s*[-*•]+\s+")


def _normalize_line(s: str) -> str:
    s = RE_BULLET_PREFIX.sub("", s.strip())
    s = re.sub(r"\s+", " ", s)
    return s


def _needs_citation(text: str) -> bool:
    t = text.lower()
    if RE_HAS_DIGIT.search(t):
        return True
    if any(k in t for k in KEYWORDS_NEED_CITATION):
        return True
    # Porcentaje / unidades típicas
    if "%" in t:
        return True
    return False


def extract_claims(text: str) -> List[Claim]:
    """
    Extrae claims desde texto usando heurística simple:
    - Detecta líneas/sentencias con números o keywords ("según", "ley", "decreto", "DS", etc.)
    - Marca needs_citation=True cuando aplica.

    Retorna lista de Claim (alineado a core/types.py).
    """
    if not text or not text.strip():
        return []

    # 1) Candidatos: líneas y sentencias
    candidates: List[str] = []

    # a) Por líneas (captura bullets)
    for line in text.splitlines():
        line_norm = _normalize_line(line)
        if len(line_norm) < 12:
            continue
        candidates.append(line_norm)

    # b) Por sentencias (captura párrafos)
    for sent in RE_SPLIT_SENTENCES.split(text.strip()):
        sent_norm = _normalize_line(sent)
        if len(sent_norm) < 12:
            continue
        candidates.append(sent_norm)

    # 2) Filtrar duplicados (normalización muy simple)
    seen = set()
    unique_candidates: List[str] = []
    for c in candidates:
        key = c.lower()
        if key in seen:
            continue
        seen.add(key)
        unique_candidates.append(c)

    # 3) Convertir a Claim
    base = int(time.time() * 1000)
    claims: List[Claim] = []
    idx = 0
    for c in unique_candidates:
        needs = _needs_citation(c)

        # Solo tomamos como "claim" lo que suena factual:
        # - tiene needs_citation True, o
        # - contiene verbos de afirmación típicos (ligero)
        if not needs:
            if not any(v in c.lower() for v in ["es", "son", "se requiere", "se estima", "debe", "implica"]):
                continue

        idx += 1
        claim_id = f"cl-{base}{idx:02d}"
        claims.append(
            Claim(
                claim_id=claim_id,
                text=c,
                needs_citation=needs,
                confidence=Confidence.MEDIA,  # EvidenceManager ajusta
                citation_ids=[],
            )
        )

    return claims

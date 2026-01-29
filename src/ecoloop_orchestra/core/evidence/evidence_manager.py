from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

from ecoloop_orchestra.core.types import Citation, Claim, Confidence, SourceType
from ecoloop_orchestra.tools.web_search import WebSearchTool


def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def _tokenize(text: str) -> List[str]:
    if not text:
        return []
    t = text.lower()
    t = re.sub(r"[^a-z0-9áéíóúüñ\s\-_/]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    parts = t.split(" ")
    return [p for p in parts if len(p) >= 3]


def _score_overlap(a_tokens: Sequence[str], b_tokens: Sequence[str]) -> int:
    if not a_tokens or not b_tokens:
        return 0
    return len(set(a_tokens).intersection(set(b_tokens)))


def _citation_text(c: Citation) -> str:
    return " ".join(
        [
            c.title or "",
            c.summary or "",
            c.reference or "",
            c.publisher or "",
            c.author or "",
            c.excerpt or "",
        ]
    ).strip()


def _best_citation_matches(
    claim_text: str,
    citations: Sequence[Citation],
    *,
    min_score: int = 2,
    top_k: int = 2,
) -> List[Citation]:
    ctoks = _tokenize(claim_text)
    scored: List[Tuple[int, Citation]] = []
    for c in citations:
        stoks = _tokenize(_citation_text(c))
        score = _score_overlap(ctoks, stoks)
        if score >= min_score:
            scored.append((score, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]


def _confidence_from_citations(claim_text: str, matched: Sequence[Citation]) -> Confidence:
    if not matched:
        return Confidence.BAJA
    has_digit = any(ch.isdigit() for ch in claim_text)
    primary = any(
        (c.reliability == "A")
        or (c.source_type in {SourceType.internal_doc, SourceType.user_provided, SourceType.calculated})
        for c in matched
    )
    if primary and has_digit:
        return Confidence.ALTA
    if primary:
        return Confidence.MEDIA if not has_digit else Confidence.ALTA
    return Confidence.MEDIA


@dataclass
class EvidenceValidationResult:
    claims: List[Claim]
    used_citations: List[Citation]
    assumption_claims: List[Claim]


class EvidenceManager:
    """
    Evidence Manager (MVP)

    🔧 FIX: `web_search_tool` es opcional (default None).
    """

    def __init__(self, web_search_tool: Optional[WebSearchTool] = None, *, allow_web: bool = False) -> None:
        self._candidate_sources: List[Citation] = []
        self._citation_counter = 0
        self._web = web_search_tool
        self._allow_web = allow_web

        self._last_used_citations: List[Citation] = []
        self._last_assumptions: List[Claim] = []

    def add_candidate_sources(self, sources: Iterable[Union[Citation, Dict[str, Any]]]) -> None:
        for src in sources:
            if isinstance(src, Citation):
                self._upsert_citation(src)
                continue

            if isinstance(src, dict):
                src_dict = dict(src)
                if "citation_id" not in src_dict or not src_dict["citation_id"]:
                    src_dict["citation_id"] = self._next_citation_id()
                if "accessed_at" not in src_dict or not src_dict["accessed_at"]:
                    src_dict["accessed_at"] = _now_dt()
                cit = Citation.model_validate(src_dict)
                self._upsert_citation(cit)
                continue

    def validate_claims(self, claims: Sequence[Claim]) -> EvidenceValidationResult:
        self._last_used_citations = []
        self._last_assumptions = []

        updated: List[Claim] = []
        used_citations_map: Dict[str, Citation] = {}

        for clm in claims:
            if not clm.needs_citation:
                updated.append(clm)
                continue

            matches = _best_citation_matches(clm.text, self._candidate_sources, min_score=2, top_k=2)

            if not matches and self._allow_web and self._web is not None:
                q = self._build_query_from_claim(clm.text)
                try:
                    web_cits = self._web.search(q)
                except Exception:
                    web_cits = []
                self.add_candidate_sources(web_cits)
                matches = _best_citation_matches(clm.text, self._candidate_sources, min_score=2, top_k=2)

            if matches:
                cids = []
                for c in matches:
                    cids.append(c.citation_id)
                    used_citations_map[c.citation_id] = c
                conf = _confidence_from_citations(clm.text, matches)
                updated.append(clm.model_copy(update={"citation_ids": cids, "confidence": conf}))
            else:
                updated_claim = clm.model_copy(update={"citation_ids": [], "confidence": Confidence.BAJA})
                updated.append(updated_claim)
                self._last_assumptions.append(updated_claim)

        self._last_used_citations = list(used_citations_map.values())
        return EvidenceValidationResult(
            claims=updated,
            used_citations=self._last_used_citations,
            assumption_claims=self._last_assumptions,
        )

    def _next_citation_id(self) -> str:
        self._citation_counter += 1
        return f"c-{self._citation_counter:04d}"

    def _upsert_citation(self, c: Citation) -> None:
        for i, existing in enumerate(self._candidate_sources):
            if existing.citation_id == c.citation_id:
                self._candidate_sources[i] = c
                return
        self._candidate_sources.append(c)

    def _build_query_from_claim(self, text: str) -> str:
        words = re.sub(r"\s+", " ", text.strip()).split(" ")
        return " ".join(words[:12]).strip()

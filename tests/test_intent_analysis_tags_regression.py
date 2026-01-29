from __future__ import annotations

import sys
from pathlib import Path

# Make src/ importable for pytest runs
ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ecoloop_orchestra.core.orchestrator import IntentAnalysis


def test_intent_analysis_accepts_tags_kwarg() -> None:
    ia = IntentAnalysis(
        domains=["ENV"],
        parsed_intent={"foo": "bar"},
        tags=["polvo", "qa"],
    )
    assert ia.tags == ["polvo", "qa"]


def test_intent_analysis_tags_default_is_empty_list() -> None:
    ia = IntentAnalysis(domains=["ENV"], parsed_intent={})
    assert ia.tags == []

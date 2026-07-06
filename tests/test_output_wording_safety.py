from __future__ import annotations

from dataclasses import asdict, dataclass, is_dataclass
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from finsight.data_providers.hybrid_provider import HybridDataProvider
from finsight.engines.decision_engine import FinSightDecisionEngine
from finsight.models import UserRequest


BLOCKED_PHRASES = [
    "사세요",
    "파세요",
    "매수하세요",
    "매도하세요",
    "추천합니다",
    "정답입니다",
    "확실합니다",
    "보장됩니다",
    "성공률",
    "승률",
    "적중률",
    "현명합니다",
    "필수 조건",
    "종합적으로 고려",
    "신중한 접근",
    "투자 성향에 따라",
    "추가적인 확인",
    "판정서",
    "판단서",
]


def extract_strings(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        values: list[str] = []
        for key, item in value.items():
            values.extend(extract_strings(key))
            values.extend(extract_strings(item))
        return values
    if isinstance(value, (list, tuple, set)):
        values: list[str] = []
        for item in value:
            values.extend(extract_strings(item))
        return values
    if is_dataclass(value):
        return extract_strings(asdict(value))
    if hasattr(value, "model_dump"):
        return extract_strings(value.model_dump())
    if hasattr(value, "dict"):
        return extract_strings(value.dict())
    return []


@dataclass
class ExampleDataclass:
    title: str
    nested: dict[str, Any]


def test_extract_strings_supports_required_container_types():
    payload = ExampleDataclass(
        title="outer",
        nested={
            "model": UserRequest(
                symbol="005930",
                company_name="삼성전자",
                action="sell",
                avg_price=72000,
                current_price=70000,
                period="1w",
            ),
            "items": ("tuple text", ["list text"]),
        },
    )

    strings = extract_strings(payload)

    assert "outer" in strings
    assert "삼성전자" in strings
    assert "tuple text" in strings
    assert "list text" in strings


def test_analysis_result_has_no_blocked_phrases():
    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000,
        current_price=70000,
        period="1w",
        concern="손실 중인데 더 볼까 팔까",
    )
    engine = FinSightDecisionEngine()
    engine.data_provider = HybridDataProvider(mode="mock")
    result = engine.analyze(request)

    findings = [
        (phrase, text)
        for text in extract_strings(result)
        for phrase in BLOCKED_PHRASES
        if phrase in text
    ]

    assert not findings

from __future__ import annotations

from dataclasses import asdict, is_dataclass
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

APP_TEXT = (ROOT / "app.py").read_text(encoding="utf-8")


def extract_strings(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        strings: list[str] = []
        for key, item in value.items():
            strings.extend(extract_strings(key))
            strings.extend(extract_strings(item))
        return strings
    if isinstance(value, (list, tuple, set)):
        strings: list[str] = []
        for item in value:
            strings.extend(extract_strings(item))
        return strings
    if is_dataclass(value):
        return extract_strings(asdict(value))
    if hasattr(value, "model_dump"):
        return extract_strings(value.model_dump())
    if hasattr(value, "dict"):
        return extract_strings(value.dict())
    return []


def samsung_request() -> UserRequest:
    return UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000,
        current_price=70000,
        period="1w",
        concern="손실 중인데 더 볼까 팔까",
    )


def analyze_mock():
    engine = FinSightDecisionEngine()
    engine.data_provider = HybridDataProvider(mode="mock")
    return engine.analyze(samsung_request())


def test_engine_runs_samsung_mock_request():
    result = analyze_mock()

    assert result.headline_summary
    assert result.priority_signals is not None
    assert result.supporting_signals is not None
    assert result.reference_signals is not None
    assert result.conflict_results is not None


def test_legal_caveat_and_decision_criteria_exist():
    result = analyze_mock()
    labels = {criteria.label for criteria in result.decision_criteria}

    assert result.legal_caveat
    assert {"A", "B", "C"}.issubset(labels)


def test_primary_signal_count_is_max_one():
    result = analyze_mock()

    assert len(result.priority_signals or []) <= 1


def test_next_checks_count_is_max_three_if_accessible():
    result = analyze_mock()
    explanation = result.explanation or {}
    next_checks = explanation.get("next_checks") or explanation.get("checklist")

    if next_checks is not None:
        assert len(next_checks) <= 3


def test_final_result_has_no_direct_action_or_unsafe_phrases():
    result = analyze_mock()
    findings = [
        (phrase, text)
        for text in extract_strings(result)
        for phrase in BLOCKED_PHRASES
        if phrase in text
    ]

    assert not findings


def test_pattern_result_avoids_success_rate_wording():
    result = analyze_mock()

    assert result.pattern_result is not None
    assert "성공률" not in result.pattern_result.interpretation


def test_headline_does_not_instruct_buy_or_sell():
    headline = analyze_mock().headline_summary

    assert "매수하세요" not in headline
    assert "매도하세요" not in headline
    assert "사세요" not in headline
    assert "파세요" not in headline


def test_rebound_risk_explains_why_it_can_be_missed():
    result = analyze_mock()
    risk_text = " ".join(
        risk
        for criteria in result.decision_criteria
        for risk in criteria.risks
    )

    assert "회복 초입" in risk_text
    assert "거래량" in risk_text
    assert "지지선" in risk_text
    assert "놓칠 수 있습니다" not in risk_text


def test_mock_or_fallback_mode_has_data_limitations():
    result = analyze_mock()
    source = (result.data_quality or {}).get("source", "")

    if "mock" in source or "fallback" in source:
        assert result.data_limitations


def test_app_contains_30_second_summary_label():
    assert "30초 요약" in APP_TEXT


def test_app_contains_position_basis_label():
    assert "내 포지션 기준" in APP_TEXT


def test_product_title_avoids_judgment_document_wording():
    assert "판정서" not in APP_TEXT
    assert "판단서" not in APP_TEXT

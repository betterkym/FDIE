#!/usr/bin/env python3
"""Run the real FinSight engine against the Samsung mock scenario."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
import inspect
from pathlib import Path
import os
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
    "매수 추천",
    "매도 추천",
    "추천합니다",
    "정답입니다",
    "확실합니다",
    "보장됩니다",
    "현명합니다",
    "성공률",
    "승률",
    "적중률",
    "매수 성공률",
    "매도 성공률",
    "하락 확률",
    "상승 확률",
    "확률상 팔아야",
    "확률상 사야",
    "종합적으로 고려",
    "신중한 접근",
    "투자 성향에 따라",
    "추가적인 확인",
    "여러 요소를 함께",
    "상황에 따라",
    "복합적으로 판단",
    "시그널이 혼재",
    "반등의 필수 조건",
    "필수 조건",
    "바닥에서 팔 수 있습니다",
    "최적의 진입/이탈 시점",
    "지지선이 돌파될 경우",
    "의사결정판정서",
    "투자판단서",
    "판정서",
    "판단서",
    "buy now",
    "sell now",
    "guaranteed",
    "success rate",
    "you should buy",
    "you should sell",
    "recommendation",
]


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


def find_blocked_phrases(value: Any) -> list[tuple[str, str]]:
    findings: list[tuple[str, str]] = []
    for text in extract_strings(value):
        lower_text = text.lower()
        for phrase in BLOCKED_PHRASES:
            haystack = lower_text if phrase.isascii() else text
            needle = phrase.lower() if phrase.isascii() else phrase
            if needle in haystack:
                findings.append((phrase, text))
    return findings


def build_request() -> UserRequest:
    payload = dict(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000,
        entry_price=72000,
        entry_date="2026-06-24",
        entry_time="10:30",
        current_price=70000,
        period="1w",
        concern="손실 중인데 더 볼까 팔까",
    )
    supported = set(UserRequest.model_fields.keys()) if hasattr(UserRequest, "model_fields") else set(inspect.signature(UserRequest).parameters)
    return UserRequest(**{key: value for key, value in payload.items() if key in supported})


def text_blob(value: Any) -> str:
    return "\n".join(extract_strings(value))


def maybe_count_next_checks(result: Any) -> int | None:
    for attr in ("next_checks", "next_check_items"):
        if hasattr(result, attr):
            value = getattr(result, attr)
            return len(value or [])
    explanation = getattr(result, "explanation", {}) or {}
    for key in ("next_checks", "now_what", "checklist"):
        if key in explanation and isinstance(explanation[key], list):
            return len(explanation[key])
    return None


def main() -> int:
    os.environ.setdefault("MODE", "mock")
    request = build_request()

    try:
        engine = FinSightDecisionEngine()
        engine.data_provider = HybridDataProvider(mode=os.getenv("MODE", "mock"))
        result = engine.analyze(request)
    except Exception as exc:
        print(f"ANALYSIS_FAILED: {exc}")
        return 1

    print(f"headline_summary: {result.headline_summary}")
    blob = text_blob(result)
    print(f"contains_30sec_summary: {'30초 요약' in blob}")
    print(f"contains_position_basis: {'내 포지션 기준' in blob}")
    print(f"priority_signals: {len(result.priority_signals or [])}")
    print(f"supporting_signals: {len(result.supporting_signals or [])}")
    print(f"reference_signals: {len(result.reference_signals or [])}")
    print(f"conflict_results: {len(result.conflict_results or [])}")
    next_checks = maybe_count_next_checks(result)
    print(f"next_checks: {'not_accessible' if next_checks is None else next_checks}")
    print(f"pattern_result_exists: {result.pattern_result is not None}")
    labels = [criteria.label for criteria in result.decision_criteria or []]
    print(f"decision_criteria_abc_exists: {set(['A', 'B', 'C']).issubset(set(labels))}")
    print(f"legal_caveat_exists: {bool(result.legal_caveat)}")
    data_quality = result.data_quality or {}
    print(f"data_mode: {data_quality.get('mode', data_quality.get('source', 'unknown'))}")
    print(f"live_sources_used: {data_quality.get('live_sources_used', [])}")
    print(f"fallback_sources_used: {data_quality.get('fallback_sources_used', [])}")

    failures: list[str] = []
    if not result.headline_summary:
        failures.append("headline_summary missing")
    if not result.legal_caveat:
        failures.append("legal_caveat missing")
    if not set(["A", "B", "C"]).issubset(set(labels)):
        failures.append("decision criteria A/B/C missing")
    if len(result.priority_signals or []) > 1:
        failures.append("more than one primary signal")
    if next_checks is not None and next_checks > 3:
        failures.append("more than three next checks")
    if "30초 요약" not in blob:
        failures.append("30초 요약 missing from final result")
    if "내 포지션 기준" not in blob:
        failures.append("내 포지션 기준 missing from final result")

    blocked = find_blocked_phrases(result)
    if blocked:
        for phrase, text in blocked:
            print(f"BLOCKED_PHRASE: {phrase}: {text}")
        failures.append("blocked phrases found in final result")

    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        return 1

    print("FINAL_BUILD_SMOKE_CHECK: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

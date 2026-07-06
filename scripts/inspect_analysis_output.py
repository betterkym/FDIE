#!/usr/bin/env python3
"""Print a clean text inspection view of the real final product output."""

from __future__ import annotations

from pathlib import Path
import os
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from finsight.data_providers.hybrid_provider import HybridDataProvider
from finsight.engines.decision_engine import FinSightDecisionEngine
from finsight.models import UserRequest


def build_result():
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
    engine.data_provider = HybridDataProvider(mode=os.getenv("MODE", "mock"))
    return engine.analyze(request)


def print_signal(signal) -> None:
    print(f"- {signal.signal_id} / {signal.category} / {signal.direction}")
    print(f"  importance={signal.importance_score:.0f}, strength={signal.strength_score:.0f}")
    print(f"  {signal.interpretation}")


def main() -> int:
    result = build_result()
    context = result.user_context

    print("# Headline")
    print(result.headline_summary)
    print()

    print("# Title")
    print("FinSight | 내 포지션 신호 요약")
    print()

    print("# 30초 요약")
    print(result.headline_summary)
    print()

    print("# 내 포지션 기준")
    print(f"position_state: {context.position_state}")
    print(f"pnl_pct: {context.pnl_pct}")
    print(f"risk_mode: {context.risk_mode}")
    print()

    print("# User context")
    print(f"action: {context.action}")
    print(f"period: {context.period}")
    print(f"position_state: {context.position_state}")
    print(f"pnl_pct: {context.pnl_pct}")
    print(f"risk_mode: {context.risk_mode}")
    print(f"primary_question: {context.primary_question}")
    print()

    print("# 지금 먼저 볼 신호")
    for signal in result.priority_signals or []:
        print_signal(signal)
    print()

    print("# 함께 볼 신호")
    for signal in result.supporting_signals or []:
        print_signal(signal)
    print()

    print("# 참고할 신호")
    for signal in result.reference_signals or []:
        print_signal(signal)
    print()

    print("# 갈리는 신호 해석")
    for conflict in result.conflict_results or []:
        print(f"- {conflict.conflict_type}: {conflict.user_explanation}")
        print(f"  dominant_signal: {conflict.dominant_signal}")
    print()

    print("# 과거 유사 신호 분포")
    if result.pattern_result:
        pattern = result.pattern_result
        print(f"sample_count: {pattern.sample_count}")
        print(f"outcomes: {pattern.outcomes}")
        print(pattern.interpretation)
    else:
        print("pattern_result: missing")
    print()

    print("# 선택 가능한 판단 기준 A/B/C")
    for criteria in result.decision_criteria or []:
        print(f"{criteria.label}. {criteria.title}")
        print(f"  {criteria.description}")
        print(f"  conditions: {' / '.join(criteria.confirmation_conditions)}")
    print()

    print("# 데이터 기준 및 한계")
    for limitation in result.data_limitations or []:
        print(f"- {limitation}")
    print()

    print("# Legal caveat")
    print(result.legal_caveat)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

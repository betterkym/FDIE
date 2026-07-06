import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from finsight.models import (
    AnalysisResult, UserContext, ScoredSignal, ConflictResult,
    DecisionCriteria
)
from finsight.engines.compliance_guard import ComplianceGuard


def test_blocked_phrase_replacement():
    guard = ComplianceGuard()

    test_text = "이 종목을 파세요"
    cleaned = guard._clean_text(test_text)

    assert "파세요" not in cleaned, f"Blocked phrase '파세요' should be replaced, got: {cleaned}"


def test_legal_caveat_added():
    guard = ComplianceGuard()

    result = AnalysisResult(
        headline_summary="테스트",
        user_context=UserContext(
            action="sell",
            period="1w",
            position_state="near_break_even",
            pnl_pct=-2.78,
            risk_mode="loss_control",
            decision_goal="exit_or_hold",
            primary_question="테스트",
            priority_focus=[]
        ),
        priority_signals=[],
        supporting_signals=[],
        reference_signals=[],
        conflict_results=[],
        signal_interpretations=[],
        decision_criteria=[],
        explanation={},
        legal_caveat="",
        data_limitations=[]
    )

    guarded = guard.guard_result(result)

    assert guarded.legal_caveat != "", "Legal caveat should not be empty"
    assert "최종 투자 결정은 사용자 본인의 판단" in guarded.legal_caveat, \
        "Legal caveat should contain required text"


def test_multiple_blocked_phrases():
    guard = ComplianceGuard()

    test_text = "이 종목을 사세요 그리고 지금 매수하세요 확실합니다"
    cleaned = guard._clean_text(test_text)

    assert "사세요" not in cleaned
    assert "매수하세요" not in cleaned
    assert "확실합니다" not in cleaned

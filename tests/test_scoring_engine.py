import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from finsight.models import NormalizedSignal, UserContext
from finsight.engines.scoring_engine import ScoringEngine


def test_flow_001_5day_streak_strength():
    engine = ScoringEngine()

    signal = NormalizedSignal(
        signal_id="FLOW_001",
        category="flow",
        name="foreign_flow_streak",
        direction="bearish",
        raw_value={"streak_days": 5, "direction": "sell"},
        evidence=["외국인 5일 연속 매도"],
        base_interpretation="외국인 5일 연속 매도",
        caveats=[],
        time_horizon="short",
        lag_days=1
    )

    context = UserContext(
        action="sell",
        period="1w",
        position_state="loss",
        pnl_pct=-2.78,
        risk_mode="loss_control",
        decision_goal="exit_or_hold",
        primary_question="테스트",
        priority_focus=[]
    )

    strength = engine._get_strength_score(signal, context)
    assert strength == 75, f"Expected 75, got {strength}"


def test_flow_001_pressure_score_negative():
    engine = ScoringEngine()

    signal = NormalizedSignal(
        signal_id="FLOW_001",
        category="flow",
        name="foreign_flow_streak",
        direction="bearish",
        raw_value={"streak_days": 5},
        evidence=[],
        base_interpretation="",
        caveats=[],
        time_horizon="short",
        lag_days=1
    )

    context = UserContext(
        action="sell",
        period="1w",
        position_state="loss",
        pnl_pct=-2.78,
        risk_mode="loss_control",
        decision_goal="exit_or_hold",
        primary_question="테스트",
        priority_focus=[]
    )

    scored = engine._score_signal(signal, context)
    direction_score = scored.direction_score
    importance_score = scored.importance_score
    pressure_score = scored.pressure_score

    assert direction_score == -1.0, f"Expected -1.0, got {direction_score}"
    assert importance_score > 0, f"Importance should be positive, got {importance_score}"
    assert pressure_score < 0, f"Pressure score should be negative for bearish signal, got {pressure_score}"


def test_1w_period_high_time_fit_for_flow():
    engine = ScoringEngine()

    signal = NormalizedSignal(
        signal_id="FLOW_001",
        category="flow",
        name="foreign_flow_streak",
        direction="bearish",
        raw_value={"streak_days": 3},
        evidence=[],
        base_interpretation="",
        caveats=[],
        time_horizon="short",
        lag_days=1
    )

    context = UserContext(
        action="sell",
        period="1w",
        position_state="loss",
        pnl_pct=-2.78,
        risk_mode="loss_control",
        decision_goal="exit_or_hold",
        primary_question="테스트",
        priority_focus=[]
    )

    time_fit = engine._get_time_fit_score(signal, context)
    assert time_fit >= 85, f"Expected >= 85 for 1w period with short horizon, got {time_fit}"

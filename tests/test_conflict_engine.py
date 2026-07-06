import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from finsight.models import ScoredSignal, UserContext, RawDataBundle
from finsight.engines.conflict_engine import ConflictEngine


def test_rsi_oversold_vs_flow_negative_conflict():
    engine = ConflictEngine()

    tech_003 = ScoredSignal(
        signal_id="TECH_003",
        category="technical",
        direction="potential_bounce",
        direction_score=0.5,
        strength_score=85,
        freshness_score=90,
        reliability_score=60,
        time_fit_score=85,
        context_score=70,
        importance_score=70,
        pressure_score=35,
        output_priority="secondary",
        evidence=["RSI 35"],
        interpretation="과매도",
        caveats=[]
    )

    flow_001 = ScoredSignal(
        signal_id="FLOW_001",
        category="flow",
        direction="bearish",
        direction_score=-1.0,
        strength_score=75,
        freshness_score=90,
        reliability_score=75,
        time_fit_score=85,
        context_score=95,
        importance_score=85,
        pressure_score=-85,
        output_priority="primary",
        evidence=["5일 연속 매도"],
        interpretation="외국인 순매도",
        caveats=[]
    )

    scored_signals = [tech_003, flow_001]

    context = UserContext(
        action="sell",
        period="1w",
        position_state="near_break_even",
        pnl_pct=-2.78,
        risk_mode="loss_control",
        decision_goal="exit_or_hold",
        primary_question="테스트",
        priority_focus=[]
    )

    data = RawDataBundle(
        price_data={},
        flow_data={},
        technical_data={},
        disclosure_data={},
        news_data={},
        data_quality={}
    )

    conflicts = engine.detect_conflicts(scored_signals, context, data)

    assert len(conflicts) > 0, "Expected at least one conflict"
    conflict = conflicts[0]
    assert conflict.conflict_type == "rsi_oversold_vs_flow_negative"
    assert conflict.dominant_signal == "FLOW_001", \
        f"Expected dominant signal to be FLOW_001, got {conflict.dominant_signal}"
    assert conflict.secondary_signal == "TECH_003"

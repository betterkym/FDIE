import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from finsight.models import RawDataBundle, UserContext
from finsight.engines.pattern_engine import PatternEngine


def test_pattern_sample_count():
    engine = PatternEngine()

    data = RawDataBundle(
        price_data={},
        flow_data={},
        technical_data={},
        disclosure_data={},
        news_data={},
        pattern_data={
            "sample_count": 142,
            "match_method": "relaxed_match",
            "avg_similarity": 78,
            "pattern_reliability": 68,
            "outcomes": {
                "1d": {"avg_return": -0.3, "up_ratio": 42, "down_ratio": 48},
                "5d": {"avg_return": -1.4, "up_ratio": 38, "down_ratio": 57},
                "20d": {"avg_return": -0.2, "up_ratio": 49, "down_ratio": 46}
            }
        },
        data_quality={}
    )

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

    pattern_result = engine.match_patterns(data, context)

    assert pattern_result is not None
    assert pattern_result.sample_count == 142


def test_pattern_no_success_rate_phrase():
    engine = PatternEngine()

    data = RawDataBundle(
        price_data={},
        flow_data={},
        technical_data={},
        disclosure_data={},
        news_data={},
        pattern_data={
            "sample_count": 142,
            "match_method": "relaxed_match",
            "avg_similarity": 78,
            "pattern_reliability": 68,
            "outcomes": {
                "5d": {"avg_return": -1.4, "up_ratio": 38, "down_ratio": 57}
            }
        },
        data_quality={}
    )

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

    pattern_result = engine.match_patterns(data, context)

    assert pattern_result is not None
    assert "성공률" not in pattern_result.interpretation, \
        "Interpretation should not contain '성공률'"

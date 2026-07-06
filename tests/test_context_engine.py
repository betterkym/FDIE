import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from finsight.models import UserRequest
from finsight.engines.context_engine import ContextEngine


def test_pnl_calculation():
    engine = ContextEngine()

    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000.0,
        current_price=70000.0,
        period="1w",
        concern="손실 중인데 더 볼까 팔까"
    )

    context = engine.build_context(request)

    pnl_pct = context.pnl_pct
    expected_pnl = ((70000 - 72000) / 72000) * 100
    assert abs(pnl_pct - expected_pnl) < 0.01, f"Expected ~{expected_pnl:.2f}, got {pnl_pct:.2f}"
    assert abs(pnl_pct - (-2.78)) < 0.1, f"Expected ~-2.78, got {pnl_pct:.2f}"


def test_position_state_near_break_even():
    engine = ContextEngine()

    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000.0,
        current_price=70000.0,
        period="1w",
        concern="테스트"
    )

    context = engine.build_context(request)

    assert context.position_state == "near_break_even", \
        f"Expected 'near_break_even', got '{context.position_state}'"


def test_concern_loss_control():
    engine = ContextEngine()

    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000.0,
        current_price=70000.0,
        period="1w",
        concern="손실 중인데 더 볼까 팔까"
    )

    context = engine.build_context(request)

    assert context.risk_mode == "loss_control", \
        f"Expected 'loss_control', got '{context.risk_mode}'"
    assert context.decision_goal == "exit_or_hold", \
        f"Expected 'exit_or_hold', got '{context.decision_goal}'"


def test_priority_focus_contains_expected_signals():
    engine = ContextEngine()

    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000.0,
        current_price=70000.0,
        period="1w",
        concern="손실 중인데 더 볼까 팔까"
    )

    context = engine.build_context(request)

    expected_focuses = ["외국인 수급", "지지선/저항선", "거래량 변화", "RSI 과매도"]
    for focus in expected_focuses:
        assert focus in context.priority_focus, \
            f"Expected '{focus}' in priority_focus, got {context.priority_focus}"

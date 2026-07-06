from __future__ import annotations

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from finsight.data_providers.hybrid_provider import HybridDataProvider
from finsight.engines.decision_engine import FinSightDecisionEngine
from finsight.models import UserRequest
from finsight.presentation_reading import (
    checked_results,
    decision_criteria_brief,
    directional_read,
    flow_assessment_brief,
    market_mood_brief,
    pattern_basis_read,
    pattern_case_plain,
    signal_material_label,
    signal_reading,
    situation_brief,
)


UNSAFE_PHRASES = [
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


def analyze(request: UserRequest):
    engine = FinSightDecisionEngine()
    engine.data_provider = HybridDataProvider(mode="mock")
    return engine.analyze(request)


def test_existing_user_request_without_entry_date_still_works():
    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000,
        current_price=70000,
        period="1w",
        concern="손실 중인데 더 볼까 팔까",
    )

    result = analyze(request)

    assert result.headline_summary
    assert result.legal_caveat


def test_entry_price_field_is_supported_for_trade_context():
    assert "entry_price" in UserRequest.model_fields


def test_entry_price_falls_back_to_avg_price_if_missing():
    assert "entry_price" in UserRequest.model_fields
    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000,
        current_price=70000,
        period="1w",
    )

    assert request.entry_price == 72000


def test_entry_price_overrides_avg_price_if_present():
    assert "entry_price" in UserRequest.model_fields
    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000,
        entry_price=71000,
        current_price=70000,
        period="1w",
    )

    assert request.entry_price == 71000


def test_entry_date_creates_holding_period_if_available():
    assert "entry_date" in UserRequest.model_fields
    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000,
        entry_date="2026-06-24",
        current_price=70000,
        period="1w",
    )
    result = analyze(request)
    context_dump = result.user_context.model_dump()

    assert "holding_calendar_days" in context_dump or "holding_trading_days" in context_dump


def test_missing_entry_time_adds_warning_not_error_if_trade_context_supported():
    if "entry_date" not in UserRequest.model_fields:
        assert False, "entry_date is not supported"
    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000,
        entry_date="2026-06-24",
        current_price=70000,
        period="1w",
    )
    result = analyze(request)
    text = str(result.model_dump())

    assert "error" not in text.lower()
    assert "entry_time" in text or "시간" in text or "warning" in text.lower()


def test_missing_entry_date_adds_limitation_not_error_if_trade_context_supported():
    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000,
        current_price=70000,
        period="1w",
    )
    result = analyze(request)
    text = "\n".join(result.data_limitations or [])

    assert "entry_date" in text or "진입일" in text or "매수일" in text


def test_missing_current_price_uses_market_data_for_position_context():
    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000,
        current_price=None,
        period="1w",
        concern="손실 중인데 더 볼까 팔까",
    )
    result = analyze(request)

    assert result.trade_context.current_price == 70000
    assert result.position_basis["current_price"] == 70000
    assert result.position_basis["current_price_source"] == "market_data"
    assert round(result.user_context.pnl_pct, 2) == -2.78


def test_implausible_market_current_price_is_not_auto_used_for_pnl():
    engine = FinSightDecisionEngine(mode="mock")
    original_ingest = engine.ingestion_layer.ingest

    def ingest_with_implausible_price(request):
        data = original_ingest(request)
        data.price_data = {**data.price_data, "current_price": 334000}
        return data

    engine.ingestion_layer.ingest = ingest_with_implausible_price
    result = engine.analyze(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=None,
            period="1w",
            concern="손실 중인데 더 볼까 팔까",
        )
    )

    assert result.trade_context.current_price is None
    assert result.position_basis["current_price_source"] == "missing"
    assert result.user_context.pnl_pct is None
    assert any("시장 현재가" in item for item in result.data_limitations)
    assert result.data_source_status["dataset_quality"]["price"]["quality_status"] == "partial"
    assert result.data_source_status["dataset_quality"]["price"]["quality_score"] <= 55
    checked = checked_results(result, ["지지선 유지 여부"], 1)[0]
    assert checked.status == "확인 제한"
    assert "334000" not in checked.detail
    assert "데이터 점검 항목" in checked.detail
    brief_text = " ".join(situation_brief(result)["lines"])
    assert "손익률 계산에서는 제외" in brief_text


def test_final_output_includes_position_basis_label():
    result = analyze(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=70000,
            period="1w",
            concern="손실 중인데 더 볼까 팔까",
        )
    )

    assert "내 포지션 기준" in str(result.model_dump())


def test_market_detail_includes_analyst_lens_without_recommendation():
    result = analyze(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=70000,
            period="1w",
            concern="손실 중인데 더 볼까 팔까",
        )
    )

    lens = result.market_detail_brief.get("analyst_lens") or []
    text = "\n".join(lens)

    assert any("수급 주도성" in item for item in lens)
    assert any("가격 압력 위치" in item or "반등 단서 품질" in item for item in lens)
    assert "새 악재 하나보다" in text
    assert "공매도·대차잔고" in "\n".join(result.market_detail_brief.get("source_readiness") or [])
    assert not [phrase for phrase in UNSAFE_PHRASES if phrase in text]


def test_market_mood_brief_reprocesses_stock_specific_drivers():
    result = analyze(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=70000,
            period="1w",
            concern="손실 중인데 더 볼까 팔까",
        )
    )

    brief = market_mood_brief(result)
    text = " ".join([str(brief.get("lead", ""))] + [str(item) for item in brief.get("lines", [])])

    assert "외국인" in text
    assert "실적" in text or "공시" in text
    assert "분위기" in text
    assert result.headline_summary not in text[:80]
    assert not [phrase for phrase in UNSAFE_PHRASES if phrase in text]


def test_scored_signals_keep_dataset_quality_metadata():
    result = analyze(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=70000,
            period="1w",
            concern="손실 중인데 더 볼까 팔까",
        )
    )

    foreign = next(
        signal
        for signal in result.priority_signals + result.supporting_signals + result.reference_signals
        if signal.signal_id == "FLOW_001"
    )

    assert foreign.data_quality_score is not None
    assert foreign.data_quality_status == "partial"
    assert foreign.data_quality_score <= 65


def test_pattern_explanation_names_basis_and_cases_without_empty_placeholders():
    result = analyze(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=70000,
            period="1w",
            concern="손실 중인데 더 볼까 팔까",
        )
    )

    basis = pattern_basis_read(result.pattern_result)
    cases = " ".join(pattern_case_plain(case) for case in result.pattern_result.representative_cases)
    text = f"{basis} {cases}"

    assert "비교 축" in text
    assert "RSI" in text
    assert "외국인" in text
    assert "정보 없음" not in text
    assert "결과 요약 없음" not in text
    assert not [phrase for phrase in UNSAFE_PHRASES if phrase in text]


def test_report_directional_read_is_clear_without_action_command():
    result = analyze(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=70000,
            period="1w",
            concern="손실 중인데 더 볼까 팔까",
        )
    )

    read = directional_read(result)

    assert "현재 판독" in read
    assert "부담 쪽이 더 선명" in read
    assert not [phrase for phrase in UNSAFE_PHRASES if phrase in read]


def test_signal_reading_names_material_type_clearly():
    result = analyze(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=70000,
            period="1w",
            concern="손실 중인데 더 볼까 팔까",
        )
    )
    foreign = next(signal for signal in result.priority_signals + result.supporting_signals + result.reference_signals if signal.signal_id == "FLOW_001")
    news = next(signal for signal in result.priority_signals + result.supporting_signals + result.reference_signals if signal.signal_id == "NEWS_002")

    assert signal_material_label(foreign) == "악재성 부담 신호"
    assert "신호 성격은 악재성 부담 신호" in signal_reading(foreign)
    assert signal_material_label(news) == "악재성 뉴스 재료"


def test_decision_conditions_are_specific_signal_descriptions():
    result = analyze(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=70000,
            period="1w",
            concern="손실 중인데 더 볼까 팔까",
        )
    )
    condition_text = "\n".join(
        item
        for criteria in result.decision_criteria
        for item in criteria.confirmation_conditions
    )

    assert "외국인 순매도" in condition_text
    assert "지지선" in condition_text
    assert "악재" in condition_text
    assert "호재" in condition_text
    assert "명확한 신호 형성" not in condition_text
    assert "상황 개선" not in condition_text


def test_decision_criteria_brief_attaches_checked_results():
    result = analyze(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=70000,
            period="1w",
            concern="손실 중인데 더 볼까 팔까",
        )
    )

    briefs = decision_criteria_brief(result)
    assert len(briefs) == 3
    assert {item["label"] for item in briefs} == {"A", "B", "C"}
    assert all(item["checked"] for item in briefs)
    assert "정보 없음" not in str(briefs)
    assert "추천" not in str(briefs)


def test_flow_assessment_states_topline_without_recommendation():
    result = analyze(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=70000,
            period="1w",
            concern="손실 중인데 더 볼까 팔까",
        )
    )

    brief = flow_assessment_brief(result)
    text = " ".join(str(value) for value in brief.values())

    assert brief["title"] in {
        "하방 압력 우위",
        "회복 단서 우위",
        "압력과 회복 단서의 맞물림",
        "이벤트 재평가 흐름",
        "방향 확인 전 신호 축적",
    }
    assert "현재 종합평가" in text
    assert "사세요" not in text
    assert "파세요" not in text
    assert "추천" not in text


def test_trade_context_output_has_no_unsafe_phrases():
    result = analyze(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=70000,
            period="1w",
            concern="손실 중인데 더 볼까 팔까",
        )
    )
    text = str(result.model_dump())
    findings = [phrase for phrase in UNSAFE_PHRASES if phrase in text]

    assert not findings

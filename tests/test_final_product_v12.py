"""v1.2 최종 제품 업그레이드 테스트.

Trade Context, 30초 요약, primary/next 제한, 표현 안전, live_first_hybrid 등을 검증한다.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pytest
from finsight.engines.decision_engine import FinSightDecisionEngine
from finsight.models import UserRequest


def _req(**kw):
    base = dict(
        symbol="005930", company_name="삼성전자", action="sell",
        avg_price=72000, current_price=70000, period="1w",
        concern="손실 중인데 더 볼까 팔까",
    )
    base.update(kw)
    return UserRequest(**base)


def _analyze(mode="mock", **kw):
    return FinSightDecisionEngine(mode=mode).analyze(_req(**kw))


# 1. avg_price 만 있어도 동작
def test_avg_price_only_still_works():
    r = _analyze()
    assert r.headline_summary
    assert r.trade_context.entry_price == 72000


# 2. entry_price 가 avg_price 를 덮어쓴다
def test_entry_price_overrides_avg_price():
    r = _analyze(entry_price=68000)
    assert r.trade_context.entry_price == 68000


# 3. entry_date 로 보유기간 계산
def test_entry_date_calculates_holding_days():
    r = _analyze(entry_date="2026-06-24", analysis_datetime="2026-07-01T09:40")
    assert r.trade_context.holding_calendar_days == 7
    assert r.trade_context.holding_trading_days is not None


# 4. entry_time 누락 → 경고(에러 아님)
def test_missing_entry_time_adds_warning_not_error():
    r = _analyze(entry_date="2026-06-24")
    assert r.trade_context.trade_timing_quality == "date_only"
    assert any("매수시간" in w for w in r.trade_context.warnings)


# 5. entry_date 누락 → 한계(에러 아님)
def test_missing_entry_date_adds_limitation_not_error():
    r = _analyze()  # entry_date 없음
    assert r.trade_context.trade_timing_quality in ("price_only", "missing")
    assert any("매수일" in w for w in r.trade_context.warnings)


# 6. 결과에 '내 포지션 기준' 포함
def test_output_includes_position_basis():
    r = _analyze()
    assert r.position_basis.get("title") == "내 포지션 기준"


# 7. 결과에 '30초 요약' 포함
def test_output_includes_30s_summary():
    r = _analyze()
    assert r.summary_30s.get("title") == "30초 요약"


# 8. Primary 신호는 최대 1개
def test_primary_signal_max_one():
    r = _analyze()
    assert len(r.priority_signals) <= 1


# 9. Next checks 는 최대 3개
def test_next_checks_max_three():
    r = _analyze()
    assert len(r.next_checks) <= 3


# 10. Supporting 은 최대 3개
def test_supporting_signals_max_three():
    r = _analyze()
    assert len(r.supporting_signals) <= 3


# 11~13. 실패 데이터는 중립이 되지 않는다 (live_first_hybrid, 키 없음 → 폴백)
def test_live_first_hybrid_partial_failure_uses_fallback(monkeypatch):
    for k in ["KIS_APP_KEY", "KIS_APP_SECRET", "DART_API_KEY", "NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET"]:
        monkeypatch.delenv(k, raising=False)
    r = _analyze(mode="live_first_hybrid")
    assert r.headline_summary
    assert r.legal_caveat
    ds = r.data_source_status
    assert "fallback" in str(ds.get("source", "")) or ds.get("fallback_sources_used")


# 14. 패턴 출력에 확률 표현 없음
def test_pattern_output_no_probability_words():
    r = _analyze()
    if r.pattern_result:
        text = r.pattern_result.interpretation
        for banned in ["성공률", "승률", "적중률", "확률상"]:
            assert banned not in text


# 15. 결과 전체에 모호한 AI 표현 없음
def test_no_vague_ai_phrases():
    import json
    r = _analyze()
    blob = json.dumps(r.model_dump(), ensure_ascii=False)
    for banned in ["종합적으로 고려", "신중한 접근", "추가적인 확인이 필요", "여러 요소를 함께", "신호가 혼재되어 있습니다"]:
        assert banned not in blob


# 17. 법적 고지는 항상 존재
def test_legal_caveat_always_present():
    assert _analyze().legal_caveat


# 18. mock 모드는 API 키 없이 동작
def test_mock_mode_without_keys(monkeypatch):
    for k in ["KIS_APP_KEY", "KIS_APP_SECRET", "DART_API_KEY"]:
        monkeypatch.delenv(k, raising=False)
    r = _analyze(mode="mock")
    assert r.headline_summary and r.legal_caveat


# 19. data_source_status 가 채워진다
def test_data_source_status_present():
    r = _analyze(mode="live_first_hybrid")
    assert "source" in r.data_source_status
    assert "global_quality_score" in r.data_source_status

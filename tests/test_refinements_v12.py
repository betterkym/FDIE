"""v1.2 고도화/정교화 항목 테스트.

- 손익은 행동 무관 사실로 계산
- KRX 휴장일 반영 거래일 수
- 매수 이후 실제 신호 기반 변화
- PRICE_001 은 시장 압력에 기여하지 않음
"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from finsight.engines.decision_engine import FinSightDecisionEngine
from finsight.engines.context_engine import ContextEngine
from finsight.market_calendar import count_trading_days, is_trading_day
from finsight.models import UserRequest


def _analyze(**kw):
    base = dict(symbol="005930", company_name="삼성전자", action="sell",
                avg_price=72000, current_price=70000, period="1w", concern="손실")
    base.update(kw)
    return FinSightDecisionEngine(mode="mock").analyze(UserRequest(**base))


# 손익은 매수 검토에서도 진입가·현재가가 있으면 계산된다
def test_pnl_computed_for_buy_action():
    ctx = ContextEngine().build_context(UserRequest(
        symbol="005930", action="buy", avg_price=68000, current_price=70000, period="1w"
    ))
    assert ctx.pnl_pct is not None
    assert round(ctx.pnl_pct, 2) == 2.94


# KRX 휴장일(2026 설날 02-16~18)을 거래일 계산에서 제외한다
def test_trading_days_excludes_krx_holidays():
    # 2026-02-13(금) ~ 2026-02-19(목): 주말(14,15) + 설연휴(16,17,18) 제외 → 19일만 거래일
    assert is_trading_day(date(2026, 2, 16)) is False  # 설날
    assert count_trading_days(date(2026, 2, 13), date(2026, 2, 19)) == 1


# 진입일이 있으면 매수 이후 변화가 실제 신호에서 도출된다
def test_since_entry_changes_are_signal_based():
    r = _analyze(entry_date="2026-06-24", entry_time="10:30", analysis_datetime="2026-07-01T09:40")
    text = " ".join(r.since_entry_changes)
    # mock 데이터 기준: 외국인 순매도 / 20일선 하회 / RSI / 예정 공시 중 일부가 잡혀야 함
    assert any(k in text for k in ["외국인 순매도", "20일선", "RSI", "예정 공시"])


# 진입일이 없으면 한계 메시지만 남긴다 (에러 아님)
def test_since_entry_changes_without_entry_date():
    r = _analyze()
    assert any("진입일" in c for c in r.since_entry_changes)


# PRICE_001(손익)은 시장 압력(pressure)에 기여하지 않는다
def test_price_001_has_zero_pressure():
    r = _analyze()
    all_signals = r.priority_signals + r.supporting_signals + r.reference_signals
    price_001 = [s for s in all_signals if s.signal_id == "PRICE_001"]
    if price_001:
        assert price_001[0].pressure_score == 0.0

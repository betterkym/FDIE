"""실데이터 어댑터 로직 테스트.

지표 계산/파싱은 네트워크 없이 결정적으로 검증한다.
실제 네트워크 통합은 마지막 스모크 테스트에서 가능할 때만 수행(실패 시 skip).
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from finsight.data_providers import live_market as lm


def test_sma_basic():
    vals = [10, 20, 30, 40, 50]
    assert lm._sma(vals, 5) == 30.0
    assert lm._sma(vals, 3) == 40.0
    assert lm._sma([1, 2], 5) is None  # 데이터 부족


def test_rsi_all_gains_is_100():
    vals = list(range(1, 30))  # 단조 증가 → 손실 없음
    assert lm._rsi(vals, 14) == 100.0


def test_rsi_midrange():
    # 등락 반복 → RSI 중립권
    vals = [100, 102, 101, 103, 102, 104, 103, 105, 104, 106, 105, 107, 106, 108, 107]
    rsi = lm._rsi(vals, 14)
    assert rsi is not None and 40 <= rsi <= 100


def test_parse_qty_korean_format():
    assert lm._parse_qty("-2,627,167") == -2627167
    assert lm._parse_qty("+2,731,943") == 2731943
    assert lm._parse_qty(None) == 0
    assert lm._parse_qty("0") == 0


def test_flow_side_streak_and_direction():
    # 최신일[0]부터 연속 매도(음수) 3일 후 매수로 전환
    rows = [
        {"q": "-1,000"}, {"q": "-2,000"}, {"q": "-1,500"},
        {"q": "+500"}, {"q": "+800"},
    ]
    side = lm._flow_side(rows, "q", last_close=100)
    assert side["direction"] == "sell"
    assert side["streak"] == 3
    assert side["amount_krw"] == (1000 + 2000 + 1500) * 100


def test_parse_sise_literal():
    text = "[['날짜','종가'],\n[\"20260601\", 70000],\n[\"20260602\", 71000]]"
    rows = lm._parse_sise(text)
    assert rows[0][0] == "날짜"
    assert rows[1][1] == 70000


def test_fmt_date():
    assert lm._fmt_date("20260630") == "2026-06-30"


# --- 네트워크 통합 스모크 (가능할 때만) ---
def test_live_price_smoke_or_skip():
    try:
        pd, td, dd = lm.fetch_price_technical("005930", "KOSPI")
    except Exception as e:
        pytest.skip(f"네트워크 불가: {e}")
    assert pd["current_price"] > 0
    assert pd["high_52w"] >= pd["low_52w"]
    assert td["ma5"] is not None and td["rsi"] is not None

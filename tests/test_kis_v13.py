"""v1.3 KIS/KRX 제공자 구조 테스트.

KIS 키가 없을 때 우아하게 unavailable 을 반환하고, 키 부착 시 즉시 동작하도록
계산 헬퍼와 응답 래퍼의 계약을 검증한다. (실제 KIS 호출은 키 보유 시에만)
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from finsight.data_providers.kis_provider import KISProvider, _sma, _rsi, _flow_side, _f, _fmt
from finsight.data_providers.krx_provider import KrxProvider
from finsight.models import CompanyMapping


def test_kis_unconfigured_without_keys(monkeypatch):
    monkeypatch.delenv("KIS_APP_KEY", raising=False)
    monkeypatch.delenv("KIS_APP_SECRET", raising=False)
    kis = KISProvider()
    assert kis.is_configured is False


def test_kis_response_graceful_without_keys(monkeypatch):
    monkeypatch.delenv("KIS_APP_KEY", raising=False)
    monkeypatch.delenv("KIS_APP_SECRET", raising=False)
    kis = KISProvider()
    m = CompanyMapping(user_input="삼성전자", kis_ticker="005930", mapping_status="resolved")
    pr = kis.price_response(m)
    fr = kis.flow_response(m)
    assert pr.is_success is False and pr.quality_status == "unavailable"
    assert fr.is_success is False and fr.quality_status == "unavailable"


def test_kis_configured_with_keys(monkeypatch):
    monkeypatch.setenv("KIS_APP_KEY", "dummy")
    monkeypatch.setenv("KIS_APP_SECRET", "dummy")
    assert KISProvider().is_configured is True


def test_kis_indicator_helpers():
    assert _sma([10, 20, 30, 40, 50], 5) == 30.0
    assert _rsi(list(range(1, 30))) == 100.0  # 단조 상승
    assert _f("-1,234") == -1234.0
    assert _f(None) is None
    assert _fmt("20260630") == "2026-06-30"


def test_kis_flow_streak_parsing():
    rows = [{"q": "-1,000"}, {"q": "-2,000"}, {"q": "+500"}]
    side = _flow_side(rows, "q", 100)
    assert side["direction"] == "sell"
    assert side["streak"] == 2
    assert side["amount_krw"] == 3000 * 100


def test_krx_verifies_resolved_mapping():
    m = CompanyMapping(user_input="삼성전자", krx_ticker="005930",
                       market="KOSPI", mapping_status="resolved")
    resp = KrxProvider().fetch_reference(m)
    assert resp.is_success is True
    assert resp.raw_data["market"] == "KOSPI"


def test_krx_unresolved_mapping_is_unavailable():
    m = CompanyMapping(user_input="없는회사", mapping_status="unresolved")
    resp = KrxProvider().fetch_reference(m)
    assert resp.is_success is False

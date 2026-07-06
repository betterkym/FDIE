from __future__ import annotations

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from finsight.data_providers.hybrid_provider import HybridDataProvider
from finsight.engines.decision_engine import FinSightDecisionEngine
from finsight.models import UserRequest


LIVE_KEY_NAMES = [
    "KIS_APP_KEY",
    "KIS_APP_SECRET",
    "DART_API_KEY",
    "OPENDART_API_KEY",
    "KRX_API_KEY",
    "KRX_AUTH_KEY",
    "NEWS_API_KEY",
    "NAVER_CLIENT_ID",
    "NAVER_CLIENT_SECRET",
]


def test_mock_mode_works_without_api_keys(monkeypatch):
    for key in LIVE_KEY_NAMES:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("MODE", "mock")

    request = UserRequest(
        symbol="005930",
        company_name="삼성전자",
        action="sell",
        avg_price=72000,
        current_price=70000,
        period="1w",
        concern="손실 중인데 더 볼까 팔까",
    )
    engine = FinSightDecisionEngine()
    engine.data_provider = HybridDataProvider(mode="mock")
    result = engine.analyze(request)

    assert result
    assert result.headline_summary
    assert result.legal_caveat
    assert result.decision_criteria

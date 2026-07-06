from __future__ import annotations

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from finsight.data_providers.hybrid_provider import HybridDataProvider
from finsight.engines.decision_engine import FinSightDecisionEngine
from finsight.engines.stock_profile_engine import StockProfileEngine
from finsight.models import UserRequest


def test_stock_profile_brief_frames_stock_before_signal_list():
    engine = FinSightDecisionEngine()
    engine.data_provider = HybridDataProvider(mode="mock")
    result = engine.analyze(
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

    brief = result.stock_profile_brief
    full_text = " ".join(str(value) for value in brief.values())

    assert brief
    assert "삼성전자" in brief["title"]
    assert "반도체" in full_text
    assert "최근 주가를 움직이는 핵심 축" in brief["current_driver"]
    assert "공매도" in full_text
    assert "대차잔고" in full_text
    assert "원천 데이터" in full_text


def test_stock_profile_does_not_promote_weakly_related_news_as_core_driver():
    engine = StockProfileEngine()
    profile = engine._known_company_profile("005930", "삼성전자")
    brief = engine.build_profile_brief(
        UserRequest(
            symbol="005930",
            company_name="삼성전자",
            action="sell",
            avg_price=72000,
            current_price=70000,
            period="1w",
        ),
        raw_data=type(
            "Raw",
            (),
            {
                "flow_data": {
                    "foreign_direction": "sell",
                    "foreign_streak_days": 5,
                    "foreign_cumulative_amount_krw": -120000000000,
                },
                "price_data": {},
                "technical_data": {},
                "disclosure_data": {},
                "news_data": {
                    "main_news_title": "[사설] 秋의 법인지방소득세, 묘수 될까 악수 될까",
                    "main_news_days_ago": 0,
                    "price_reacted_after_news": False,
                    "positive_count": 0,
                    "negative_count": 0,
                },
            },
        )(),
        pattern_result=None,
    )

    assert not engine.news_title_is_relevant(
        "[사설] 秋의 법인지방소득세, 묘수 될까 악수 될까",
        "삼성전자",
        profile,
    )
    assert "직접 연결성이 약한" in brief["current_driver"]
    assert "뉴스보다 공시·수급" in brief["current_driver"]
    assert "설명 축" not in brief["current_driver"]
    assert "외국인 5거래일 연속 순매도" in brief["current_driver"]
    assert "-1200억원" in brief["current_driver"]

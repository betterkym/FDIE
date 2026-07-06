from __future__ import annotations

import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from finsight.engines.normalization_engine import NormalizationEngine
from finsight.ingestion.data_quality_engine import DataQualityEngine
from finsight.ingestion.data_validation_engine import DataValidationEngine
from finsight.models import DataQuality, RawDataBundle, SourceResponse, UserContext


MOCK_PATH = ROOT / "data" / "mock" / "samsung_sample.json"


def context() -> UserContext:
    return UserContext(
        action="sell",
        period="1w",
        position_state="near_break_even",
        pnl_pct=-2.78,
        risk_mode="loss_control",
        decision_goal="exit_or_hold",
        primary_question="테스트",
        priority_focus=[],
    )


def ok_quality(dataset: str, source: str = "Mock") -> DataQuality:
    return DataQuality(
        source=source,
        dataset=dataset,
        is_available=True,
        quality_status="ok",
        quality_score=90.0,
        completeness_score=100,
        freshness_score=90,
        schema_validity_score=100,
        cross_source_consistency_score=100,
        source_reliability_score=80,
    )


def unavailable_quality(dataset: str, source: str) -> DataQuality:
    return DataQuality(
        source=source,
        dataset=dataset,
        is_available=False,
        quality_status="unavailable",
        quality_score=0.0,
        error="조회 실패",
    )


def bundle(overrides: dict[str, DataQuality] | None = None) -> RawDataBundle:
    data = json.loads(MOCK_PATH.read_text(encoding="utf-8"))
    qualities = {
        "price": ok_quality("price"),
        "flow": ok_quality("flow"),
        "disclosure": ok_quality("disclosure", "OpenDART"),
        "news": ok_quality("news", "News"),
        "pattern": ok_quality("pattern"),
    }
    if overrides:
        qualities.update(overrides)
    return RawDataBundle(
        price_data=data["price_data"],
        flow_data=data["flow_data"],
        technical_data=data["technical_data"],
        disclosure_data=data["disclosure_data"],
        news_data=data["news_data"],
        pattern_data=data.get("pattern_data"),
        data_quality={"source": "mock", "fallback_sources_used": ["Mock"]},
        dataset_quality=qualities,
    )


def test_dart_failure_does_not_become_no_disclosure():
    norm = NormalizationEngine()
    signals = norm.normalize_signals(
        bundle({"disclosure": unavailable_quality("disclosure", "OpenDART")}),
        context(),
    )

    assert [signal for signal in signals if signal.signal_id.startswith("DISC")] == []
    assert any("확인되지" in item or "확인 불가" in item for item in norm.data_limitations)
    assert "공시 없음" not in " ".join(norm.data_limitations)


def test_kis_flow_failure_does_not_become_neutral_flow():
    norm = NormalizationEngine()
    signals = norm.normalize_signals(
        bundle({"flow": unavailable_quality("flow", "KIS")}),
        context(),
    )

    assert [signal for signal in signals if signal.signal_id.startswith("FLOW")] == []
    assert "수급 중립" not in str([signal.model_dump() for signal in signals])


def test_news_failure_does_not_become_neutral_news():
    norm = NormalizationEngine()
    signals = norm.normalize_signals(
        bundle({"news": unavailable_quality("news", "News")}),
        context(),
    )

    assert [signal for signal in signals if signal.signal_id.startswith("NEWS")] == []
    assert "뉴스 중립" not in str([signal.model_dump() for signal in signals])
    assert any("뉴스" in item and "확인 불가" in item for item in norm.data_limitations)


def test_krx_failure_does_not_become_missing_stock():
    dq = DataQualityEngine()
    val = DataValidationEngine()
    response = SourceResponse(
        source_name="KRX",
        dataset_name="krx_reference",
        is_success=False,
        quality_status="unavailable",
        error="KRX timeout",
    )

    quality = dq.assess(val.validate(response), analysis_date="2026-07-01")

    assert quality.is_available is False
    assert quality.quality_status == "unavailable"
    assert quality.error
    assert "종목 없음" not in str(quality.model_dump())


def test_fallback_usage_is_visible_when_fallback_is_used():
    data = bundle()

    assert "fallback_sources_used" in data.data_quality
    assert data.data_quality["fallback_sources_used"]


def test_mock_quality_is_capped_as_partial_reference_data():
    dq = DataQualityEngine()
    val = DataValidationEngine()
    response = SourceResponse(
        source_name="Mock",
        dataset_name="price",
        is_success=True,
        raw_data={"current_price": 70000, "data_date": "2026-07-01"},
        data_date="2026-07-01",
        quality_status="ok",
    )

    quality = dq.assess(val.validate(response), analysis_date="2026-07-01")

    assert quality.quality_status == "partial"
    assert quality.quality_score <= 65
    assert any("샘플 보완 데이터" in warning for warning in quality.warnings)

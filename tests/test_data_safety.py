"""Data-Safe v1.1 안전 규칙 테스트.

핵심: 실패한 데이터는 절대 중립 신호가 되지 않는다. '확인 불가'로 처리하거나 제외한다.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from finsight.models import (
    RawDataBundle, UserContext, NormalizedSignal, DataQuality,
    SourceResponse, AnalysisResult,
)
from finsight.engines.normalization_engine import NormalizationEngine
from finsight.engines.scoring_engine import ScoringEngine
from finsight.engines.interpretation_engine import InterpretationEngine
from finsight.engines.compliance_guard import ComplianceGuard
from finsight.ingestion.data_validation_engine import DataValidationEngine
from finsight.ingestion.data_quality_engine import DataQualityEngine


MOCK_PATH = Path(__file__).parent.parent / "data" / "mock" / "samsung_sample.json"


def _context():
    return UserContext(
        action="sell", period="1w", position_state="near_break_even",
        pnl_pct=-2.78, risk_mode="loss_control", decision_goal="exit_or_hold",
        primary_question="테스트", priority_focus=[],
    )


def _ok_quality(dataset, source="Mock", status="ok", score=90.0):
    return DataQuality(
        source=source, dataset=dataset, is_available=True,
        quality_status=status, quality_score=score,
        completeness_score=100, freshness_score=score,
        schema_validity_score=100, cross_source_consistency_score=100,
        source_reliability_score=70,
    )


def _unavailable_quality(dataset, source="Mock"):
    return DataQuality(
        source=source, dataset=dataset, is_available=False,
        quality_status="unavailable", quality_score=0.0,
        error="조회 실패",
    )


def _bundle(quality_overrides=None):
    """Mock 페이로드 + 전 데이터셋 ok 품질, 일부만 override 한다."""
    data = json.loads(MOCK_PATH.read_text(encoding="utf-8"))
    dataset_quality = {
        "price": _ok_quality("price"),
        "flow": _ok_quality("flow"),
        "disclosure": _ok_quality("disclosure"),
        "news": _ok_quality("news"),
        "pattern": _ok_quality("pattern"),
    }
    if quality_overrides:
        dataset_quality.update(quality_overrides)
    return RawDataBundle(
        price_data=data["price_data"],
        flow_data=data["flow_data"],
        technical_data=data["technical_data"],
        disclosure_data=data["disclosure_data"],
        news_data=data["news_data"],
        pattern_data=data.get("pattern_data"),
        data_quality={"source": "mock"},
        dataset_quality=dataset_quality,
    )


# 1. DART 실패는 중립 공시 신호를 만들지 않는다
def test_dart_failure_no_neutral_disclosure_signal():
    norm = NormalizationEngine()
    data = _bundle({"disclosure": _unavailable_quality("disclosure", source="OpenDART")})
    signals = norm.normalize_signals(data, _context())

    disc_signals = [s for s in signals if s.signal_id.startswith("DISC")]
    assert disc_signals == [], "공시 조회 실패 시 DISC 신호를 생성하면 안 됨"
    assert any("확인되지 않" in l or "확인 불가" in l for l in norm.data_limitations)


# 2. no_data 와 unavailable 은 다르다
def test_dart_no_data_differs_from_unavailable():
    dq = DataQualityEngine()
    val = DataValidationEngine()

    # 조회 실패
    fail = SourceResponse(source_name="OpenDART", dataset_name="disclosure",
                          is_success=False, quality_status="unavailable")
    fail_q = dq.assess(val.validate(fail), analysis_date="2026-07-01")

    # 정상 응답이지만 최근 공시 없음
    empty = SourceResponse(source_name="OpenDART", dataset_name="disclosure",
                           is_success=True, raw_data={"recent_material_disclosures": []},
                           data_date="2026-07-01")
    empty_q = dq.assess(val.validate(empty), analysis_date="2026-07-01")

    assert fail_q.is_available is False
    assert fail_q.quality_status == "unavailable"
    assert empty_q.is_available is True
    assert empty_q.quality_status == "no_data"
    assert empty_q.quality_score > 0


# 3. KIS flow unavailable -> FLOW 신호 제거
def test_kis_flow_unavailable_removes_flow_signals():
    norm = NormalizationEngine()
    data = _bundle({"flow": _unavailable_quality("flow", source="KIS")})
    signals = norm.normalize_signals(data, _context())

    flow_signals = [s for s in signals if s.signal_id.startswith("FLOW")]
    assert flow_signals == [], "수급 조회 실패 시 FLOW 신호를 생성하면 안 됨"
    assert any("수급" in l for l in norm.data_limitations)


# 4. KIS stale flow -> freshness 감소
def test_kis_stale_flow_reduces_freshness():
    scorer = ScoringEngine()

    def flow_signal(status, score):
        return NormalizedSignal(
            signal_id="FLOW_001", category="flow", name="foreign_flow_streak",
            direction="bearish",
            raw_value={"direction": "sell", "streak_days": 5, "cumulative_amount_krw": 1e12},
            evidence=["외국인 5거래일 순매도"], base_interpretation="외국인 5일 순매도",
            caveats=[], time_horizon="short", lag_days=1,
            data_quality_score=score, data_quality_status=status,
        )

    fresh = scorer.score_signals([flow_signal("ok", 90.0)], _context())[0]
    stale = scorer.score_signals([flow_signal("stale", 90.0)], _context())[0]

    assert stale.freshness_score < fresh.freshness_score, "stale 데이터는 freshness 가 낮아야 함"


# 5. 뉴스 실패 -> unknown(확인 불가), 중립 아님
def test_news_failure_becomes_unknown_not_neutral():
    norm = NormalizationEngine()
    data = _bundle({"news": _unavailable_quality("news", source="News")})
    signals = norm.normalize_signals(data, _context())

    news_signals = [s for s in signals if s.signal_id.startswith("NEWS")]
    assert news_signals == [], "뉴스 조회 실패 시 NEWS 신호를 중립으로 만들면 안 됨"
    assert any("뉴스" in l and "확인 불가" in l for l in norm.data_limitations)


# 6. data_quality < 30 이면 신호 생성 차단
def test_quality_below_30_prevents_signal_generation():
    norm = NormalizationEngine()
    low = DataQuality(source="KIS", dataset="flow", is_available=True,
                      quality_status="partial", quality_score=20.0)
    data = _bundle({"flow": low})
    signals = norm.normalize_signals(data, _context())
    assert [s for s in signals if s.signal_id.startswith("FLOW")] == []

    # ScoringEngine 도 안전망으로 제외
    scorer = ScoringEngine()
    sig = NormalizedSignal(
        signal_id="FLOW_001", category="flow", name="x", direction="bearish",
        raw_value={"streak_days": 5}, evidence=[], base_interpretation="x",
        caveats=[], time_horizon="short", lag_days=1,
        data_quality_score=20.0, data_quality_status="partial",
    )
    assert scorer.score_signals([sig], _context()) == []


# 7. 누락 데이터는 data_limitations 에 표시된다
def test_missing_data_appears_in_data_limitations():
    norm = NormalizationEngine()
    interp = InterpretationEngine()
    data = _bundle({"disclosure": _unavailable_quality("disclosure", source="OpenDART")})
    norm.normalize_signals(data, _context())

    limitations = interp.build_data_limitations(data, norm.data_limitations)
    assert any("OpenDART" in l and "확인되지 않" in l for l in limitations)


# 8. 데이터 한계 이후에도 Compliance Guard 가 동작한다
def test_compliance_guard_runs_after_data_limitations():
    guard = ComplianceGuard()
    result = AnalysisResult(
        headline_summary="지금 파세요",  # 금지 표현
        user_context=_context(),
        priority_signals=[], supporting_signals=[], reference_signals=[],
        conflict_results=[], signal_interpretations=[], decision_criteria=[],
        explanation={}, legal_caveat="",
        data_limitations=["OpenDART 공시 데이터를 정상적으로 가져오지 못해 최근 공시 여부는 확인되지 않았습니다."],
    )
    guarded = guard.guard_result(result)

    assert "파세요" not in guarded.headline_summary
    assert guarded.legal_caveat != ""
    assert len(guarded.data_limitations) == 1  # 데이터 한계는 보존

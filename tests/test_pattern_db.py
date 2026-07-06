"""실제 과거 패턴 매칭(pattern_db) 테스트.

네트워크 없이 합성 일봉으로 매칭/분포 로직을 결정적으로 검증한다.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from finsight.data_providers import pattern_db as pdb


def _synthetic_rows(n=400):
    """상승/하락이 반복되는 합성 일봉 [date,o,h,l,close,vol,foreign_ratio]."""
    rows = []
    price = 1000.0
    fr = 50.0
    for i in range(n):
        price *= 1.01 if (i // 10) % 2 == 0 else 0.99  # 10일 주기 등락
        fr += 0.1 if (i // 7) % 2 == 0 else -0.1
        d = f"2024{(i % 12) + 1:02d}{(i % 28) + 1:02d}"
        rows.append([d, price, price * 1.01, price * 0.99, price, 1_000_000 + i, round(fr, 2)])
    return rows


def test_indicator_helpers():
    closes = [float(i) for i in range(1, 30)]
    assert pdb._rsi(closes, 28) == 100.0  # 단조 상승
    assert pdb._sma(closes, 28, 5) == sum(closes[24:29]) / 5


def test_fingerprint_shape():
    rows = _synthetic_rows(120)
    closes = [r[4] for r in rows]
    vols = [r[5] for r in rows]
    frates = [r[6] for r in rows]
    fp = pdb._fingerprint(closes, vols, frates, 100)
    assert fp is not None and len(fp) == 5
    assert fp[0] in ("oversold", "neutral", "overbought")
    assert fp[1] in ("above", "below")
    assert fp[2] in ("buy", "sell", "flat")


def test_outcome_distribution_sums_to_100():
    o = pdb._outcome([5.0, -3.0, 0.2, 2.5, -1.5, 0.0])
    assert o["up_ratio"] + o["down_ratio"] + o["flat_ratio"] == 100
    assert "avg_return" in o and "median_return" in o and "volatility" in o


def test_build_distribution_real_structure():
    pat = pdb.build_pattern_distribution(_synthetic_rows(400))
    assert pat is not None
    assert pat["match_method"] in ("exact_match", "relaxed_match", "loose_match")
    assert pat["sample_count"] >= 0
    assert "current_fingerprint" in pat
    for w, o in pat["outcomes"].items():
        assert o["up_ratio"] + o["down_ratio"] + o["flat_ratio"] == 100


def test_too_few_rows_returns_none():
    assert pdb.build_pattern_distribution(_synthetic_rows(50)) is None


def test_pattern_interpretation_has_no_probability_words():
    # 분포가 PatternEngine 을 거쳐도 확률 표현이 없어야 함
    from finsight.engines.pattern_engine import PatternEngine
    from finsight.models import RawDataBundle, UserContext
    pat = pdb.build_pattern_distribution(_synthetic_rows(400))
    data = RawDataBundle(price_data={}, flow_data={}, technical_data={},
                         disclosure_data={}, news_data={}, pattern_data=pat,
                         data_quality={})
    ctx = UserContext(action="sell", period="1w", risk_mode="loss_control",
                      decision_goal="exit_or_hold", primary_question="?", priority_focus=[])
    res = PatternEngine().match_patterns(data, ctx)
    if res:
        for banned in ["성공률", "승률", "적중률", "확률"]:
            assert banned not in res.interpretation

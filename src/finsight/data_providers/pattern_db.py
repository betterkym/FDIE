"""실제 과거 패턴 매칭 — 사례기반(case-based) 분포.

종목 자신의 2년 일봉에서 매일의 신호 지문(fingerprint)을 만들고,
현재(마지막 날)와 같은 지문이 과거에 나왔던 날들을 찾아 그 이후 1/5/20거래일
수익률 분포를 실측한다. Mock 분포가 아니라 그 종목의 실제 역사다.

지문 특성(PDF PATT_001 feature 와 정렬):
- RSI 구간(oversold/neutral/overbought)
- 20일선 상/하회
- 외국인 수급 방향(외국인소진율 3일 변화 부호)
- 거래량(평균 대비 급증 여부)
- 가격 위치(최근 60일 범위 내 하단/중단/상단)
"""
from __future__ import annotations

import statistics


def _sma(vals, i, w):
    if i + 1 < w:
        return None
    return sum(vals[i - w + 1:i + 1]) / w


def _rsi(closes, i, period=14):
    if i < period:
        return None
    gains = losses = 0.0
    for k in range(i - period + 1, i + 1):
        diff = closes[k] - closes[k - 1]
        gains += max(diff, 0.0)
        losses += max(-diff, 0.0)
    if losses == 0:
        return 100.0
    rs = (gains / period) / (losses / period)
    return 100 - (100 / (1 + rs))


def _fingerprint(closes, vols, frates, i):
    """i일의 신호 지문. 계산 불가하면 None."""
    if i < 60:
        return None
    rsi = _rsi(closes, i)
    ma20 = _sma(closes, i, 20)
    if rsi is None or ma20 is None:
        return None

    rsi_bucket = "oversold" if rsi <= 35 else "overbought" if rsi >= 65 else "neutral"
    ma_status = "above" if closes[i] > ma20 else "below"

    # 외국인 수급 방향: 외국인소진율 3일 변화
    if i >= 3 and frates[i] is not None and frates[i - 3] is not None:
        d = frates[i] - frates[i - 3]
        foreign_dir = "buy" if d > 0.05 else "sell" if d < -0.05 else "flat"
    else:
        foreign_dir = "flat"

    avg_vol = _sma(vols, i, 20)
    vol_bucket = "high" if (avg_vol and vols[i] > avg_vol * 1.5) else "normal"

    win = closes[i - 59:i + 1]
    lo, hi = min(win), max(win)
    pos = (closes[i] - lo) / (hi - lo) if hi > lo else 0.5
    pos_bucket = "low" if pos < 0.33 else "high" if pos > 0.67 else "mid"

    return (rsi_bucket, ma_status, foreign_dir, vol_bucket, pos_bucket)


def _outcome(ratios):
    """수익률 리스트 → 분포 통계."""
    n = len(ratios)
    if n == 0:
        return None
    up = sum(1 for r in ratios if r > 1.0)
    down = sum(1 for r in ratios if r < -1.0)
    up_ratio = round(up / n * 100)
    down_ratio = round(down / n * 100)
    return {
        "up_ratio": up_ratio,
        "down_ratio": down_ratio,
        # 합이 항상 100이 되도록 횡보는 나머지로 계산
        "flat_ratio": max(0, 100 - up_ratio - down_ratio),
        "avg_return": round(statistics.mean(ratios), 2),
        "median_return": round(statistics.median(ratios), 2),
        "volatility": round(statistics.pstdev(ratios), 1) if n > 1 else 0.0,
        "n": n,
    }


def build_pattern_distribution(daily_rows: list[list]) -> dict | None:
    """daily_rows = [[date, o, h, l, close, volume, foreign_ratio], ...] (과거→현재 순)."""
    rows = [r for r in daily_rows if len(r) >= 6 and r[4]]
    if len(rows) < 90:
        return None

    dates = [str(r[0]) for r in rows]
    closes = [float(r[4]) for r in rows]
    vols = [float(r[5]) for r in rows]
    frates = [float(r[6]) if len(r) > 6 and r[6] not in (None, "") else None for r in rows]

    n = len(closes)
    cur = _fingerprint(closes, vols, frates, n - 1)
    if cur is None:
        return None

    windows = {"1d": 1, "5d": 5, "20d": 20}

    def collect(match_fn):
        # 과거 각 날의 지문이 조건을 만족하면 forward 수익률 수집
        rets = {w: [] for w in windows}
        cases = []
        for i in range(60, n - 1):
            fp = _fingerprint(closes, vols, frates, i)
            if fp is None or not match_fn(fp):
                continue
            day_ret5 = None
            for w, k in windows.items():
                if i + k < n:
                    r = (closes[i + k] - closes[i]) / closes[i] * 100
                    rets[w].append(r)
                    if w == "5d":
                        day_ret5 = r
            if day_ret5 is not None:
                cases.append({"date": _fmt(dates[i]), "return_5d": round(day_ret5, 2)})
        return rets, cases

    # 1) 정확 일치 → 2) 완화(RSI·20일선·외국인) → 3) 느슨(RSI·외국인)
    plans = [
        ("exact_match", 100.0, lambda fp: fp == cur),
        ("relaxed_match", 78.0, lambda fp: fp[0] == cur[0] and fp[1] == cur[1] and fp[2] == cur[2]),
        ("loose_match", 60.0, lambda fp: fp[0] == cur[0] and fp[2] == cur[2]),
    ]
    method, similarity, rets, cases = None, 0.0, None, []
    for m, sim, fn in plans:
        r, c = collect(fn)
        focus = r["5d"]
        if len(focus) >= 30 or m == "loose_match":
            method, similarity, rets, cases = m, sim, r, c
            break

    outcomes = {w: _outcome(rets[w]) for w in windows}
    outcomes = {w: o for w, o in outcomes.items() if o}
    sample_count = max((o["n"] for o in outcomes.values()), default=0)

    reliability = (30 if sample_count < 30 else 50 if sample_count < 100
                   else 70 if sample_count < 300 else 80)

    # 대표 사례: 최근 3건
    cases = sorted(cases, key=lambda c: c["date"], reverse=True)[:3]

    return {
        "sample_count": sample_count,
        "match_method": method,
        "avg_similarity": similarity,
        "pattern_reliability": reliability,
        "current_fingerprint": {
            "rsi_zone": cur[0], "ma20": cur[1], "foreign_flow": cur[2],
            "volume": cur[3], "price_position": cur[4],
        },
        "outcomes": outcomes,
        "representative_cases": cases,
    }


def _fmt(yyyymmdd: str) -> str:
    s = str(yyyymmdd)
    return f"{s[:4]}-{s[4:6]}-{s[6:]}" if len(s) == 8 else s

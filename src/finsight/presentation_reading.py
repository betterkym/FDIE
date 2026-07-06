from __future__ import annotations

import html
from dataclasses import dataclass
from typing import Any, Iterable

from finsight.models import AnalysisResult, ScoredSignal


SIGNAL_NAMES = {
    "PRICE_001": "손익 상태",
    "PRICE_002": "52주 가격 위치",
    "PRICE_003": "지지선/저항선",
    "FLOW_001": "외국인 수급",
    "FLOW_002": "기관 수급",
    "FLOW_003": "수급 주체 괴리",
    "TECH_001": "이동평균 정렬",
    "TECH_003": "RSI 구간",
    "DISC_001": "최근 공시",
    "DISC_003": "예정 공시",
    "NEWS_002": "뉴스 반영도",
    "PATT_001": "과거 유사 신호 분포",
}

NEGATIVE_DIRECTIONS = {"bearish", "bearish_attention", "correction_risk", "event_risk"}
POSITIVE_DIRECTIONS = {"bullish", "bullish_attention", "potential_bounce"}


@dataclass(frozen=True)
class CheckedResult:
    source_text: str
    status: str
    tone: str
    headline: str
    detail: str
    tooltip: str
    signal_id: str | None = None


def signal_name(signal_id: str | None) -> str:
    if not signal_id:
        return "연결 신호 없음"
    return SIGNAL_NAMES.get(signal_id, signal_id)


def data_source_label(value: object) -> str:
    text = str(value or "").lower()
    if "live_first_hybrid" in text and "fallback" in text:
        return "실시간 우선 + 보완 데이터"
    if "mock" in text and "fallback" in text:
        return "샘플 데이터 + 보완 데이터"
    if "live_first_hybrid" in text:
        return "실시간 우선"
    if "hybrid" in text:
        return "혼합 데이터"
    if "mock" in text:
        return "샘플 데이터"
    if "live" in text:
        return "실시간 데이터"
    return "데이터 기준 확인 중"


def data_status_label(value: object) -> str:
    text = str(value or "").lower()
    if text in {"confirmed", "good", "complete"}:
        return "확인됨"
    if text in {"partial", "limited", "fallback"}:
        return "보완 데이터 포함"
    if text in {"missing", "failed"}:
        return "출처 점검 필요"
    return str(value or "상태 확인 중")


def current_price_source_label(value: object) -> str:
    text = str(value or "").lower()
    if "market" in text or "live" in text or "api" in text:
        return "시장 데이터 기준"
    if "user" in text or "input" in text:
        return "입력가 기준"
    if "mock" in text or "fallback" in text:
        return "보완 가격 기준"
    if "sanity" in text or "check" in text:
        return "가격 점검 필요"
    return "현재가 출처 확인 중"


def _has_final_consonant(text: str) -> bool:
    if not text:
        return False
    char = text[-1]
    code = ord(char)
    if not (0xAC00 <= code <= 0xD7A3):
        return False
    return (code - 0xAC00) % 28 != 0


def _topic(text: str) -> str:
    return f"{text}{'은' if _has_final_consonant(text) else '는'}"


def _as_adverb(text: str) -> str:
    return f"{text}{'으로' if _has_final_consonant(text) else '로'}"


def sorted_signals(result: AnalysisResult) -> list[ScoredSignal]:
    signals = result.priority_signals + result.supporting_signals + result.reference_signals
    return sorted(signals, key=lambda signal: signal.importance_score, reverse=True)


def _signal_blob(signal: ScoredSignal) -> str:
    return " ".join(
        [
            signal.signal_id,
            signal.category,
            signal.direction,
            signal.interpretation,
            " ".join(signal.evidence or []),
            " ".join(signal.caveats or []),
        ]
    )


def _candidate_signal_ids(text: str) -> list[str]:
    candidates: list[str] = []
    rules = [
        (("외국인", "순매도", "순매수"), ["FLOW_001"]),
        (("기관",), ["FLOW_002"]),
        (("수급",), ["FLOW_001", "FLOW_002", "FLOW_003"]),
        (("지지선", "저항선", "가격", "이탈", "돌파"), ["PRICE_003"]),
        (("이동평균", "20일선", "20일"), ["TECH_001"]),
        (("rsi", "RSI", "과매도", "과매수"), ["TECH_003"]),
        (("뉴스", "기사", "악재", "호재"), ["NEWS_002"]),
        (("공시", "실적", "이벤트"), ["DISC_001", "DISC_003"]),
        (("거래량",), ["FLOW_003", "PRICE_003"]),
    ]
    for keywords, signal_ids in rules:
        if any(keyword in text for keyword in keywords):
            for signal_id in signal_ids:
                if signal_id not in candidates:
                    candidates.append(signal_id)
    return candidates


def _find_signal(text: str, signals: list[ScoredSignal]) -> ScoredSignal | None:
    signal_ids = _candidate_signal_ids(text)
    for signal_id in signal_ids:
        match = next((signal for signal in signals if signal.signal_id == signal_id), None)
        if match:
            return match

    words = [word for word in text.replace("/", " ").split() if len(word) >= 2]
    for signal in signals:
        blob = _signal_blob(signal)
        if any(word in blob for word in words):
            return signal
    return None


def _condition_bias(text: str) -> str:
    lowered = text.lower()
    if any(word in text for word in ["약해", "전환", "상승", "유지", "반등", "회복", "순매수"]):
        return "positive"
    if any(word in text for word in ["순매도", "하락", "이탈", "악재", "부정", "조정"]):
        return "negative"
    if "거래량" in text or "지속" in text or "비교" in text:
        return "state"
    if "rsi" in lowered or "과매도" in text:
        return "positive"
    return "state"


def _status_for(text: str, signal: ScoredSignal) -> tuple[str, str]:
    bias = _condition_bias(text)
    if signal.direction in NEGATIVE_DIRECTIONS:
        if bias == "positive":
            return "엇갈림", "watch"
        if bias == "state":
            return "부담 확인", "negative"
        return "부담 우세", "negative"
    if signal.direction in POSITIVE_DIRECTIONS:
        if bias == "negative":
            return "엇갈림", "watch"
        return "회복 단서", "positive"
    if signal.direction == "mixed":
        return "혼재", "watch"
    return "영향 제한", "neutral"


def _evidence_text(signal: ScoredSignal) -> str:
    evidence = " / ".join(signal.evidence[:2]) if signal.evidence else ""
    if evidence:
        return html.unescape(evidence)
    return html.unescape(signal.interpretation)


def _price_sanity_limited(signal: ScoredSignal) -> bool:
    if signal.signal_id not in {"PRICE_002", "PRICE_003", "TECH_001", "TECH_003"}:
        return False
    joined = " ".join(signal.caveats or [])
    return "시장 현재가가 입력 평균가와 크게 달라" in joined


def _evidence_after(signal: ScoredSignal, label: str) -> str:
    prefix = f"{label}:"
    for item in signal.evidence or []:
        if item.startswith(prefix):
            return html.unescape(item[len(prefix):].strip())
    return ""


def _news_current_read(signal: ScoredSignal) -> str:
    positive = _evidence_after(signal, "긍정 뉴스") or "0건"
    negative = _evidence_after(signal, "부정 뉴스") or "0건"
    main_news = _evidence_after(signal, "주요 뉴스") or "주요 뉴스 제목 제한"
    price_reaction = _evidence_after(signal, "가격 반응")
    reacted = "있음" in price_reaction

    reaction_text = price_reaction or "정보 제한"

    if signal.direction == "bearish_attention" and reacted:
        state = (
            "부정 뉴스가 더 많지만, 주요 뉴스 이후 가격 반응이 이미 관찰된 상태입니다. "
            "따라서 지금 뉴스 신호는 '새로 나온 악재'라기보다 '이미 한 번 가격에 맞은 부정 재료가 남아 있는 상태'로 읽는 편이 맞습니다."
        )
        implication = "이 경우 이후 해석의 중심은 뉴스 제목 자체보다, 그 이후 수급과 가격이 추가로 약해졌는지입니다."
    elif signal.direction == "bearish_attention":
        state = (
            "부정 뉴스가 더 많고, 가격 반응이 뚜렷하게 확인되지 않은 상태입니다. "
            "아직 가격이 뉴스를 충분히 소화했다고 보기 어렵기 때문에 뉴스 신호의 부담이 남아 있습니다."
        )
        implication = "이 경우 뉴스 이후 가격 하락이나 수급 이탈이 뒤따르는지가 핵심입니다."
    elif signal.direction in POSITIVE_DIRECTIONS:
        state = (
            "긍정 뉴스가 더 많아 뉴스 흐름은 완화 쪽으로 읽힙니다. "
            "다만 뉴스만으로 결이 바뀌기보다는 가격과 수급이 같은 방향으로 붙을 때 설명력이 커집니다."
        )
        implication = "이 경우 뉴스는 보조 근거이고, 가격 반응이 실제로 이어지는지가 더 중요합니다."
    else:
        state = (
            "긍정·부정 뉴스가 뚜렷하게 한쪽으로 몰리지 않은 상태입니다. "
            "뉴스만으로는 현재 국면을 설명하기 어렵습니다."
        )
        implication = "이 경우 뉴스보다 수급, 가격 위치, 공시 이벤트의 설명력이 더 큽니다."

    return (
        f"뉴스 흐름은 긍정 {positive}, 부정 {negative}입니다. 주요 뉴스는 {main_news}, 가격 반응은 '{reaction_text}'으로 표시됩니다. "
        f"{state} {implication}"
    )


def _disclosure_current_read(signal: ScoredSignal) -> str:
    evidence = [_evidence_text(signal)]
    if len(signal.evidence or []) > 1:
        evidence = [html.unescape(item) for item in signal.evidence[:3]]
    joined = " / ".join(evidence)

    if signal.signal_id == "DISC_003":
        return (
            f"예정 공시 기준으로는 {joined}가 남아 있습니다. "
            "이 이벤트는 가격을 예측하는 재료가 아니라, 실적·사업 설명이 다시 확인되는 공식 일정입니다. "
            "따라서 뉴스나 수급 해석이 이 공시 이후에도 유지되는지 보는 기준점으로 둡니다."
        )

    if signal.direction == "mixed":
        state = "긍정·부정 성격의 공시가 함께 있어 공식 자료만으로 단일 방향을 잡기 어렵습니다."
    elif signal.direction in NEGATIVE_DIRECTIONS:
        state = "공식 공시 기준으로는 부담 요인이 더 크게 잡힙니다."
    elif signal.direction in POSITIVE_DIRECTIONS:
        state = "공식 공시 기준으로는 완화 요인이 더 크게 잡힙니다."
    else:
        state = "최근 중요 공시만으로는 방향을 강하게 설명하기 어렵습니다."
    return (
        f"최근 공시 기준: {joined}. {state} "
        "공시는 뉴스보다 느리지만 공식성이 높아서, 뉴스 제목이 실제 회사 이벤트와 맞는지 확인하는 기준으로 사용합니다."
    )


def official_disclosure_brief(result: AnalysisResult) -> dict[str, object] | None:
    signals = sorted_signals(result)
    recent = next((signal for signal in signals if signal.signal_id == "DISC_001"), None)
    upcoming = next((signal for signal in signals if signal.signal_id == "DISC_003"), None)
    if recent is None and upcoming is None:
        return None

    lines = []
    if recent is not None:
        lines.append(_disclosure_current_read(recent))
    if upcoming is not None:
        lines.append(_disclosure_current_read(upcoming))

    title = "공식 공시로 뉴스와 이벤트를 다시 맞춰보는 구간"
    if upcoming is not None:
        title = "예정 공시가 남아 있어 공식 확인이 닫히지 않은 구간"
    elif recent is not None and recent.direction in NEGATIVE_DIRECTIONS:
        title = "최근 공시가 부담 요인을 공식화한 구간"
    elif recent is not None and recent.direction in POSITIVE_DIRECTIONS:
        title = "최근 공시가 완화 요인을 공식화한 구간"

    badges = []
    if recent is not None:
        badges.append(("최근 공시", signal_name(recent.signal_id), f"근거: {_evidence_text(recent)}"))
    if upcoming is not None:
        badges.append(("예정 공시", signal_name(upcoming.signal_id), f"근거: {_evidence_text(upcoming)}"))
    return {"title": title, "lines": lines, "badges": badges}


def checked_result_for(text: str, result: AnalysisResult) -> CheckedResult:
    signals = sorted_signals(result)
    signal = _find_signal(text, signals)
    if signal is None:
        detail = (
            f"{text} 항목은 현재 산출된 신호 안에서 독립 해석값이 잡히지 않았습니다. "
            "따라서 가격 반응, 수급 흐름, 데이터 한계 안에서 제한적으로 반영합니다."
        )
        return CheckedResult(
            source_text=text,
            status="확인 제한",
            tone="neutral",
            headline="현재 데이터로 단독 해석 제한",
            detail=detail,
            tooltip="연결 가능한 신호 ID가 없어 별도 해석값으로 확정하지 않았습니다.",
            signal_id=None,
        )

    status, tone = _status_for(text, signal)
    name = signal_name(signal.signal_id)
    evidence = _evidence_text(signal)
    material = signal_material_label(signal)
    headline = f"{status} · {name}"
    if _price_sanity_limited(signal):
        status = "확인 제한"
        tone = "neutral"
        headline = f"{status} · {name}"
        detail_text = (
            "가격 데이터가 포지션 평균가와 크게 어긋나 손익률 계산에서는 제외됐습니다. "
            "따라서 이 가격 기반 신호는 방향 판단이 아니라 데이터 점검 항목으로만 둡니다."
        )
        evidence = "가격 품질: 일부 제한"
    elif signal.signal_id == "NEWS_002":
        detail_text = _news_current_read(signal)
    elif signal.signal_id in {"DISC_001", "DISC_003"}:
        detail_text = _disclosure_current_read(signal)
    else:
        detail_text = signal.interpretation
    caveats = [item.rstrip(".。") for item in _unique(signal.caveats or [])[:2]]
    caveat_text = f" 한계: {' / '.join(caveats)}." if caveats else ""
    detail = f"신호 성격: {material}. 해석: {detail_text}. 근거: {evidence}.{caveat_text}"
    tooltip = (
        f"{name}: {material}. 설명력 {signal.importance_score:.0f}, 강도 {signal.strength_score:.0f}, "
        f"최신성 {signal.freshness_score:.0f}, 신뢰도 {signal.reliability_score:.0f}. "
        f"원문 조건: {text}"
    )
    return CheckedResult(
        source_text=text,
        status=status,
        tone=tone,
        headline=headline,
        detail=detail,
        tooltip=tooltip,
        signal_id=signal.signal_id,
    )


def _unique(items: Iterable[str]) -> list[str]:
    output: list[str] = []
    for item in items:
        cleaned = " ".join(str(item or "").split())
        if cleaned and cleaned not in output:
            output.append(cleaned)
    return output


def checked_results(result: AnalysisResult, candidates: Iterable[str] | None = None, limit: int = 3) -> list[CheckedResult]:
    if candidates is None:
        pool: list[str] = list(result.next_checks or [])
        for criteria in result.decision_criteria or []:
            pool.extend(criteria.confirmation_conditions or [])
        for conflict in result.conflict_results or []:
            pool.extend(conflict.decision_criteria or [])
        candidates = pool
    selected = _unique(candidates)
    if not selected:
        selected = ["핵심 신호 최신 데이터 반영 상태"]

    output: list[CheckedResult] = []
    seen: set[str] = set()
    for item in selected:
        checked = checked_result_for(item, result)
        key = checked.signal_id or checked.headline or checked.source_text
        if key in seen:
            continue
        seen.add(key)
        output.append(checked)
        if len(output) >= limit:
            break
    return output


def decision_criteria_brief(result: AnalysisResult, limit: int = 3) -> list[dict[str, object]]:
    """Attach already-checked signal reads to each A/B/C decision lens."""

    briefs: list[dict[str, object]] = []
    for criteria in (result.decision_criteria or [])[:limit]:
        checked = checked_results(result, criteria.confirmation_conditions, 3)
        briefs.append(
            {
                "label": criteria.label,
                "title": criteria.title,
                "description": criteria.description,
                "rationale": _unique(criteria.rationale or [])[:3],
                "checked": [
                    {
                        "headline": item.headline,
                        "detail": item.detail,
                        "tone": item.tone,
                        "tooltip": item.tooltip,
                    }
                    for item in checked
                ],
                "risks": _unique(criteria.risks or [])[:2],
                "pattern_reference": criteria.pattern_reference,
            }
        )
    return briefs


def _pick_signal(signals: list[ScoredSignal], *signal_ids: str) -> ScoredSignal | None:
    for signal_id in signal_ids:
        match = next((signal for signal in signals if signal.signal_id == signal_id), None)
        if match:
            return match
    return None


def _signal_sentence(prefix: str, signal: ScoredSignal | None) -> str:
    if signal is None:
        return f"{prefix}는 현재 독립 신호가 약하거나 데이터가 제한적입니다."
    if _price_sanity_limited(signal):
        return (
            f"{prefix}: {signal_name(signal.signal_id)} 신호는 현재 데이터 점검 항목입니다. "
            "시장 현재가가 입력 평균가와 크게 달라 손익률 계산에서는 제외됐고, 가격 위치 해석도 제한적으로만 봅니다."
        )
    evidence = _evidence_text(signal)
    return (
        f"{prefix}: {signal_name(signal.signal_id)} 신호는 현재 {_direction_phrase(signal.direction)}입니다. "
        f"성격은 {signal_material_label(signal)}입니다. "
        f"핵심 근거는 {evidence}. 설명력은 {signal.importance_score:.0f}점입니다."
    )


def _direction_weight(signal: ScoredSignal) -> str:
    name = signal_name(signal.signal_id)
    if _price_sanity_limited(signal):
        return f"{_topic(name)} 현재 방향 신호로 싣지 않고, 가격 데이터 점검 항목으로만 둡니다."
    if signal.direction in NEGATIVE_DIRECTIONS:
        return (
            f"{_topic(name)} 지금 부담 쪽 설명력이 더 큽니다. "
            "반대 신호가 있어도 이 부담이 풀리는지가 먼저 읽혀야 해석의 결이 바뀝니다."
        )
    if signal.direction in POSITIVE_DIRECTIONS:
        return (
            f"{_topic(name)} 회복 쪽 단서를 보탭니다. "
            "다만 단독으로 결을 바꾸기보다는 수급·거래량이 같이 붙을 때 설명력이 커집니다."
        )
    if signal.direction == "mixed":
        return (
            f"{_topic(name)} 방향보다 힘의 비교가 중요한 신호입니다. "
            "어느 쪽 자금이 더 오래, 더 크게 남는지가 현재 해석의 갈림점입니다."
        )
    return f"{_topic(name)} 현재 결을 강하게 바꾸기보다 보조 배경으로 읽힙니다."


def signal_reading(signal: ScoredSignal) -> str:
    name = signal_name(signal.signal_id)
    evidence = _evidence_text(signal)
    direction = _direction_phrase(signal.direction)
    material = signal_material_label(signal)
    score_line = (
        f"설명력 {signal.importance_score:.0f}점, 강도 {signal.strength_score:.0f}점, "
        f"최신성 {signal.freshness_score:.0f}점입니다."
    )

    if signal.signal_id == "FLOW_001":
        if signal.direction in NEGATIVE_DIRECTIONS:
            main = "외국인 쪽 매도 압력이 먼저 잡힙니다. 단기 반등 신호가 있어도 수급이 돌아서지 않으면 반등 해석은 제한됩니다."
        elif signal.direction in POSITIVE_DIRECTIONS:
            main = "외국인 수급이 가격을 받치는 쪽으로 읽힙니다. 다만 가격 위치와 거래량이 같이 붙어야 신호가 더 단단해집니다."
        else:
            main = "외국인 수급만으로 방향을 단정하기 어려운 상태입니다. 연속성보다 당일 규모와 가격 반응이 해석력을 더 가릅니다."
    elif signal.signal_id == "FLOW_002":
        main = "기관 수급은 외국인 흐름과 함께 읽어야 합니다. 반대 방향이면 방어 매수인지 방향 전환인지가 핵심입니다."
    elif signal.signal_id == "FLOW_003":
        main = "수급 주체가 서로 다른 방향으로 움직이는 구간입니다. 한쪽이 압도적이지 않으면 가격과 거래량이 해석의 중심이 됩니다."
    elif signal.signal_id == "PRICE_003":
        if _price_sanity_limited(signal):
            main = "가격 데이터가 포지션 평균가와 크게 어긋나 손익률 계산에서는 제외됐습니다. 이 가격 위치는 방향 신호보다 데이터 점검 항목으로 읽습니다."
        else:
            main = "가격은 지지선과 저항선 사이에서 현재 위치를 보여줍니다. 지지선과의 거리가 좁을수록 작은 변동도 손익 해석에 크게 들어옵니다."
    elif signal.signal_id == "TECH_001":
        main = "이동평균은 추세의 기울기를 보는 신호입니다. 단기 가격이 주요 평균선 아래에 있으면 반등 단서보다 회복 여부가 앞에 놓입니다."
    elif signal.signal_id == "TECH_003":
        main = "RSI는 매도 압력이 얼마나 누적됐는지를 보여줍니다. 낮은 RSI는 반등 단서가 될 수 있지만, 수급 압력을 이기는 신호는 아닙니다."
    elif signal.signal_id in {"DISC_001", "DISC_003"}:
        main = _disclosure_current_read(signal)
    elif signal.signal_id == "NEWS_002":
        main = _news_current_read(signal)
    elif signal.signal_id == "PATT_001":
        main = "과거 분포는 현재 조합이 과거에 어떤 결과 범위로 갈렸는지 보여주는 참고 자료입니다. 예측값이 아니라 변동 폭을 가늠하는 자료입니다."
    else:
        main = signal.interpretation

    weight = _direction_weight(signal)
    caveat = f" 한계: {' / '.join(signal.caveats[:2])}." if signal.caveats else ""
    return f"{_topic(name)} {_as_adverb(direction)} 읽힙니다. 신호 성격은 {material}입니다. {weight} {main} 근거는 {evidence}. {score_line}{caveat}"


def _direction_phrase(direction: str) -> str:
    return {
        "bullish": "개선 쪽",
        "bearish": "하방 부담",
        "neutral": "영향 제한",
        "mixed": "혼재",
        "potential_bounce": "반등 단서",
        "correction_risk": "조정 부담",
        "event_risk": "이벤트 부담",
        "bullish_attention": "긍정 재료 주의",
        "bearish_attention": "부정 재료 주의",
    }.get(direction, direction)


def signal_material_label(signal: ScoredSignal) -> str:
    if _price_sanity_limited(signal):
        return "데이터 점검 항목"
    if signal.signal_id == "TECH_003" and signal.direction == "potential_bounce":
        return "호재 확정이 아니라 반등 단서"
    if signal.signal_id == "NEWS_002" and signal.direction == "bearish_attention":
        return "악재성 뉴스 재료"
    if signal.signal_id in {"DISC_001", "DISC_003"} and signal.direction in NEGATIVE_DIRECTIONS:
        return "악재성 공시 부담"
    if signal.signal_id in {"DISC_001", "DISC_003"} and signal.direction in POSITIVE_DIRECTIONS:
        return "호재성 공시 완화"
    if signal.direction in NEGATIVE_DIRECTIONS:
        return "악재성 부담 신호"
    if signal.direction in POSITIVE_DIRECTIONS:
        return "호재성 완화 신호"
    if signal.direction == "mixed":
        return "호재·악재가 맞서는 혼재 신호"
    return "방향성 제한 신호"


def _compact(value: object, limit: int = 220) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _signal_evidence(signal: ScoredSignal | None, limit: int = 2) -> str:
    if signal is None:
        return "연결된 근거가 제한적입니다."
    evidence = [item for item in (signal.evidence or []) if item]
    if evidence:
        return _compact(" / ".join(evidence[:limit]), 180)
    return _compact(signal.interpretation, 180)


def _opposite_signal(top: ScoredSignal | None, signals: list[ScoredSignal]) -> ScoredSignal | None:
    if top is None:
        return None
    if top.direction in NEGATIVE_DIRECTIONS:
        return next((signal for signal in signals if signal.direction in POSITIVE_DIRECTIONS), None)
    if top.direction in POSITIVE_DIRECTIONS:
        return next((signal for signal in signals if signal.direction in NEGATIVE_DIRECTIONS), None)
    return next((signal for signal in signals if signal.direction != top.direction), None)


def _mood_title(bearish_score: float, positive_score: float, top: ScoredSignal | None) -> str:
    if top and top.signal_id in {"DISC_001", "DISC_003", "NEWS_002"}:
        return "이벤트 재평가가 가격을 흔드는 구간"
    if bearish_score >= positive_score * 1.25 and bearish_score > 0:
        return "매도 물량을 먼저 소화하는 구간"
    if positive_score >= bearish_score * 1.25 and positive_score > 0:
        return "회복 단서에 힘이 붙는지 갈리는 구간"
    if bearish_score and positive_score:
        return "압력과 되돌림 단서가 동시에 올라온 구간"
    return "방향을 새로 정리하는 구간"


def market_mood_brief(result: AnalysisResult) -> dict[str, object]:
    """Reframe connected signals into a concrete, report-ready market briefing."""

    signals = sorted_signals(result)
    top = signals[0] if signals else None
    counter = _opposite_signal(top, signals)
    bearish = [signal for signal in signals if signal.direction in NEGATIVE_DIRECTIONS]
    positive = [signal for signal in signals if signal.direction in POSITIVE_DIRECTIONS]
    bearish_score = sum(float(signal.importance_score or 0) for signal in bearish)
    positive_score = sum(float(signal.importance_score or 0) for signal in positive)
    title = _mood_title(bearish_score, positive_score, top)

    profile = result.stock_profile_brief or {}
    market = result.market_detail_brief or {}
    company_read = _compact(profile.get("lead"), 145)
    driver = _compact(profile.get("current_driver"), 240)
    lens = [_compact(item, 210) for item in (market.get("analyst_lens") or [])[:2]]
    pattern_notes = [_compact(item, 190) for item in (profile.get("pattern_notes") or [])[:1]]

    if "실적" in driver and title == "매도 물량을 먼저 소화하는 구간":
        title = "실적 확인 전 매도 물량을 먼저 소화하는 구간"

    if top:
        top_name = signal_name(top.signal_id)
        top_material = signal_material_label(top)
        top_evidence = _signal_evidence(top)
        signal_story = (
            f"현재 해석의 중심은 {top_name}입니다. "
            f"{top_material}로 읽히고, 근거는 {top_evidence}입니다. "
            f"중요도 {float(top.importance_score or 0):.0f}점이라 이번 브리핑의 앞쪽에 놓입니다."
        )
    else:
        top_name = "핵심 신호"
        signal_story = "현재는 첫 줄에 놓을 만큼 강한 신호가 부족합니다. 데이터 원천과 가격 반응을 먼저 정리해야 하는 상태입니다."

    if counter:
        counter_story = (
            f"반대편에서는 {signal_name(counter.signal_id)}이 잡힙니다. "
            f"{signal_material_label(counter)}이며, 근거는 {_signal_evidence(counter, 1)}입니다. "
            "이 신호가 커지면 현재 분위기의 결이 바뀔 수 있습니다."
        )
    else:
        counter_story = "반대편에서 현재 흐름을 뚜렷하게 꺾는 신호는 약합니다."

    if bearish_score >= positive_score * 1.25 and bearish_score > 0:
        tone = "지금 분위기는 회복 기대보다 남은 부담을 먼저 가격에 반영하는 쪽입니다."
    elif positive_score >= bearish_score * 1.25 and positive_score > 0:
        tone = "지금 분위기는 눌림보다 회복 단서가 얼마나 이어지는지에 관심이 붙은 쪽입니다."
    elif bearish_score and positive_score:
        tone = "지금 분위기는 한쪽으로 단정되지 않고, 매도 압력과 반등 단서가 같은 화면에 올라와 있습니다."
    else:
        tone = "지금 분위기는 새 방향을 만들 만큼 강한 신호가 아직 모이지 않았습니다."

    lead_parts = [item for item in [company_read, driver, tone] if item]
    if not lead_parts:
        lead_parts = [directional_read(result)]
    lead = " ".join(lead_parts)

    lines = [signal_story, counter_story]
    lines.extend(lens)
    lines.extend(pattern_notes)

    badges = []
    if top:
        badges.append(("첫 줄", top_name))
        badges.append(("신호 성격", signal_material_label(top)))
    badges.append(("압력", f"{len(bearish)}개"))
    badges.append(("회복 단서", f"{len(positive)}개"))

    return {
        "title": title,
        "lead": _compact(lead, 520),
        "signal_story": signal_story,
        "counter_story": counter_story,
        "lines": lines[:5],
        "badges": badges,
    }


def flow_assessment_brief(result: AnalysisResult) -> dict[str, object]:
    """Put the final flow read at the top without turning it into a trade call."""

    signals = sorted_signals(result)
    top = signals[0] if signals else None
    counter = _opposite_signal(top, signals)
    pressure = [signal for signal in signals if signal.direction in NEGATIVE_DIRECTIONS]
    recovery = [signal for signal in signals if signal.direction in POSITIVE_DIRECTIONS]
    pressure_score = sum(float(signal.importance_score or 0) for signal in pressure)
    recovery_score = sum(float(signal.importance_score or 0) for signal in recovery)
    event_signals = [
        signal for signal in signals
        if signal.signal_id in {"DISC_001", "DISC_003", "NEWS_002"} or signal.direction == "event_risk"
    ]

    if not top:
        return {
            "label": "종합평가",
            "title": "신호 축적 전 구간",
            "tone": "neutral",
            "one_line": "현재는 흐름을 한쪽으로 읽을 만큼 강한 신호가 아직 부족합니다. 가격, 수급, 뉴스 중 어느 축이 먼저 힘을 얻는지부터 봐야 합니다.",
            "why": "설명력 높은 신호가 충분히 연결되지 않았습니다.",
            "pressure_score": pressure_score,
            "recovery_score": recovery_score,
        }

    top_name = signal_name(top.signal_id)
    top_material = signal_material_label(top)
    top_evidence = _signal_evidence(top, 2)
    counter_text = ""
    if counter:
        counter_text = (
            f"다만 {signal_name(counter.signal_id)}이 반대편에 있어, "
            f"{_signal_evidence(counter, 1)}이 흐름을 약하게 만들 수 있습니다."
        )

    if event_signals and top in event_signals and abs(pressure_score - recovery_score) <= max(18, top.importance_score * 0.45):
        title = "이벤트 재평가 흐름"
        tone = "watch"
        one_line = (
            f"현재 종합평가는 이벤트 재평가 흐름입니다. {top_name}이 앞에 놓이고, "
            f"가격은 새 재료인지 이미 반영된 재료인지에 따라 다시 흔들릴 수 있습니다."
        )
        why = f"{top_name}의 성격은 {top_material}이고, 근거는 {top_evidence}입니다. {counter_text}".strip()
    elif pressure_score >= recovery_score * 1.18 and pressure_score > 0:
        title = "하방 압력 우위"
        tone = "negative"
        one_line = (
            f"현재 종합평가는 하방 압력이 더 선명한 흐름입니다. {top_name}이 앞에 있고, "
            "회복 단서보다 매도 압력과 가격 부담이 먼저 읽힙니다."
        )
        why = f"{top_name}은 {top_material}이며, 근거는 {top_evidence}입니다. {counter_text}".strip()
    elif recovery_score >= pressure_score * 1.18 and recovery_score > 0:
        title = "회복 단서 우위"
        tone = "positive"
        one_line = (
            f"현재 종합평가는 회복 단서가 더 앞에 나온 흐름입니다. {top_name}이 중심이고, "
            "남은 부담 신호가 이 흐름을 꺾는지가 핵심입니다."
        )
        why = f"{top_name}은 {top_material}이며, 근거는 {top_evidence}입니다. {counter_text}".strip()
    elif pressure and recovery:
        title = "압력과 회복 단서의 맞물림"
        tone = "mixed"
        one_line = (
            "현재 종합평가는 한쪽으로 닫힌 흐름이 아니라 압력과 회복 단서가 맞물린 상태입니다. "
            f"첫 줄은 {top_name}이지만, 반대 신호가 같이 있어 다음 가격 반응이 중요합니다."
        )
        why = f"{top_name}은 {top_material}이며, 근거는 {top_evidence}입니다. {counter_text}".strip()
    else:
        title = "방향 확인 전 신호 축적"
        tone = "neutral"
        one_line = (
            f"현재 종합평가는 {top_name}을 중심으로 신호를 쌓는 구간입니다. "
            "다른 축의 설명력이 아직 약해 흐름이 완전히 굳어졌다고 보기는 어렵습니다."
        )
        why = f"{top_name}은 {top_material}이며, 근거는 {top_evidence}입니다."

    return {
        "label": "종합평가",
        "title": title,
        "tone": tone,
        "one_line": _compact(one_line, 260),
        "why": _compact(why, 360),
        "pressure_score": round(pressure_score, 1),
        "recovery_score": round(recovery_score, 1),
    }


def pattern_basis_read(pattern_result) -> str:
    if pattern_result is None:
        return "과거 패턴은 현재 브리핑에서 제외됐습니다. 연결된 표본이 부족하거나 데이터 원천이 제한된 상태입니다."
    method_label = {
        "exact_match": "현재 신호 조합과 거의 같은 구간",
        "relaxed_match": "핵심 축이 같은 구간",
        "loose_match": "방향 축만 넓게 맞춘 구간",
        "mock_similar_case": "샘플 기준 유사 구간",
    }.get(getattr(pattern_result, "match_method", ""), "유사 신호 조합")
    return (
        f"여기서 과거 패턴은 {method_label}을 모은 표본입니다. "
        "비교 축은 RSI 구간, 20일선 위치, 외국인 흐름, 거래량 변화, 가격 위치입니다. "
        f"현재 표본 수는 {getattr(pattern_result, 'sample_count', 0)}건이고 평균 유사도는 "
        f"{float(getattr(pattern_result, 'avg_similarity', 0) or 0):.0f}%입니다. "
        "이 값은 다음 가격을 맞히는 답이 아니라, 비슷한 조건 이후 움직임이 어느 쪽으로 갈렸는지 보는 참고선입니다."
    )


def pattern_case_title(case: dict[str, Any]) -> str:
    return str(case.get("label") or case.get("date") or "대표 사례")


def pattern_case_lines(case: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    if case.get("issue"):
        lines.append(f"당시 이슈: {case['issue']}")
    if case.get("situation"):
        lines.append(f"당시 상황: {case['situation']}")
    if case.get("event"):
        lines.append(f"확인 이벤트: {case['event']}")
    if case.get("date") and not lines:
        lines.append(
            f"{case['date']} 표본입니다. 당시 RSI·이동평균·외국인 흐름이 현재와 비슷하게 잡혔습니다."
        )
    if case.get("return_5d") is not None:
        lines.append(f"이후 5거래일 수익률은 {float(case['return_5d']):+.2f}%였습니다.")
    if case.get("outcome"):
        lines.append(f"이후 결과: {case['outcome']}")
    lines.append("이 사례는 방향을 단정하는 자료가 아니라, 비슷한 조건에서 흔들림과 확인 포인트가 어떻게 갈렸는지 보는 참고 자료입니다.")
    return [_compact(line, 260) for line in lines if line]


def pattern_case_plain(case: dict[str, Any]) -> str:
    return f"{pattern_case_title(case)}: " + " ".join(pattern_case_lines(case))


def directional_read(result: AnalysisResult) -> str:
    signals = sorted_signals(result)
    if not signals:
        return "현재는 방향을 읽을 만큼 연결된 신호가 부족합니다."

    bearish = [s for s in signals if s.direction in NEGATIVE_DIRECTIONS]
    positive = [s for s in signals if s.direction in POSITIVE_DIRECTIONS]
    bearish_score = sum(float(s.importance_score or 0) for s in bearish)
    positive_score = sum(float(s.importance_score or 0) for s in positive)
    top = signals[0]
    top_name = signal_name(top.signal_id)

    if bearish_score >= positive_score * 1.25 and bearish:
        return (
            "현재 판독은 방어보다 부담 쪽이 더 선명합니다. "
            f"{top_name}이 그 흐름을 가장 강하게 설명하고, 반등 단서는 아직 보조 위치입니다."
        )
    if positive_score >= bearish_score * 1.25 and positive:
        return (
            "현재 판독은 부담 완화 쪽으로 조금 더 기울어 있습니다. "
            f"{top_name}이 그 흐름을 가장 강하게 설명하고, 남은 부담 신호가 이 흐름을 꺾는지가 관건입니다."
        )
    if bearish and positive:
        return (
            "현재 판독은 한쪽으로 완전히 닫히지 않았지만, 압력 신호와 회복 단서가 맞서는 구간입니다. "
            f"우선순위는 {top_name}에 있고, 반대 신호는 그 흐름을 약화시키는지 보는 역할입니다."
        )
    return (
        f"현재 판독은 {top_name}을 중심으로 시작합니다. "
        "다른 신호의 설명력이 약해, 지금은 이 신호가 가격과 포지션 압박을 가장 많이 설명합니다."
    )


def situation_brief(result: AnalysisResult) -> dict[str, object]:
    signals = sorted_signals(result)
    top_signal = signals[0] if signals else None
    bearish = [s for s in signals if s.direction in NEGATIVE_DIRECTIONS]
    positive = [s for s in signals if s.direction in POSITIVE_DIRECTIONS]
    flow = _pick_signal(signals, "FLOW_001", "FLOW_002", "FLOW_003")
    price = _pick_signal(signals, "PRICE_003", "PRICE_001", "PRICE_002")
    tech = _pick_signal(signals, "TECH_003", "TECH_001")
    event = _pick_signal(signals, "DISC_001", "DISC_003", "NEWS_002")

    if bearish and positive:
        frame = "압력 신호가 남아 있지만 반등 단서도 같이 잡힌 구간"
    elif bearish:
        frame = "수급과 가격 압력이 앞에 놓인 방어적 점검 구간"
    elif positive:
        frame = "반등 또는 개선 신호가 앞에 나온 관찰 구간"
    else:
        frame = "방향성이 강하게 한쪽으로 모이지 않은 관망 구간"

    top_name = signal_name(top_signal.signal_id) if top_signal else "핵심 신호"
    title = f"{frame}"
    lead = directional_read(result)
    lines = [
        _signal_sentence("수급", flow),
        _signal_sentence("가격 위치", price),
        _signal_sentence("기술 지표", tech),
        _signal_sentence("공시·뉴스", event),
    ]
    if result.conflict_results:
        conflict = result.conflict_results[0]
        involved = ", ".join(signal_name(sid) for sid in conflict.signals_involved)
        lines.append(f"{involved} 사이에서 엇갈림이 발생했습니다. {conflict.user_explanation}")
    else:
        lines.append("핵심 신호끼리 강한 충돌은 제한적입니다. 새 공시나 급격한 가격 반응이 나오면 우선순위는 다시 계산됩니다.")

    badges = [
        ("압력 신호", f"{len(bearish)}개"),
        ("반등 단서", f"{len(positive)}개"),
        ("충돌", f"{len(result.conflict_results)}건"),
    ]
    if result.pattern_result:
        outcomes = result.pattern_result.outcomes or {}
        badges.append(("과거 분포", f"하락 {outcomes.get('down_ratio', 0)}% · 상승 {outcomes.get('up_ratio', 0)}%"))
    return {"title": title, "lead": lead, "lines": lines, "badges": badges}

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from finsight.models import AnalysisResult, DecisionCriteria, ScoredSignal, UserRequest
from finsight.presentation_reading import checked_results, directional_read, flow_assessment_brief, market_mood_brief, pattern_basis_read, pattern_case_plain, signal_material_label, situation_brief
from finsight.presentation_reading import official_disclosure_brief
from finsight.presentation_reading import signal_name as presentation_signal_name


ACTION_LABELS = {
    "sell": "매도 검토",
    "buy": "매수 검토",
    "analysis": "거래 후 분석",
}

PERIOD_LABELS = {
    "tomorrow": "내일",
    "1d": "내일",
    "1w": "1주",
    "1m": "1개월",
    "3m_plus": "3개월 이상",
}

POSITION_LABELS = {
    "strong_profit": "큰 수익 구간",
    "profit": "수익 구간",
    "near_break_even": "손익분기 근처",
    "loss": "손실 구간",
    "large_loss": "큰 손실 구간",
}

RISK_MODE_LABELS = {
    "loss_control": "손실 관리",
    "profit_protection": "수익 보호",
    "entry_timing": "진입 검토",
    "post_trade_learning": "거래 복기",
}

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
    "PATT_001": "과거 유사 사례",
}

DIRECTION_LABELS = {
    "bullish": "개선 쪽",
    "bearish": "하방 부담",
    "neutral": "영향 제한",
    "mixed": "혼재",
    "potential_bounce": "반등 단서",
    "correction_risk": "조정 부담",
    "event_risk": "이벤트 부담",
    "bullish_attention": "긍정 재료 주의",
    "bearish_attention": "부정 재료 주의",
}

NEGATIVE_DIRECTIONS = {"bearish", "bearish_attention", "correction_risk", "event_risk"}
POSITIVE_DIRECTIONS = {"bullish", "bullish_attention", "potential_bounce"}


def _label(mapping: dict[str, str], value: str | None, fallback: str = "미정의") -> str:
    if value is None:
        return fallback
    return mapping.get(value, value)


def _signal_name(signal_id: str) -> str:
    return SIGNAL_NAMES.get(signal_id, signal_id)


def _direction(direction: str) -> str:
    return DIRECTION_LABELS.get(direction, direction)


def _fmt_pct(value: float | None) -> str:
    if value is None:
        return "미정의"
    return f"{value:+.2f}%"


def _fmt_price(value: float | int | None) -> str:
    if value is None:
        return "미입력"
    return f"{float(value):,.0f}원"


def _fmt_days(value: int | None, empty: str = "미입력") -> str:
    if value is None:
        return empty
    return f"{value}일"


def _timing_quality(value: str | None) -> str:
    return {
        "complete": "체결일·시간 입력",
        "date_only": "체결일 기준",
        "price_only": "가격 기준",
        "missing": "입력 부족",
    }.get(value or "", "입력 부족")


def _short_lines(items: list[str], limit: int = 3) -> str:
    return " / ".join(items[:limit]) if items else "근거 제한"


def _compact(text: object, limit: int = 180) -> str:
    value = " ".join(str(text or "").split())
    if len(value) <= limit:
        return value
    return value[: limit - 3].rstrip() + "..."


def _compact_join(items: list[object], limit: int = 520) -> str:
    return _compact(" ".join(str(item) for item in items if item), limit)


def _checked_result_summaries(
    result: AnalysisResult,
    conditions: list[str] | None,
    limit: int = 3,
    detail_limit: int = 150,
) -> list[str]:
    return [
        f"{item.headline}: {_compact(item.detail, detail_limit)}"
        for item in checked_results(result, conditions, limit)
    ]


def _report_text(text: object) -> str:
    cleaned = str(text)
    replacements = {
        " sell": " 매도",
        " buy": " 매수",
        "sell": "매도",
        "buy": "매수",
        " · ": " / ",
        " vs ": " 대 ",
        "5d": "5일",
        "Mock Mode:": "샘플 데이터:",
        "Mock": "샘플",
        "Fallback": "보완 데이터",
    }
    for source, target in replacements.items():
        cleaned = cleaned.replace(source, target)
    return cleaned


def _sorted_signals(result: AnalysisResult) -> list[ScoredSignal]:
    signals = result.priority_signals + result.supporting_signals + result.reference_signals
    return sorted(signals, key=lambda signal: signal.importance_score, reverse=True)


def _first_signal(result: AnalysisResult) -> ScoredSignal | None:
    signals = _sorted_signals(result)
    return signals[0] if signals else None


def _source_label(value: object) -> str:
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
        return "실시간"
    return str(value or "미정의")


def _severity_label(value: str | None) -> str:
    return {
        "high": "높음",
        "medium": "중간",
        "low": "낮음",
    }.get(str(value or "").lower(), str(value or "미정의"))


def _conflict_type_label(value: str) -> str:
    return {
        "rsi_oversold_vs_flow_negative": "RSI 반등 신호 대 외국인 매도",
        "negative_news_already_reflected": "부정 뉴스 대 가격 반영",
        "foreign_sell_vs_institution_buy": "외국인 매도 대 기관 매수",
    }.get(value, value)


def _conflict_basis(conflict: Any) -> str:
    adjustments = [
        str(item.get("reason", ""))
        for item in (getattr(conflict, "adjustments", []) or [])
        if isinstance(item, dict) and item.get("reason")
    ]
    criteria = list(getattr(conflict, "decision_criteria", []) or [])[:2]
    parts = []
    if getattr(conflict, "why_dominant", ""):
        parts.append(getattr(conflict, "why_dominant"))
    if adjustments:
        parts.append("조정 근거: " + " / ".join(adjustments[:2]))
    if criteria:
        parts.append("읽은 항목: " + " / ".join(criteria))
    return " ".join(parts) or getattr(conflict, "user_explanation", "")


def _pattern_case_lines(cases: list[dict[str, Any]], limit: int = 3) -> list[str]:
    if not cases:
        return ["패턴 DB에 대표 사례 원문이 연결되지 않아 분포와 신호 조합만 표시합니다."]
    return [_compact(pattern_case_plain(case), 300) for case in cases[:limit]]


def _quality_status_label(status: str) -> str:
    return {
        "ok": "정상",
        "stale": "후행",
        "partial": "일부 제한",
        "no_data": "정상 응답·데이터 없음",
        "unavailable": "조회 실패",
        "invalid": "검증 실패",
        "degraded": "품질 저하",
    }.get(status, status)


def _dataset_label(dataset: str) -> str:
    return {
        "price": "가격",
        "flow": "수급",
        "technical": "기술지표",
        "disclosure": "공시",
        "news": "뉴스",
        "pattern": "패턴 DB",
    }.get(dataset, dataset)


def _quality_lines(status: dict[str, Any]) -> list[str]:
    dataset_quality = status.get("dataset_quality") or {}
    lines = [
        "점수 산식은 완성도 30%, 최신성 25%, 스키마 검증 20%, 교차 검증 10%, 소스 신뢰도 15%입니다."
    ]
    for dataset, item in dataset_quality.items():
        lines.append(
            f"{_dataset_label(dataset)} {float(item.get('quality_score', 0)):g}점 "
            f"({_quality_status_label(str(item.get('quality_status', '')))}, {item.get('source', 'source')}): "
            f"완성도 {item.get('completeness_score', 0)}, 최신성 {item.get('freshness_score', 0)}, "
            f"스키마 {item.get('schema_validity_score', 0)}, 교차 {item.get('cross_source_consistency_score', 0)}, "
            f"소스 {item.get('source_reliability_score', 0)}"
        )
    return lines


def _signal_report_line(signal: ScoredSignal) -> str:
    evidence = " / ".join(signal.evidence[:2]) if signal.evidence else signal.interpretation
    if signal.direction in NEGATIVE_DIRECTIONS:
        read = "지금은 부담 쪽 설명력이 더 큽니다."
    elif signal.direction in POSITIVE_DIRECTIONS:
        read = "회복 단서를 보태지만 단독으로 결을 바꾸는 신호는 아닙니다."
    elif signal.direction == "mixed":
        read = "방향보다 힘의 비교가 핵심입니다."
    else:
        read = "현재 결을 강하게 바꾸기보다 보조 배경으로 읽힙니다."
    return (
        f"{_signal_name(signal.signal_id)} · {_direction(signal.direction)} · "
        f"{signal_material_label(signal)} · 설명력 {signal.importance_score:.0f}: {read} 근거는 {_compact(evidence, 120)}."
    )


def _position_context_text(result: AnalysisResult, entry_price: Any, current_price: Any, timing_quality: str) -> str:
    basis = result.position_basis or {}
    context = result.user_context
    pnl = context.pnl_pct
    current_source = basis.get("current_price_source")
    source_text = (
        "시장 데이터 기준 현재가"
        if current_source == "market_data"
        else "현재가 미반영"
        if current_source == "missing"
        else "입력 현재가"
    )
    holding_days = basis.get("holding_calendar_days")
    trading_days = basis.get("holding_trading_days")

    if pnl is None:
        read = "손익률 계산에 필요한 가격 정보가 충분하지 않아, 포지션 맥락은 시장 신호 중심으로만 읽습니다."
    elif -3 <= float(pnl) <= 3:
        read = (
            f"현재 손익률은 {_fmt_pct(pnl)}로 손익분기 근처입니다. "
            "가격이 조금만 밀려도 손실 쪽 심리가 커지고, 지지선 위에서 버티면 회복 기대가 빠르게 살아나는 구간입니다. "
            "수급 압력, 지지선과의 거리, 새 공시가 어느 쪽으로 힘을 보태는지가 핵심입니다."
        )
    elif float(pnl) < -3:
        read = (
            f"현재 손익률은 {_fmt_pct(pnl)}입니다. "
            "손실률만 보면 판단이 급해질 수 있어, 진입 이후 수급·공시·가격 위치가 실제로 나빠졌는지부터 분리해서 읽습니다."
        )
    else:
        read = (
            f"현재 손익률은 {_fmt_pct(pnl)}입니다. "
            "수익을 훼손할 만한 새 수급 이탈, 공시 변화, 가격 이탈이 생겼는지가 먼저 읽힙니다."
        )

    return (
        f"{read} 진입가 {_fmt_price(entry_price)}, 현재가 {_fmt_price(current_price)}({source_text}), "
        f"보유기간 {_fmt_days(holding_days)}, 거래일 기준 {_fmt_days(trading_days, '미산정')}. "
        f"입력 상태는 {timing_quality}. 현재 질문은 '{context.primary_question}'입니다."
    )


def _since_entry_lines(changes: list[str]) -> list[str]:
    mapping = {
        "외국인 순매도 지속": "수급 압력 지속: 진입 이후 외국인 매도가 이어졌습니다. 손익분기 근처에서는 반등 기대보다 가격을 눌러두는 압력으로 먼저 작동합니다.",
        "기관 순매도 지속": "기관 수급 약화: 진입 이후 기관도 매도 쪽으로 기울었습니다. 방어 매수가 약해진 상태라면 지지선 이탈 때 가격이 더 쉽게 흔들릴 수 있습니다.",
        "20일선 하회": "단기 추세선 이탈: 현재가가 20일 이동평균 아래에 있는 상태입니다.",
        "RSI 과매도 구간 접근": "반등 단서 발생: RSI가 낮아져 단기 반등 단서는 생겼습니다. 다만 수급이 계속 빠지면 반등은 짧게 끝날 수 있어 거래량 회복이 같이 붙는지가 중요합니다.",
        "예정 공시 이벤트 확인": "이벤트 재평가 구간: 예정 공시가 남아 있습니다. 숫자와 설명이 기대보다 약하면 부담이 이어지고, 이미 반영된 악재라면 가격 반응은 수급 쪽으로 넘어갈 수 있습니다.",
    }
    if not changes:
        return ["진입 이후 두드러진 변화는 제한적으로 잡혔습니다."]
    return [mapping.get(item, f"진입 이후 변화: {item}") for item in changes[:4]]


@dataclass
class NarrativeReport:
    title: str
    subtitle: str
    generated_at: str
    subject: str
    flow_assessment_title: str
    flow_assessment_read: str
    flow_assessment_why: str
    quick_read: str
    stock_profile_read: str
    stock_profile_lines: list[str]
    status_title: str
    status_read: str
    official_disclosure_read: str
    market_detail_lines: list[str]
    position_read: str
    next_checks: list[str]
    checked_result_lines: list[str]
    since_entry_lines: list[str]
    position_metrics: list[tuple[str, str]]
    source_status: str
    situation_read: str
    first_check_read: str
    conflict_read: str
    pattern_read: str
    pattern_case_lines: list[str]
    criteria_read: str
    risk_note: str
    data_note: str
    top_signals: list[ScoredSignal]
    criteria: list[DecisionCriteria]
    pattern_outcomes: dict[str, Any]
    confidence: dict[str, Any]
    legal_caveat: str


def build_narrative_report(result: AnalysisResult, request: UserRequest) -> NarrativeReport:
    context = result.user_context
    summary = result.summary_30s or {}
    basis = result.position_basis or {}
    trade_context = result.trade_context
    top_signal = _first_signal(result)
    company = request.company_name or request.symbol
    action = _label(ACTION_LABELS, context.action)
    period = _label(PERIOD_LABELS, context.period)
    position = _label(POSITION_LABELS, context.position_state)
    risk_mode = _label(RISK_MODE_LABELS, context.risk_mode)
    pnl_text = _fmt_pct(context.pnl_pct)
    top_name = _signal_name(top_signal.signal_id) if top_signal else "핵심 신호"
    top_direction = _direction(top_signal.direction) if top_signal else "미정의"
    priority = top_signal.importance_score if top_signal else 0
    confidence = result.explanation.get("explanation_confidence", {})
    first_check_name = _signal_name(summary.get("first_check") or top_signal.signal_id) if top_signal else "핵심 신호"
    entry_price = basis.get("entry_price")
    current_price = basis.get("current_price")
    holding_days = basis.get("holding_calendar_days")
    trading_days = basis.get("holding_trading_days")
    timing_quality = _timing_quality(trade_context.trade_timing_quality if trade_context else None)
    signals = _sorted_signals(result)
    bearish = [s for s in signals if s.direction in {"bearish", "bearish_attention", "correction_risk"}]
    bounce = [s for s in signals if s.direction in {"bullish", "bullish_attention", "potential_bounce"}]
    flow = [s for s in signals if s.category == "flow"]
    flow_text = _short_lines([_signal_name(s.signal_id) for s in flow], 2)
    pressure_text = _short_lines([_signal_name(s.signal_id) for s in bearish], 2)
    bounce_text = _short_lines([_signal_name(s.signal_id) for s in bounce], 2)

    mood = market_mood_brief(result)
    flow_assessment = flow_assessment_brief(result)
    quick_read = (
        f"{period} 관점의 {action} 리포트입니다. "
        f"포지션은 {position}, 손익률은 {pnl_text}. "
        f"종합평가는 {flow_assessment.get('title')}입니다. "
        f"{_compact(mood.get('lead') or directional_read(result), 460)} "
        f"중심 신호는 {first_check_name}, 설명력은 {priority:.0f}입니다."
    )

    brief = situation_brief(result)
    status_title = str(mood.get("title") or brief["title"])
    status_read = _compact_join(
        [mood.get("lead")] + list((mood.get("lines") or brief.get("lines", []))[:3]),
        620,
    )
    stock_profile = result.stock_profile_brief or {}
    stock_profile_read = " ".join(
        str(item)
        for item in [
            stock_profile.get("lead"),
            stock_profile.get("current_driver"),
        ]
        if item
    )
    stock_profile_lines = [
        _compact(item, 165)
        for item in (
            list(stock_profile.get("traits") or [])[:3]
            + list(stock_profile.get("pattern_notes") or [])[:1]
        )
    ]
    disclosure_brief = official_disclosure_brief(result)
    official_disclosure_read = ""
    if disclosure_brief:
        official_disclosure_read = (
            f"{disclosure_brief['title']} "
            + _compact_join(list(disclosure_brief.get("lines", []))[:2], 430)
        )
    market_detail = result.market_detail_brief or {}
    market_detail_lines = [
        _compact(item, 165)
        for item in (
            (market_detail.get("analyst_lens") or [])[:2]
            + (market_detail.get("bullets") or [])[:1]
        )
    ]

    position_read = _position_context_text(result, entry_price, current_price, timing_quality)

    next_checks = list(result.next_checks or [])[:3]
    if not next_checks and result.decision_criteria:
        for criteria in result.decision_criteria:
            for item in criteria.confirmation_conditions:
                if item not in next_checks:
                    next_checks.append(item)
                if len(next_checks) >= 3:
                    break
            if len(next_checks) >= 3:
                break
    checked_result_lines = [
        f"{item.headline}: {_compact(item.detail, 115)}"
        for item in checked_results(result, next_checks or None, 3)
    ]

    position_metrics = [
        ("진입가", _fmt_price(entry_price)),
        ("현재가", _fmt_price(current_price)),
        ("손익률", pnl_text),
        ("보유기간", _fmt_days(holding_days)),
        ("거래일", _fmt_days(trading_days, "미산정")),
        ("맥락 품질", timing_quality),
    ]

    situation_read = (
        f"질문의 중심은 '{context.primary_question}'입니다. "
        f"{risk_mode} 관점에서는 현재 결을 먼저 정리해야 합니다. "
        f"{_compact(mood.get('signal_story') or directional_read(result), 420)} "
        f"그래서 본문은 {top_name}의 지속성, 가격 위치, 반대 신호의 힘을 이 순서로 읽습니다."
    )

    if top_signal:
        first_check_read = (
            f"{top_name}은 {period} 관점에서 가장 앞에 놓이는 신호입니다. "
            f"강도 {top_signal.strength_score:.0f}, 최신성 {top_signal.freshness_score:.0f}, 신뢰도 {top_signal.reliability_score:.0f}입니다. "
            f"이 신호가 앞에 놓이는 이유는 현재 방향을 가장 크게 설명하기 때문입니다."
        )
    else:
        first_check_read = "현재 해석의 중심 신호가 충분히 형성되지 않았습니다. 데이터 품질과 신호 연결성이 제한적입니다."

    if result.conflict_results:
        conflict_parts = []
        for conflict in result.conflict_results[:2]:
            involved = ", ".join(_signal_name(sid) for sid in conflict.signals_involved)
            conflict_parts.append(
                f"{involved}: {_compact(conflict.user_explanation, 220)} 현재 읽힌 결과는 "
                f"{_short_lines([item.headline for item in checked_results(result, conflict.decision_criteria, 2)], 2)}입니다."
            )
        conflict_read = " ".join(conflict_parts)
    else:
        conflict_read = "현재 핵심 신호 사이의 큰 충돌은 제한적입니다. 단, 새 공시나 급격한 가격 반응이 생기면 읽는 순서는 다시 바뀔 수 있습니다."

    pattern_outcomes = result.pattern_result.outcomes if result.pattern_result else {}
    if result.pattern_result:
        up = pattern_outcomes.get("up_ratio", 0)
        down = pattern_outcomes.get("down_ratio", 0)
        flat = pattern_outcomes.get("flat_ratio", 100 - up - down)
        avg_return = pattern_outcomes.get("avg_return", 0)
        volatility = pattern_outcomes.get("volatility", 0)
        pattern_read = (
            f"과거 유사 신호 조합은 {result.pattern_result.sample_count}건입니다. "
            f"{result.pattern_result.outcome_window_focus} 기준 결과 분포는 상승 {up}%, 하락 {down}%, 횡보 {flat}%입니다. "
            f"평균 수익률은 {avg_return:+.2f}%, 변동성은 {volatility:.1f}%였습니다. "
            f"이 숫자는 가능 결과의 범위를 보는 참고 자료입니다. {pattern_basis_read(result.pattern_result)}"
        )
        pattern_case_text = _pattern_case_lines(result.pattern_result.representative_cases[:2])
    else:
        pattern_read = "과거 유사 사례 데이터가 연결되지 않아 현재 브리핑에서는 패턴 분포를 제외했습니다."
        pattern_case_text = []

    if result.decision_criteria:
        criteria_sentences = []
        for criteria in result.decision_criteria[:3]:
            read_lines = _checked_result_summaries(result, criteria.confirmation_conditions, 2, 105)
            criteria_sentences.append(
                f"{criteria.label}안은 {criteria.title}입니다. 현재 읽힌 결과는 "
                f"{_short_lines(read_lines, 2)}입니다."
            )
        criteria_read = " ".join(criteria_sentences)
    else:
        criteria_read = "현재 기준에서는 A/B/C 검토 기준이 충분히 생성되지 않았습니다."

    risk_note = (
        "이 문서는 검토 기준을 정리한 자료입니다. "
        "신호 설명력, 과거 분포, 충돌 해석은 최종 결정 전 검토 자료로만 사용합니다. "
        "가격 급변, 공시 정정, 외부 이벤트가 발생하면 브리핑을 다시 생성해야 합니다."
    )

    data_quality = result.data_quality or {}
    data_source_status = result.data_source_status or {}
    source = data_quality.get("source", "unknown")
    completeness = data_quality.get("completeness")
    completeness_text = "미측정" if completeness is None else f"{float(completeness) * 100:.0f}%"
    limitations = " ".join(result.data_limitations[:4])
    data_note = f"데이터 기준은 {_source_label(source)}, 완성도는 {completeness_text}입니다. {limitations}"
    live_sources = data_source_status.get("live_sources_used", []) or []
    fallback_sources = data_source_status.get("fallback_sources_used", []) or []
    if fallback_sources:
        source_status = f"보완 데이터: {', '.join(fallback_sources[:5])}"
    elif live_sources:
        source_status = f"실시간 반영: {', '.join(live_sources[:5])}"
    else:
        source_status = f"데이터 기준: {_source_label(source)}"

    return NarrativeReport(
        title="Financial Decision Interpretation Intelligence",
        subtitle=f"{company} · {request.symbol} 개인 투자 상황 및 포지션 맞춤형 시그널 브리핑",
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        subject=f"{company} · {request.symbol}",
        flow_assessment_title=str(flow_assessment.get("title", "현재 흐름 판독")),
        flow_assessment_read=str(flow_assessment.get("one_line", "")),
        flow_assessment_why=str(flow_assessment.get("why", "")),
        quick_read=quick_read,
        stock_profile_read=stock_profile_read,
        stock_profile_lines=stock_profile_lines,
        position_read=position_read,
        next_checks=next_checks,
        checked_result_lines=checked_result_lines,
        since_entry_lines=_since_entry_lines(result.since_entry_changes or []),
        position_metrics=position_metrics,
        source_status=source_status,
        status_title=status_title,
        status_read=status_read,
        official_disclosure_read=official_disclosure_read,
        market_detail_lines=market_detail_lines,
        situation_read=situation_read,
        first_check_read=first_check_read,
        conflict_read=conflict_read,
        pattern_read=pattern_read,
        pattern_case_lines=pattern_case_text,
        criteria_read=criteria_read,
        risk_note=risk_note,
        data_note=data_note,
        top_signals=_sorted_signals(result)[:6],
        criteria=result.decision_criteria[:3],
        pattern_outcomes=pattern_outcomes,
        confidence=confidence,
        legal_caveat=result.legal_caveat,
    )


def _pdf_font_path() -> str | None:
    candidates = [
        "files/fonts/malgun.ttf",
        "files/fonts/malgunbd.ttf",
        "files/fonts/Malgun Gothic.ttf",
        "assets/fonts/malgun.ttf",
        "assets/fonts/Malgun Gothic.ttf",
        "/Library/Fonts/malgun.ttf",
        "/Library/Fonts/malgunbd.ttf",
        "/Library/Fonts/Malgun Gothic.ttf",
        "/System/Library/Fonts/Malgun Gothic.ttf",
        str(Path.home() / "Library/Fonts/malgun.ttf"),
        str(Path.home() / "Library/Fonts/Malgun Gothic.ttf"),
        "/System/Library/Fonts/Supplemental/Malgun Gothic.ttf",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/System/Library/Fonts/Supplemental/NotoSansGothic-Regular.ttf",
        "/System/Library/Fonts/AppleSDGothicNeo.ttc",
        "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
        "/Library/Fonts/AppleGothic.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    return None


def generate_decision_pdf(result: AnalysisResult, request: UserRequest) -> bytes:
    try:
        from fpdf import FPDF
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("PDF 생성 라이브러리 fpdf가 필요합니다.") from exc

    font_path = _pdf_font_path()
    if not font_path:
        raise RuntimeError("한글 PDF 폰트를 찾지 못했습니다.")

    report = build_narrative_report(result, request)
    class DecisionBriefPDF(FPDF):
        def footer(self) -> None:
            self.set_y(-12)
            self.set_font("KR", size=8)
            self.set_text_color(99, 110, 123)
            self.cell(0, 5, f"Financial Decision Interpretation Intelligence · {self.page_no()}", align="C")

    pdf = DecisionBriefPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.set_margins(16, 16, 16)
    pdf.add_font("KR", "", font_path, uni=True)
    pdf.add_font("KR", "B", font_path, uni=True)
    pdf.add_page()

    ink = (31, 39, 50)
    muted = (99, 110, 123)
    teal = (40, 124, 122)
    navy = (32, 42, 55)
    line = (217, 222, 231)
    pale = (247, 249, 252)
    amber = (168, 101, 0)
    red = (178, 59, 69)

    def set_font(size: int = 10, style: str = "", color: tuple[int, int, int] = ink) -> None:
        pdf.set_font("KR", style=style, size=size)
        pdf.set_text_color(*color)

    def write(text: str, size: int = 10, style: str = "", line_height: float = 6.3, color=ink) -> None:
        set_font(size, style, color)
        pdf.set_x(pdf.l_margin)
        width = pdf.w - pdf.l_margin - pdf.r_margin
        pdf.multi_cell(width, line_height, _report_text(text))

    def section(title: str) -> None:
        if pdf.get_y() > pdf.h - pdf.b_margin - 58:
            pdf.add_page()
        pdf.ln(4)
        set_font(9, "B", teal)
        pdf.cell(0, 6, title.upper(), ln=1)
        pdf.set_draw_color(*line)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
        pdf.ln(3)

    def note_box(title: str, text: str, border_color=teal) -> None:
        plain_text = _report_text(text)
        estimated_lines = max(2, len(plain_text) // 76 + 1)
        box_height = 17 + estimated_lines * 5.4
        if pdf.get_y() > pdf.h - pdf.b_margin - box_height:
            pdf.add_page()
        x = pdf.get_x()
        y = pdf.get_y()
        width = pdf.w - pdf.l_margin - pdf.r_margin
        pdf.set_fill_color(*pale)
        pdf.set_draw_color(*border_color)
        pdf.rect(x, y, width, 0.1, style="F")
        pdf.set_x(x)
        pdf.set_line_width(0.8)
        pdf.line(x, y, x, y + box_height)
        pdf.set_line_width(0.2)
        pdf.ln(2)
        set_font(10, "B", border_color)
        pdf.cell(0, 6, title, ln=1)
        write(text, 9, "", 5.4)
        pdf.ln(3)

    def metric_grid(metrics: list[tuple[str, str]]) -> None:
        width = pdf.w - pdf.l_margin - pdf.r_margin
        cell_w = width / 3
        cell_h = 18
        start_y = pdf.get_y()
        for index, (label, value) in enumerate(metrics):
            row = index // 3
            col = index % 3
            x = pdf.l_margin + col * cell_w
            y = start_y + row * cell_h
            pdf.set_xy(x, y)
            pdf.set_draw_color(*line)
            pdf.set_fill_color(251, 252, 254)
            pdf.rect(x, y, cell_w - 2, cell_h - 2, style="DF")
            pdf.set_xy(x + 3, y + 2)
            set_font(7, "B", muted)
            pdf.cell(cell_w - 8, 4, label, ln=1)
            pdf.set_x(x + 3)
            set_font(11, "B", ink)
            pdf.cell(cell_w - 8, 6, value, ln=0)
        rows = (len(metrics) + 2) // 3
        pdf.set_y(start_y + rows * cell_h + 2)

    def bullet(text: str) -> None:
        set_font(9)
        pdf.set_x(pdf.l_margin)
        width = pdf.w - pdf.l_margin - pdf.r_margin
        pdf.multi_cell(width, 5.6, f"- {_report_text(text)}")

    def cover_header() -> None:
        width = pdf.w - pdf.l_margin - pdf.r_margin
        x = pdf.l_margin
        y = pdf.get_y()
        pdf.set_fill_color(*navy)
        pdf.rect(x, y, width, 43, style="F")
        pdf.set_xy(x + 6, y + 6)
        set_font(9, "B", (141, 211, 206))
        pdf.cell(0, 5, "FINSIGHT", ln=1)
        pdf.set_x(x + 6)
        set_font(22, "B", (255, 255, 255))
        pdf.cell(0, 11, report.title, ln=1)
        pdf.set_x(x + 6)
        set_font(9, "", (211, 218, 228))
        pdf.cell(0, 6, f"{report.subtitle} · 생성 {report.generated_at}", ln=1)
        pdf.set_y(y + 49)

    # Cover
    cover_header()
    note_box(
        f"종합평가 · {report.flow_assessment_title}",
        f"{report.flow_assessment_read} {report.flow_assessment_why}",
        border_color=teal,
    )
    note_box("30초 요약", report.quick_read)
    metric_grid(report.position_metrics)

    if report.stock_profile_read or report.stock_profile_lines:
        section("1. 종목 브리핑")
        if report.stock_profile_read:
            write(report.stock_profile_read, 10, "", 6.2)
        for item in report.stock_profile_lines:
            bullet(item)

    section("2. 종목 현황")
    set_font(12, "B", ink)
    pdf.cell(0, 7, report.status_title, ln=1)
    write(report.status_read, 9, "", 5.8)
    if report.official_disclosure_read:
        pdf.ln(1)
        set_font(9, "B", teal)
        pdf.cell(0, 6, "공식 공시 기준", ln=1)
        write(_compact(report.official_disclosure_read, 520), 9, "", 5.6)
    if report.market_detail_lines:
        pdf.ln(1)
        set_font(9, "B", teal)
        pdf.cell(0, 6, "상황 디테일", ln=1)
        for item in report.market_detail_lines:
            bullet(item)

    section("3. 내 포지션 기준")
    write(report.position_read, 10, "", 6.4)
    if report.next_checks:
        pdf.ln(2)
        set_font(9, "B", teal)
        pdf.cell(0, 6, "FinSight가 읽은 결과", ln=1)
        for item in report.checked_result_lines:
            bullet(item)
    if report.since_entry_lines:
        pdf.ln(2)
        set_font(9, "B", teal)
        pdf.cell(0, 6, "진입 이후 변화", ln=1)
        for item in report.since_entry_lines:
            bullet(item)

    section("4. 상황 해석")
    write(report.situation_read, 10, "", 6.4)

    section("5. 핵심 신호")
    write(report.first_check_read, 10, "", 6.4)
    if report.top_signals:
        pdf.ln(2)
        for signal in report.top_signals[:2]:
            bullet(_signal_report_line(signal))

    section("6. 엇갈린 신호")
    write(report.conflict_read, 10, "", 6.4)

    section("7. 과거 유사 신호 분포")
    write(report.pattern_read, 10, "", 6.4)
    for item in report.pattern_case_lines:
        bullet(item)

    section("8. 검토 기준 A/B/C")
    write(report.criteria_read, 10, "", 6.4)
    for criteria in report.criteria:
        pdf.ln(2)
        set_font(10, "B", teal)
        pdf.cell(0, 6, f"{criteria.label}안 · {criteria.title}", ln=1)
        write(criteria.description, 9, "", 5.6)
        bullet(f"근거: {_short_lines(criteria.rationale, 3)}")
        checked_lines = _checked_result_summaries(result, criteria.confirmation_conditions, 3, 150)
        bullet(f"FinSight가 읽은 결과: {_short_lines(checked_lines, 3)}")
        bullet(f"주의: {_short_lines(criteria.risks, 2)}")

    pdf.add_page()
    section("9. 데이터 기준 및 한계")
    bullet(report.source_status)
    if result.data_limitations:
        bullet(f"주요 한계: {_compact(' / '.join(result.data_limitations[:2]), 220)}")
    else:
        bullet("주요 한계: 현재 데이터 기준에서 별도 한계 문구가 추가되지 않았습니다.")
    confidence = report.confidence or {}
    pdf.ln(1)
    bullet(
        f"설명 신뢰도: {confidence.get('level', '미정')} "
        f"({confidence.get('score', 0)}점) · {confidence.get('reason', '신뢰도 근거 제한')}"
    )

    section("10. 사용 메모")
    note_box(
        "사용 메모 및 법적 고지",
        f"사용 기준: {report.risk_note} 법적 고지: {report.legal_caveat}",
        border_color=amber,
    )

    raw = pdf.output(dest="S")
    if isinstance(raw, str):
        return raw.encode("latin-1")
    return bytes(raw)

from finsight.models import NormalizedSignal, RawDataBundle, UserContext, DataQuality


# 데이터셋 → 사용자 표기 (data limitations 메시지용)
_DATASET_LABEL = {
    "price": "가격(KIS)",
    "flow": "수급(KIS)",
    "disclosure": "공시(OpenDART)",
    "news": "뉴스",
    "pattern": "과거 패턴",
}

# quality_score 가 이 값 미만이면 신호를 생성하지 않는다 (데이터 안전 규칙)
QUALITY_EXCLUSION_THRESHOLD = 30.0


def _trade_direction_label(direction: str) -> str:
    return {"sell": "순매도", "buy": "순매수"}.get(direction, direction)


def _format_krw_amount(amount: float | int | None) -> str:
    if amount is None:
        return "미정의"
    value = abs(float(amount))
    sign = "-" if float(amount) < 0 else ""
    if value >= 1_000_000_000_000:
        return f"{sign}{value / 1_000_000_000_000:.2f}조원"
    if value >= 100_000_000:
        return f"{sign}{value / 100_000_000:.0f}억원"
    return f"{sign}{value:,.0f}원"


class NormalizationEngine:
    def __init__(self):
        # 마지막 normalize 호출에서 누적된 데이터 한계 메시지
        self.data_limitations: list[str] = []

    def normalize_signals(self, data: RawDataBundle, context: UserContext) -> list[NormalizedSignal]:
        signals: list[NormalizedSignal] = []
        self.data_limitations = []

        # --- PRICE ---
        # PRICE_001(손익)은 사용자 맥락 기반이라 항상 생성
        signals.append(self._create_price_001(data, context))
        if self._dataset_usable(data, "price"):
            signals.append(self._tag(self._create_price_002(data, context), data, "price"))
            signals.append(self._tag(self._create_price_003(data, context), data, "price"))
            # TECH 는 가격 데이터에 종속
            signals.append(self._tag(self._create_tech_001(data, context), data, "price"))
            signals.append(self._tag(self._create_tech_003(data, context), data, "price"))
        elif self._dataset_failed(data, "price"):
            self._add_limitation("price")

        # --- FLOW ---
        if self._dataset_usable(data, "flow"):
            signals.append(self._tag(self._create_flow_001(data, context), data, "flow"))
            signals.append(self._tag(self._create_flow_002(data, context), data, "flow"))
            signals.append(self._tag(self._create_flow_003(data, context), data, "flow"))
        elif self._dataset_failed(data, "flow"):
            self._add_limitation("flow")

        # --- DISC --- (no_data 와 unavailable 을 다르게 처리)
        disc_q = self._quality(data, "disclosure")
        if disc_q is not None and not disc_q.is_available:
            # 조회 실패 → '없음' 으로 둔갑 금지. 신호 생성 안 함 + 한계 표기.
            self.data_limitations.append(
                "OpenDART 공시 데이터를 정상적으로 가져오지 못해 최근 공시 여부는 확인되지 않았습니다."
            )
        else:
            # 정상(ok) 또는 no_data(데이터 없음=사실) → 신호 생성 허용
            signals.append(self._tag(self._create_disc_001(data, context), data, "disclosure"))
            signals.append(self._tag(self._create_disc_003(data, context), data, "disclosure"))

        # --- NEWS ---
        if self._dataset_usable(data, "news"):
            signals.append(self._tag(self._create_news_002(data, context), data, "news"))
        elif self._dataset_failed(data, "news"):
            self.data_limitations.append(
                "뉴스 데이터를 가져오지 못해 뉴스 신호는 확인 불가로 처리했습니다."
            )

        # --- PATT ---
        if data.pattern_data and self._dataset_usable(data, "pattern"):
            signals.append(self._tag(self._create_patt_001(data, context), data, "pattern"))

        # quality_score < 임계값인 신호는 최종 제외
        signals = [s for s in signals if self._above_threshold(s)]
        return signals

    # ===================== 데이터 안전 헬퍼 =====================

    def _quality(self, data: RawDataBundle, dataset: str) -> DataQuality | None:
        return (data.dataset_quality or {}).get(dataset)

    def _dataset_usable(self, data: RawDataBundle, dataset: str) -> bool:
        """품질 정보가 없으면(레거시/Mock) 사용 가능으로 간주한다."""
        q = self._quality(data, dataset)
        if q is None:
            return True
        return q.is_available and q.quality_score >= QUALITY_EXCLUSION_THRESHOLD

    def _dataset_failed(self, data: RawDataBundle, dataset: str) -> bool:
        q = self._quality(data, dataset)
        return q is not None and not q.is_available

    def _above_threshold(self, signal: NormalizedSignal) -> bool:
        if signal.data_quality_score is None:
            return True
        return signal.data_quality_score >= QUALITY_EXCLUSION_THRESHOLD

    def _add_limitation(self, dataset: str) -> None:
        label = _DATASET_LABEL.get(dataset, dataset)
        self.data_limitations.append(
            f"{label} 데이터를 가져오지 못해 해당 신호는 확인 불가로 처리했습니다."
        )

    def _tag(self, signal: NormalizedSignal, data: RawDataBundle, dataset: str) -> NormalizedSignal:
        """신호에 데이터 품질 정보와 caveat 을 부착한다."""
        q = self._quality(data, dataset)
        if q is None:
            return signal
        signal.data_quality_score = q.quality_score
        signal.data_quality_status = q.quality_status
        if q.quality_status == "stale":
            signal.caveats = signal.caveats + [
                "데이터가 분석 시점 대비 후행되어 신뢰도를 낮춰 해석했습니다."
            ]
        for w in q.warnings:
            if w not in signal.caveats:
                signal.caveats = signal.caveats + [w]
        return signal

    def _create_price_001(self, data: RawDataBundle, context: UserContext) -> NormalizedSignal:
        return NormalizedSignal(
            signal_id="PRICE_001",
            category="price",
            name="user_pnl_position",
            direction="neutral" if context.pnl_pct is None else ("bullish" if context.pnl_pct > 0 else "bearish"),
            raw_value={
                "pnl_pct": context.pnl_pct,
                "position_state": context.position_state
            },
            evidence=[
                f"평균 취득가: {context.position_state}" if context.pnl_pct else "미정의"
            ],
            base_interpretation="사용자의 현재 포지션 손익률",
            caveats=["개인의 손익 상황일 뿐 기술적 신호는 아님"],
            time_horizon="current",
            lag_days=0
        )

    def _create_price_002(self, data: RawDataBundle, context: UserContext) -> NormalizedSignal:
        price = data.price_data
        low_52w = price['low_52w']
        high_52w = price['high_52w']
        current = price['current_price']

        range_pct = ((current - low_52w) / (high_52w - low_52w)) * 100 if (high_52w - low_52w) > 0 else 50

        if range_pct < 25:
            direction = "bearish"
        elif range_pct < 50:
            direction = "potential_bounce"
        elif range_pct < 75:
            direction = "neutral"
        else:
            direction = "bullish"

        return NormalizedSignal(
            signal_id="PRICE_002",
            category="price",
            name="price_position_in_52w_range",
            direction=direction,
            raw_value={
                "current_price": current,
                "low_52w": low_52w,
                "high_52w": high_52w,
                "range_pct": range_pct
            },
            evidence=[
                f"현재가: {current}원",
                f"52주 최저: {low_52w}원",
                f"52주 최고: {high_52w}원",
                f"범위 내 위치: {range_pct:.1f}%"
            ],
            base_interpretation=f"52주 범위 내 {range_pct:.1f}% 지점",
            caveats=["기간별 상대 위치일 뿐 절대 수치는 아님"],
            time_horizon="medium",
            lag_days=0
        )

    def _create_price_003(self, data: RawDataBundle, context: UserContext) -> NormalizedSignal:
        price = data.price_data
        current = price['current_price']
        support = price['recent_support']
        resistance = price['recent_resistance']
        dist_to_support = current - support
        dist_to_resistance = resistance - current

        if dist_to_support < dist_to_resistance:
            direction = "bearish"
            closer_to = "지지선"
            distance = dist_to_support
        else:
            direction = "bullish"
            closer_to = "저항선"
            distance = dist_to_resistance

        return NormalizedSignal(
            signal_id="PRICE_003",
            category="price",
            name="distance_to_support_resistance",
            direction=direction,
            raw_value={
                "current_price": current,
                "support": support,
                "resistance": resistance,
                "dist_to_support": dist_to_support,
                "dist_to_resistance": dist_to_resistance
            },
            evidence=[
                f"현재가: {current}원",
                f"지지선: {support}원 (거리 {dist_to_support}원)",
                f"저항선: {resistance}원 (거리 {dist_to_resistance}원)"
            ],
            base_interpretation=f"{closer_to}에 더 가까움 ({distance}원)",
            caveats=["단기 주요 지지/저항선 기준"],
            time_horizon="short",
            lag_days=0
        )

    def _create_flow_001(self, data: RawDataBundle, context: UserContext) -> NormalizedSignal:
        flow = data.flow_data
        direction = flow['foreign_direction']
        streak = flow['foreign_streak_days']
        amount = flow['foreign_cumulative_amount_krw']
        direction_label = _trade_direction_label(direction)

        if direction == "sell":
            normalized_direction = "bearish"
        elif direction == "buy":
            normalized_direction = "bullish"
        else:
            normalized_direction = "neutral"

        return NormalizedSignal(
            signal_id="FLOW_001",
            category="flow",
            name="foreign_flow_streak",
            direction=normalized_direction,
            raw_value={
                "direction": direction,
                "streak_days": streak,
                "cumulative_amount_krw": amount
            },
            evidence=[
                f"외국인 {direction_label}: {streak}거래일 연속",
                f"누적액: {_format_krw_amount(amount)}"
            ],
            base_interpretation=f"외국인 {streak}일 연속 {direction_label}",
            caveats=["전일 데이터 기반 (1일 지연)"],
            time_horizon="short",
            lag_days=flow['data_lag_days']
        )

    def _create_flow_002(self, data: RawDataBundle, context: UserContext) -> NormalizedSignal:
        flow = data.flow_data
        direction = flow['institution_direction']
        streak = flow['institution_streak_days']
        amount = flow['institution_cumulative_amount_krw']
        direction_label = _trade_direction_label(direction)

        if direction == "sell":
            normalized_direction = "bearish"
        elif direction == "buy":
            normalized_direction = "bullish"
        else:
            normalized_direction = "neutral"

        return NormalizedSignal(
            signal_id="FLOW_002",
            category="flow",
            name="institution_flow_streak",
            direction=normalized_direction,
            raw_value={
                "direction": direction,
                "streak_days": streak,
                "cumulative_amount_krw": amount
            },
            evidence=[
                f"기관 {direction_label}: {streak}거래일 연속",
                f"누적액: {_format_krw_amount(amount)}"
            ],
            base_interpretation=f"기관 {streak}일 연속 {direction_label}",
            caveats=["전일 데이터 기반 (1일 지연)"],
            time_horizon="short",
            lag_days=flow['data_lag_days']
        )

    def _create_flow_003(self, data: RawDataBundle, context: UserContext) -> NormalizedSignal:
        flow = data.flow_data
        retail_dir = flow['retail_direction']
        foreign_dir = flow['foreign_direction']

        if retail_dir == "buy" and foreign_dir == "sell":
            direction = "bearish"
            divergence_type = "개인 매수 vs 외국인 매도"
        elif retail_dir == "sell" and foreign_dir == "buy":
            direction = "bullish"
            divergence_type = "개인 매도 vs 외국인 매수"
        else:
            direction = "neutral"
            divergence_type = "일치"

        return NormalizedSignal(
            signal_id="FLOW_003",
            category="flow",
            name="retail_vs_smart_money_divergence",
            direction=direction,
            raw_value={
                "retail_direction": retail_dir,
                "foreign_direction": foreign_dir,
                "divergence_type": divergence_type
            },
            evidence=[
                f"개인: {_trade_direction_label(retail_dir)}",
                f"외국인: {_trade_direction_label(foreign_dir)}",
                f"상황: {divergence_type}"
            ],
            base_interpretation=f"수급 혼재: {divergence_type}",
            caveats=["전일 데이터 기반", "개인과 외국인 방향만 비교"],
            time_horizon="short",
            lag_days=flow['data_lag_days']
        )

    def _create_tech_001(self, data: RawDataBundle, context: UserContext) -> NormalizedSignal:
        tech = data.technical_data
        current = data.price_data['current_price']
        ma5 = tech['ma5']
        ma20 = tech['ma20']
        ma60 = tech['ma60']

        if current < ma5 < ma20 < ma60:
            direction = "bearish"
            alignment = "하락 정렬"
        elif current > ma5 > ma20 > ma60:
            direction = "bullish"
            alignment = "상승 정렬"
        else:
            direction = "mixed"
            alignment = "혼재"

        return NormalizedSignal(
            signal_id="TECH_001",
            category="technical",
            name="moving_average_alignment",
            direction=direction,
            raw_value={
                "current": current,
                "ma5": ma5,
                "ma20": ma20,
                "ma60": ma60,
                "alignment": alignment
            },
            evidence=[
                f"현재: {current}원",
                f"MA5: {ma5}원",
                f"MA20: {ma20}원",
                f"MA60: {ma60}원",
                f"정렬: {alignment}"
            ],
            base_interpretation=f"이동평균 {alignment}",
            caveats=["기술적 지표일 뿐"],
            time_horizon="medium",
            lag_days=0
        )

    def _create_tech_003(self, data: RawDataBundle, context: UserContext) -> NormalizedSignal:
        tech = data.technical_data
        rsi = tech['rsi']

        if rsi <= 30:
            direction = "potential_bounce"
            zone = "극도 과매도"
        elif rsi <= 35:
            direction = "potential_bounce"
            zone = "과매도"
        elif rsi >= 70:
            direction = "correction_risk"
            zone = "극도 과매수"
        elif rsi >= 65:
            direction = "correction_risk"
            zone = "과매수"
        elif 45 <= rsi <= 55:
            direction = "neutral"
            zone = "중립"
        else:
            direction = "neutral"
            zone = "상대강도"

        return NormalizedSignal(
            signal_id="TECH_003",
            category="technical",
            name="rsi_zone",
            direction=direction,
            raw_value={
                "rsi": rsi,
                "zone": zone
            },
            evidence=[
                f"RSI: {rsi}",
                f"구간: {zone}"
            ],
            base_interpretation=f"RSI {rsi}: {zone}",
            caveats=["기술적 지표일 뿐, 필터로만 사용"],
            time_horizon="short",
            lag_days=0
        )

    def _create_disc_001(self, data: RawDataBundle, context: UserContext) -> NormalizedSignal:
        disc = data.disclosure_data
        disclosures = disc.get('recent_material_disclosures', [])

        has_bullish = any(d['direction'] == 'bullish' for d in disclosures)
        has_bearish = any(d['direction'] == 'bearish' for d in disclosures)

        if has_bullish and has_bearish:
            direction = "mixed"
        elif has_bullish:
            direction = "bullish"
        elif has_bearish:
            direction = "bearish"
        else:
            direction = "neutral"

        evidence = [f"{d['title']} ({d['date']}): {d['description']}" for d in disclosures]

        return NormalizedSignal(
            signal_id="DISC_001",
            category="disclosure",
            name="recent_material_disclosure",
            direction=direction,
            raw_value={
                "disclosures": disclosures,
                "has_bullish": has_bullish,
                "has_bearish": has_bearish
            },
            evidence=evidence if evidence else ["최근 중요 공시 없음"],
            base_interpretation="최근 공시 방향" if disclosures else "공시 없음",
            caveats=["공시가 전체 기업 가치를 결정하지는 않음"],
            time_horizon="medium",
            lag_days=0
        )

    def _create_disc_003(self, data: RawDataBundle, context: UserContext) -> NormalizedSignal:
        disc = data.disclosure_data
        upcoming = disc.get('upcoming_event', {})

        direction = "event_risk"

        evidence = []
        if upcoming:
            title = str(upcoming["title"])
            suffix = "" if "예정" in title else " 예정"
            evidence.append(f"{title}{suffix} ({upcoming['date']})")

        return NormalizedSignal(
            signal_id="DISC_003",
            category="disclosure",
            name="upcoming_disclosure_event",
            direction=direction,
            raw_value=upcoming,
            evidence=evidence if evidence else ["예정된 공시 없음"],
            base_interpretation="예정된 공시 이벤트",
            caveats=["이벤트 발생 전 불확실성 존재"],
            time_horizon="medium",
            lag_days=0
        )

    def _create_news_002(self, data: RawDataBundle, context: UserContext) -> NormalizedSignal:
        news = data.news_data
        pos_count = news['positive_count']
        neg_count = news['negative_count']
        main_title = news['main_news_title']
        days_ago = news['main_news_days_ago']

        if neg_count > pos_count:
            direction = "bearish_attention"
        elif pos_count > neg_count:
            direction = "bullish_attention"
        else:
            direction = "mixed"

        return NormalizedSignal(
            signal_id="NEWS_002",
            category="news",
            name="news_sentiment_and_reflection",
            direction=direction,
            raw_value={
                "positive_count": pos_count,
                "negative_count": neg_count,
                "main_news_title": main_title,
                "main_news_days_ago": days_ago,
                "price_reacted": news.get('price_reacted_after_news', False)
            },
            evidence=[
                f"긍정 뉴스: {pos_count}건",
                f"부정 뉴스: {neg_count}건",
                f"주요 뉴스: {main_title} ({days_ago}일 전)",
                f"가격 반응: {'있음' if news.get('price_reacted_after_news') else '없음'}"
            ],
            base_interpretation=(
                f"가장 큰 뉴스는 {days_ago}일 전 나온 내용입니다. "
                "지금은 새 정보라기보다 이미 가격에 반영되었을 가능성이 있습니다. "
                "따라서 현재 해석에서는 뉴스 제목보다 이후 수급 변화와 가격 반응이 더 앞에 놓입니다."
            ),
            caveats=[
                "뉴스 신호는 제목과 발행일 기준으로만 해석했습니다.",
                "시장이 이미 반영했을 가능성"
            ],
            time_horizon="short",
            lag_days=0
        )

    def _create_patt_001(self, data: RawDataBundle, context: UserContext) -> NormalizedSignal:
        pattern = data.pattern_data
        sample_count = pattern['sample_count']
        up_ratio = pattern['outcomes'].get(self._get_pattern_outcome_window(context.period), {}).get('up_ratio', 0)
        down_ratio = pattern['outcomes'].get(self._get_pattern_outcome_window(context.period), {}).get('down_ratio', 0)

        if down_ratio > up_ratio + 10:
            direction = "bearish"
        elif up_ratio > down_ratio + 10:
            direction = "bullish"
        else:
            direction = "neutral"

        return NormalizedSignal(
            signal_id="PATT_001",
            category="pattern",
            name="historical_similar_pattern_distribution",
            direction=direction,
            raw_value={
                "sample_count": sample_count,
                "pattern_data": pattern
            },
            evidence=[
                f"유사 사례: {sample_count}건",
                f"평균 유사도: {pattern['avg_similarity']:.0f}%",
                f"상승: {up_ratio}%, 하락: {down_ratio}%"
            ],
            base_interpretation=f"과거 유사 사례 {sample_count}건 기준",
            caveats=["과거 사례는 예측이 아님", "참고 자료일 뿐"],
            time_horizon="medium",
            lag_days=0
        )

    def _get_pattern_outcome_window(self, period: str) -> str:
        if period in ["tomorrow", "1d"]:
            return "1d"
        elif period == "1w":
            return "5d"
        else:
            return "20d"

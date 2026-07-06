from finsight.models import ScoredSignal, ConflictResult, UserContext, RawDataBundle


class ConflictEngine:
    def detect_conflicts(
        self, scored_signals: list[ScoredSignal], context: UserContext, data: RawDataBundle
    ) -> list[ConflictResult]:
        conflicts = []

        tech_003 = next((s for s in scored_signals if s.signal_id == "TECH_003"), None)
        flow_001 = next((s for s in scored_signals if s.signal_id == "FLOW_001"), None)
        news_002 = next((s for s in scored_signals if s.signal_id == "NEWS_002"), None)
        flow_002 = next((s for s in scored_signals if s.signal_id == "FLOW_002"), None)

        if tech_003 and flow_001:
            if tech_003.direction == "potential_bounce" and flow_001.direction == "bearish":
                conflict = self._create_rsi_vs_flow_conflict(
                    tech_003, flow_001, context
                )
                conflicts.append(conflict)

        if news_002 and data.news_data:
            days_ago = data.news_data.get('main_news_days_ago', 0)
            price_reacted = data.news_data.get('price_reacted_after_news', False)
            if news_002.direction == "bearish_attention" and days_ago >= 5 and price_reacted:
                conflict = self._create_news_reflection_conflict(
                    news_002, data, context
                )
                conflicts.append(conflict)

        if flow_001 and flow_002:
            if flow_001.direction == "bearish" and flow_002.direction == "bullish":
                conflict = self._create_foreign_institution_divergence_conflict(
                    flow_001, flow_002, context
                )
                conflicts.append(conflict)

        return conflicts

    def _create_rsi_vs_flow_conflict(
        self, tech_003: ScoredSignal, flow_001: ScoredSignal, context: UserContext
    ) -> ConflictResult:
        if context.period == "1w":
            dominant = "FLOW_001"
            secondary = "TECH_003"
            severity = "high"
        else:
            dominant = "FLOW_001"
            secondary = "TECH_003"
            severity = "medium"

        # RSI(단기)와 외국인 수급(단기)은 같은 시간축의 의미 있는 반대 신호 → real_conflict.
        # 단, RSI 신뢰도가 낮으면 weak_conflict 로 낮춘다.
        conflict_class = "weak_conflict" if tech_003.reliability_score < 50 else "real_conflict"

        why_dominant = "두 신호가 갈리지만, 1주 관점에서는 외국인 수급이 가격 압박과 더 직접적으로 연결됩니다."

        user_explanation = "RSI는 과매도 구간에 가까워 단기 반등 단서를 보여주지만, 외국인 순매도가 이어져 반등 신호는 아직 보조 위치에 머뭅니다. 외국인 매도세가 약해져야 반등 단서가 해석의 중심으로 올라올 수 있습니다."

        adjustments = [
            {
                "signal_id": "TECH_003",
                "adjustment_type": "reduce_importance",
                "amount": 20,
                "reason": "외국인 매도 압력이 기술적 반등을 억제할 가능성"
            }
        ]

        decision_criteria = [
            "외국인 순매도 지속 여부 확인",
            "RSI 35 이하 유지 여부",
            "거래량 증가 동반 여부"
        ]

        return ConflictResult(
            conflict_id="CONFLICT_RSI_vs_FLOW",
            conflict_type="rsi_oversold_vs_flow_negative",
            signals_involved=["TECH_003", "FLOW_001"],
            dominant_signal=dominant,
            secondary_signal=secondary,
            conflict_severity=severity,
            adjustments=adjustments,
            why_dominant=why_dominant,
            user_explanation=user_explanation,
            decision_criteria=decision_criteria,
            conflict_class=conflict_class
        )

    def _create_news_reflection_conflict(
        self, news_002: ScoredSignal, data: RawDataBundle, context: UserContext
    ) -> ConflictResult:
        days_ago = data.news_data.get('main_news_days_ago', 0)

        why_dominant = f"주요 뉴스가 {days_ago}일 전에 발생했고 가격 반응이 나타났다면, 지금 가격은 새 뉴스보다 반영 이후의 수급과 기술적 위치를 더 크게 따릅니다."

        user_explanation = f"부정 뉴스는 존재하지만 주요 뉴스가 이미 {days_ago}일 전 발생했고 가격 반응이 나타났다면 선반영 가능성이 있습니다. 이 경우 현재 가격을 더 잘 설명하는 쪽은 뉴스 제목 자체보다, 반영 이후의 기술적 위치와 수급 흐름입니다."

        adjustments = [
            {
                "signal_id": "NEWS_002",
                "adjustment_type": "reduce_importance",
                "amount": 30,
                "reason": "이미 가격에 반영되었을 가능성"
            }
        ]

        decision_criteria = [
            "신규 공시나 뉴스 발생 여부",
            "기술적 저항선 돌파 여부",
            "수급 전환 신호 여부"
        ]

        return ConflictResult(
            conflict_id="CONFLICT_NEWS_REFLECTION",
            conflict_type="negative_news_already_reflected",
            signals_involved=["NEWS_002"],
            dominant_signal=None,
            secondary_signal=None,
            conflict_severity="medium",
            adjustments=adjustments,
            why_dominant=why_dominant,
            user_explanation=user_explanation,
            decision_criteria=decision_criteria,
            # 오래되어 이미 반영된 뉴스 vs 현재 신호 → 같은 시점 질문이 아님 = false_conflict
            conflict_class="false_conflict"
        )

    def _create_foreign_institution_divergence_conflict(
        self, flow_001: ScoredSignal, flow_002: ScoredSignal, context: UserContext
    ) -> ConflictResult:
        why_dominant = "외국인과 기관이 반대 방향으로 거래할 때는 어느 한쪽의 자금력이 압도적이지 않다면 가격 방향이 쉽게 고정되지 않습니다. 거래량과 연속성이 엇갈림의 강도를 가릅니다."

        user_explanation = "외국인은 매도하고 기관은 매수하는 혼재 수급입니다. 어느 한쪽이 압도적이지 않다면 가격 반응과 거래량이 해석의 중심으로 올라옵니다. 지금 엇갈림의 핵심은 일시적인 수급 불균형인지, 방향 전환 초입인지입니다."

        adjustments = [
            {
                "signal_id": "FLOW_001",
                "adjustment_type": "reduce_confidence",
                "amount": 15,
                "reason": "기관의 매수로 인한 불확실성"
            },
            {
                "signal_id": "FLOW_002",
                "adjustment_type": "reduce_confidence",
                "amount": 15,
                "reason": "외국인의 매도로 인한 불확실성"
            }
        ]

        decision_criteria = [
            "외국인과 기관의 거래량 크기 비교",
            "연속성 확인 (단기 vs 지속)",
            "가격 움직임과 거래량 일치 여부"
        ]

        return ConflictResult(
            conflict_id="CONFLICT_FOREIGN_INSTITUTION",
            conflict_type="foreign_sell_vs_institution_buy",
            signals_involved=["FLOW_001", "FLOW_002"],
            dominant_signal=None,
            secondary_signal=None,
            conflict_severity="medium",
            adjustments=adjustments,
            why_dominant=why_dominant,
            user_explanation=user_explanation,
            decision_criteria=decision_criteria,
            conflict_class="real_conflict"
        )

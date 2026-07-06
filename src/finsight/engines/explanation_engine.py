from finsight.models import (
    ScoredSignal, ConflictResult, PatternResult, UserContext, RawDataBundle
)


class ExplanationEngine:
    def generate_explanation(
        self,
        scored_signals: list[ScoredSignal],
        conflicts: list[ConflictResult],
        pattern: PatternResult | None,
        context: UserContext,
        data: RawDataBundle
    ) -> dict:
        return {
            "core_explanation": self._generate_core_explanation(context, scored_signals),
            "logic_tree": self._generate_logic_tree(context, scored_signals, conflicts, data),
            "priority_reasoning": self._generate_priority_reasoning(scored_signals, context),
            "counter_signal_explanation": self._generate_counter_signal_explanation(scored_signals),
            "decision_criteria_linkage": self._generate_decision_criteria_linkage(scored_signals, context),
            "explanation_confidence": self._generate_confidence_level(scored_signals),
            "data_limitations": self._get_data_limitations(),
            "presentation_defense_summary": self._generate_defense_summary(context)
        }

    def _generate_core_explanation(self, context: UserContext, signals: list[ScoredSignal]) -> str:
        action_label = self._get_action_label(context.action)
        period_label = self._get_period_label(context.period)
        position_info = ""

        if context.pnl_pct is not None:
            position_info = f"현재 손익률은 {context.pnl_pct:+.2f}%입니다. "

        primary_signals = [s for s in signals if s.output_priority == "primary"]
        secondary_signals = [s for s in signals if s.output_priority == "secondary"]

        signal_summary = ""
        if primary_signals:
            signal_summary = f"가장 중요한 신호는 {', '.join([self._get_signal_name(s.signal_id) for s in primary_signals[:2]])}입니다. "

        return f"사용자는 {period_label} 관점에서 {action_label} 중입니다. {position_info}{signal_summary}이러한 신호들을 종합하면 현재 상황을 이해할 수 있습니다."

    def _generate_logic_tree(
        self, context: UserContext, signals: list[ScoredSignal],
        conflicts: list[ConflictResult], data: RawDataBundle
    ) -> dict:
        return {
            "level_1_user_context": {
                "action": context.action,
                "period": context.period,
                "position_state": context.position_state,
                "risk_mode": context.risk_mode,
                "primary_question": context.primary_question
            },
            "level_2_signal_characteristics": {
                "primary_count": len([s for s in signals if s.output_priority == "primary"]),
                "secondary_count": len([s for s in signals if s.output_priority == "secondary"]),
                "main_signal_directions": list(set([s.direction for s in signals[:5]])),
                "conflicting_signals": len(conflicts) > 0
            },
            "level_3_signal_relationships": {
                "conflicts_detected": len(conflicts),
                "conflict_types": [c.conflict_type for c in conflicts],
                "convergence_level": self._calculate_convergence_level(signals)
            },
            "level_4_historical_context": {
                "similar_cases_available": data.pattern_data is not None,
                "sample_count": data.pattern_data.get('sample_count', 0) if data.pattern_data else 0
            }
        }

    def _generate_priority_reasoning(self, signals: list[ScoredSignal], context: UserContext) -> str:
        primary = [s for s in signals if s.output_priority == "primary"]

        if not primary:
            return "모든 신호가 중간 수준의 중요도를 보이고 있습니다."

        primary.sort(key=lambda x: x.importance_score, reverse=True)
        top_signal = primary[0]
        risk_mode_label = self._get_risk_mode_label(context.risk_mode)

        reasoning = f"해석의 중심에 놓인 신호는 {self._get_signal_name(top_signal.signal_id)}입니다. "
        reasoning += f"현재 {risk_mode_label} 상황에서 {self._get_signal_name(top_signal.signal_id)}이 손익과 기간 해석에 가장 크게 연결되기 때문입니다. "

        if len(primary) > 1:
            secondary_top = primary[1]
            reasoning += f"그다음 축은 {self._get_signal_name(secondary_top.signal_id)}입니다."

        return reasoning

    def _generate_counter_signal_explanation(self, signals: list[ScoredSignal]) -> str:
        bullish = [s for s in signals if s.direction == "bullish" and s.output_priority in ["primary", "secondary"]]
        bearish = [s for s in signals if s.direction == "bearish" and s.output_priority in ["primary", "secondary"]]

        if len(bullish) == 0 or len(bearish) == 0:
            return "신호들이 주로 한 방향으로 모여 있습니다. 현재 브리핑에서는 그 방향의 설명력이 더 크게 잡힙니다."

        return f"강세 신호({len(bullish)}개)와 약세 신호({len(bearish)}개)가 같이 잡혔습니다. 이 경우 숫자보다 어느 신호가 더 최근이고 강한지가 해석의 중심입니다."

    def _generate_decision_criteria_linkage(self, signals: list[ScoredSignal], context: UserContext) -> str:
        primary = [s for s in signals if s.output_priority == "primary"]

        linkage = "의사결정의 핵심 요소:\n"

        for i, signal in enumerate(primary[:3], 1):
            linkage += f"{i}. {self._get_signal_name(signal.signal_id)}: 이 신호의 {self._get_direction_label(signal.direction)} 방향이 {context.primary_question}에 영향을 줍니다.\n"

        return linkage.strip()

    def _generate_confidence_level(self, signals: list[ScoredSignal]) -> dict:
        avg_reliability = sum(s.reliability_score for s in signals) / len(signals) if signals else 0
        avg_freshness = sum(s.freshness_score for s in signals) / len(signals) if signals else 0

        if avg_reliability >= 70 and avg_freshness >= 70:
            level = "높음"
            score = 75
        elif avg_reliability >= 60 and avg_freshness >= 50:
            level = "중간"
            score = 50
        else:
            level = "낮음"
            score = 25

        return {
            "level": level,
            "score": score,
            "reason": "신호의 신뢰도와 신선도를 고려했습니다."
        }

    def _get_data_limitations(self) -> list[str]:
        return [
            "샘플 데이터 기준으로 생성된 결과입니다.",
            "데이터 지연: 수급 데이터는 1일 지연되어 제공됩니다.",
            "과거 패턴: 과거 유사 사례는 참고 자료입니다. 예측 자료로 읽지 않습니다.",
            "외부 요인: 예상하지 못한 경제/정치적 이벤트는 반영되지 않습니다.",
            "단기 분석: 이 분석은 단기 의사결정을 위한 것입니다."
        ]

    def _generate_defense_summary(self, context: UserContext) -> str:
        period_label = self._get_period_label(context.period)
        action_label = self._get_action_label(context.action)
        return (
            f"이 분석은 {period_label} 관점의 {action_label}를 위해 "
            "현재 확인 가능한 시장 신호를 정보 제공 목적으로 해석한 것입니다. "
            "특정 투자 행동 권장을 포함하지 않으며, 최종 판단은 사용자의 책임입니다."
        )

    def _calculate_convergence_level(self, signals: list[ScoredSignal]) -> str:
        bullish_count = len([s for s in signals if "bullish" in s.direction and s.output_priority != "background"])
        bearish_count = len([s for s in signals if "bearish" in s.direction and s.output_priority != "background"])
        neutral_count = len([s for s in signals if s.direction == "neutral" and s.output_priority != "background"])

        if max(bullish_count, bearish_count) > neutral_count + 2:
            return "높음 (신호 수렴)"
        elif abs(bullish_count - bearish_count) <= 2:
            return "낮음 (신호 혼재)"
        else:
            return "중간"

    def _get_signal_name(self, signal_id: str) -> str:
        names = {
            "PRICE_001": "손익 상태",
            "PRICE_002": "52주 범위 내 위치",
            "PRICE_003": "지지선/저항선 거리",
            "FLOW_001": "외국인 수급",
            "FLOW_002": "기관 수급",
            "FLOW_003": "수급 혼재",
            "TECH_001": "이동평균 정렬",
            "TECH_003": "RSI 수준",
            "DISC_001": "최근 공시",
            "DISC_003": "예정 공시",
            "NEWS_002": "뉴스 타이밍",
            "PATT_001": "과거 유사 사례"
        }
        return names.get(signal_id, signal_id)

    def _get_action_label(self, action: str) -> str:
        labels = {
            "sell": "매도 검토",
            "buy": "매수 검토",
            "analysis": "거래 후 분석",
        }
        return labels.get(action, action)

    def _get_period_label(self, period: str) -> str:
        labels = {
            "tomorrow": "내일",
            "1d": "내일",
            "1w": "1주",
            "1m": "1개월",
            "3m_plus": "3개월 이상",
        }
        return labels.get(period, period)

    def _get_risk_mode_label(self, risk_mode: str) -> str:
        labels = {
            "loss_control": "손실 관리",
            "profit_protection": "수익 보호",
            "entry_timing": "진입 검토",
            "post_trade_learning": "거래 복기",
        }
        return labels.get(risk_mode, risk_mode)

    def _get_direction_label(self, direction: str) -> str:
        labels = {
            "bullish": "긍정",
            "bearish": "부정",
            "neutral": "중립",
            "mixed": "혼재",
            "potential_bounce": "반등 가능성",
            "correction_risk": "조정 주의",
            "event_risk": "이벤트 확인",
            "bullish_attention": "긍정 주의",
            "bearish_attention": "부정 주의",
        }
        return labels.get(direction, direction)

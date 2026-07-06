from finsight.models import NormalizedSignal, ScoredSignal, UserContext


# 데이터 품질이 이 값 미만이면 신호를 점수화에서 제외한다 (데이터 안전 규칙)
QUALITY_EXCLUSION_THRESHOLD = 30.0


class ScoringEngine:
    def score_signals(
        self, signals: list[NormalizedSignal], context: UserContext
    ) -> list[ScoredSignal]:
        scored = []

        for signal in signals:
            # 데이터 품질 < 30 인 신호는 제외 (실패 데이터를 신호로 만들지 않음)
            if signal.data_quality_score is not None and \
                    signal.data_quality_score < QUALITY_EXCLUSION_THRESHOLD:
                continue
            scored_signal = self._score_signal(signal, context)
            scored.append(scored_signal)

        return scored

    def _score_signal(self, signal: NormalizedSignal, context: UserContext) -> ScoredSignal:
        direction_score = self._get_direction_score(signal.direction)
        strength_score = self._get_strength_score(signal, context)
        freshness_score = self._get_freshness_score(signal)
        reliability_score = self._get_reliability_score(signal)
        time_fit_score = self._get_time_fit_score(signal, context)
        context_score = self._get_context_score(signal, context)

        # --- Data-Safe v1.1: 품질 기반 보정 ---
        reliability_score = self._adjust_reliability_by_quality(reliability_score, signal)
        freshness_score = self._adjust_freshness_by_quality(freshness_score, signal)

        weights = self._get_weights(context.period)

        importance_score = (
            weights['W_strength'] * strength_score +
            weights['W_freshness'] * freshness_score +
            weights['W_reliability'] * reliability_score +
            weights['W_time_fit'] * time_fit_score +
            weights['W_context'] * context_score
        )

        pressure_score = direction_score * importance_score
        # PRICE_001(사용자 손익)은 시장 방향성이 아니라 사용자 상태이므로
        # 시장 압력(pressure) 계산에 직접 반영하지 않는다. (Signal Taxonomy 원칙)
        if signal.signal_id == "PRICE_001":
            pressure_score = 0.0

        output_priority = self._get_output_priority(importance_score)

        interpretation = self._get_interpretation(signal)

        return ScoredSignal(
            signal_id=signal.signal_id,
            category=signal.category,
            direction=signal.direction,
            direction_score=direction_score,
            strength_score=strength_score,
            freshness_score=freshness_score,
            reliability_score=reliability_score,
            time_fit_score=time_fit_score,
            context_score=context_score,
            importance_score=importance_score,
            pressure_score=pressure_score,
            output_priority=output_priority,
            evidence=signal.evidence,
            interpretation=interpretation,
            caveats=signal.caveats,
            data_quality_score=signal.data_quality_score,
            data_quality_status=signal.data_quality_status,
            data_date_lag_days=signal.data_date_lag_days,
            is_data_confirmed=signal.is_data_confirmed,
        )

    def _adjust_reliability_by_quality(self, reliability: float, signal: NormalizedSignal) -> float:
        """data_quality_score 에 비례해 신뢰도를 낮춘다.

        품질 정보가 없으면(레거시/Mock) 원본 신뢰도를 그대로 둔다.
        """
        if signal.data_quality_score is None:
            return reliability
        factor = max(0.0, min(1.0, signal.data_quality_score / 100.0))
        return round(reliability * factor, 1)

    def _adjust_freshness_by_quality(self, freshness: float, signal: NormalizedSignal) -> float:
        """데이터가 stale(후행) 이면 신선도를 추가로 낮춘다."""
        if signal.data_quality_score is None:
            return freshness
        if signal.data_quality_status == "stale":
            return round(freshness * 0.7, 1)
        return freshness

    def _get_direction_score(self, direction: str) -> float:
        scores = {
            "bullish": 1.0,
            "bearish": -1.0,
            "neutral": 0.0,
            "mixed": 0.0,
            "potential_bounce": 0.5,
            "correction_risk": -0.5,
            "event_risk": 0.0,
            "bullish_attention": 0.5,
            "bearish_attention": -0.5
        }
        return scores.get(direction, 0.0)

    def _get_strength_score(self, signal: NormalizedSignal, context: UserContext) -> float:
        if signal.signal_id == "FLOW_001":
            streak = signal.raw_value.get('streak_days', 0)
            if streak == 1:
                return 25
            elif streak == 2:
                return 40
            elif streak == 3:
                return 60
            elif 4 <= streak <= 5:
                return 75
            else:
                return 90

        elif signal.signal_id == "FLOW_002":
            streak = signal.raw_value.get('streak_days', 0)
            if streak == 1:
                return 25
            elif streak == 2:
                return 40
            elif streak == 3:
                return 60
            elif 4 <= streak <= 5:
                return 75
            else:
                return 90

        elif signal.signal_id == "FLOW_003":
            divergence = signal.raw_value.get('divergence_type', 'none')
            if divergence in ["개인 매수 vs 외국인 매도", "개인 매도 vs 외국인 매수"]:
                return 40
            else:
                return 0

        elif signal.signal_id == "TECH_001":
            alignment = signal.raw_value.get('alignment', '')
            if alignment in ["상승 정렬", "하락 정렬"]:
                return 85
            else:
                return 40

        elif signal.signal_id == "TECH_003":
            rsi = signal.raw_value.get('rsi', 50)
            if rsi <= 30 or rsi >= 70:
                return 85
            elif 30 < rsi <= 35 or 65 <= rsi < 70:
                return 65
            elif 35 < rsi <= 45 or 55 <= rsi < 65:
                return 40
            else:
                return 20

        elif signal.signal_id == "NEWS_002":
            pos = signal.raw_value.get('positive_count', 0)
            neg = signal.raw_value.get('negative_count', 0)
            if abs(pos - neg) > 3:
                return 65
            elif abs(pos - neg) > 1:
                return 40
            else:
                return 20

        elif signal.signal_id == "DISC_001":
            direction = signal.direction
            if direction == "bullish":
                return 75
            elif direction == "bearish":
                return 80
            elif direction == "mixed":
                return 70
            else:
                return 0

        elif signal.signal_id == "DISC_003":
            return 75

        elif signal.signal_id == "PATT_001":
            return 60

        elif signal.signal_id in ["PRICE_001", "PRICE_002", "PRICE_003"]:
            return 50

        return 50

    def _get_freshness_score(self, signal: NormalizedSignal) -> float:
        lag_days = signal.lag_days or 0

        if signal.signal_id in ["FLOW_001", "FLOW_002", "FLOW_003"]:
            if lag_days <= 1:
                return 90
            elif lag_days <= 3:
                return 70
            else:
                return 50

        elif signal.signal_id == "NEWS_002":
            days_ago = signal.raw_value.get('main_news_days_ago', 15)
            if 0 <= days_ago <= 1:
                return 100
            elif 2 <= days_ago <= 3:
                return 75
            elif 4 <= days_ago <= 7:
                return 50
            elif 8 <= days_ago <= 14:
                return 30
            else:
                return 15

        elif signal.signal_id == "DISC_003":
            return 80

        else:
            return 60

    def _get_reliability_score(self, signal: NormalizedSignal) -> float:
        if signal.signal_id == "FLOW_001":
            return 75
        elif signal.signal_id == "FLOW_002":
            return 70
        elif signal.signal_id == "FLOW_003":
            return 65
        elif signal.signal_id == "TECH_001":
            return 60
        elif signal.signal_id == "TECH_003":
            return 60
        elif signal.signal_id == "NEWS_002":
            return 45
        elif signal.signal_id == "DISC_001":
            return 90
        elif signal.signal_id == "DISC_003":
            return 90
        elif signal.signal_id == "PATT_001":
            sample_count = signal.raw_value.get('sample_count', 0)
            if sample_count < 30:
                return 30
            elif 30 <= sample_count < 100:
                return 50
            elif 100 <= sample_count < 300:
                return 70
            else:
                return 80
        else:
            return 50

    def _get_time_fit_score(self, signal: NormalizedSignal, context: UserContext) -> float:
        period = context.period
        time_horizon = signal.time_horizon

        if period in ["tomorrow", "1d"]:
            if time_horizon == "short":
                return 95
            elif time_horizon == "medium":
                return 60
            else:
                return 20

        elif period == "1w":
            if time_horizon == "short":
                return 85
            elif time_horizon == "medium":
                return 90
            else:
                return 30

        elif period == "1m":
            if time_horizon == "short":
                return 60
            elif time_horizon == "medium":
                return 95
            else:
                return 50

        else:
            if time_horizon == "short":
                return 30
            elif time_horizon == "medium":
                return 70
            else:
                return 95

    def _get_context_score(self, signal: NormalizedSignal, context: UserContext) -> float:
        risk_mode = context.risk_mode
        signal_id = signal.signal_id

        if risk_mode == "loss_control":
            if signal_id in ["FLOW_001", "PRICE_003"]:
                return 95
            elif signal_id in ["TECH_003", "DISC_001"]:
                return 70
            else:
                return 50

        elif risk_mode == "profit_protection":
            if signal_id in ["TECH_001", "NEWS_002"]:
                return 85
            elif signal_id in ["FLOW_002", "DISC_001"]:
                return 75
            else:
                return 50

        elif risk_mode == "entry_timing":
            if signal_id in ["PRICE_003", "TECH_003"]:
                return 80
            elif signal_id in ["FLOW_001", "DISC_003"]:
                return 75
            else:
                return 50

        else:
            return 50

    def _get_weights(self, period: str) -> dict:
        if period in ["tomorrow", "1d"]:
            return {
                'W_strength': 0.20,
                'W_freshness': 0.25,
                'W_reliability': 0.15,
                'W_time_fit': 0.25,
                'W_context': 0.15
            }
        elif period == "1w":
            return {
                'W_strength': 0.20,
                'W_freshness': 0.25,
                'W_reliability': 0.15,
                'W_time_fit': 0.25,
                'W_context': 0.15
            }
        elif period == "1m":
            return {
                'W_strength': 0.25,
                'W_freshness': 0.15,
                'W_reliability': 0.25,
                'W_time_fit': 0.20,
                'W_context': 0.15
            }
        else:
            return {
                'W_strength': 0.20,
                'W_freshness': 0.10,
                'W_reliability': 0.30,
                'W_time_fit': 0.15,
                'W_context': 0.25
            }

    def _get_output_priority(self, importance_score: float) -> str:
        if importance_score >= 80:
            return "primary"
        elif 60 <= importance_score < 80:
            return "secondary"
        elif 40 <= importance_score < 60:
            return "reference"
        else:
            return "background"

    def _get_interpretation(self, signal: NormalizedSignal) -> str:
        return signal.base_interpretation

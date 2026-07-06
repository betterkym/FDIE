from finsight.models import (
    ScoredSignal, ConflictResult, PatternResult, UserContext,
    DecisionCriteria, AnalysisResult, RawDataBundle
)


class InterpretationEngine:
    def generate_interpretation(
        self,
        scored_signals: list[ScoredSignal],
        conflicts: list[ConflictResult],
        pattern: PatternResult | None,
        context: UserContext
    ) -> tuple[str, list[dict], list[DecisionCriteria]]:
        headline = self._generate_headline(context, scored_signals)
        signal_interpretations = self._generate_signal_interpretations(scored_signals, context)
        decision_criteria = self._generate_decision_criteria(context, pattern)

        return headline, signal_interpretations, decision_criteria

    def build_data_limitations(
        self, data: RawDataBundle, upstream_limitations: list[str] | None = None
    ) -> list[str]:
        """사용자에게 보여줄 '데이터 한계' 섹션을 생성한다.

        실패한 소스는 '확인 불가'로, 사용 중인 소스는 해석 기준을 명시한다.
        절대 실패를 '없음/중립'으로 표현하지 않는다.
        """
        limitations: list[str] = list(upstream_limitations or [])
        quality = data.dataset_quality or {}

        # 공시: 실패 시에만 '확인 불가' (no_data 는 사실로 허용)
        disc_q = quality.get("disclosure")
        if disc_q is not None and not disc_q.is_available:
            msg = "OpenDART 공시 데이터를 정상적으로 가져오지 못해 최근 공시 여부는 확인되지 않았습니다."
            if msg not in limitations:
                limitations.append(msg)

        # 수급: 사용 중이면 후행성 고지
        flow_q = quality.get("flow")
        if flow_q is None or flow_q.is_available:
            limitations.append(
                "수급 데이터는 최신 제공일 기준으로 분석했으며, 분석일 대비 후행될 수 있습니다."
            )
        elif not flow_q.is_available:
            limitations.append(
                "수급(KIS) 데이터를 가져오지 못해 수급 신호는 확인 불가로 처리했습니다."
            )

        # 뉴스: 사용 중이면 제목·발행일 기준 해석 고지
        news_q = quality.get("news")
        if news_q is None or news_q.is_available:
            limitations.append("뉴스 신호는 제목과 발행일 기준으로만 해석했습니다.")
        elif not news_q.is_available:
            limitations.append("뉴스 데이터를 가져오지 못해 뉴스 신호는 확인 불가로 처리했습니다.")

        # Mock 고지
        source = (data.data_quality or {}).get("source", "")
        if "mock" in str(source).lower():
            limitations.append("샘플 데이터 기준으로 생성된 결과입니다.")

        # 중복 제거(순서 유지)
        seen = set()
        deduped = []
        for item in limitations:
            if item not in seen:
                seen.add(item)
                deduped.append(item)
        return deduped

    def _generate_headline(self, context: UserContext, signals: list[ScoredSignal]) -> str:
        action_label = "매도" if context.action == "sell" else "매수"
        period_label = self._get_period_label(context.period)

        primary_signals = [s for s in signals if s.output_priority == "primary"]

        if primary_signals:
            main_signal = primary_signals[0]
            signal_name = self._get_signal_name(main_signal.signal_id)
            return f"현재 {period_label} {action_label} 검토 상황에서는 {signal_name}이 해석의 중심에 놓입니다."
        else:
            return f"현재 {period_label} {action_label} 검토 상황에서는 여러 신호를 함께 읽는 구간입니다."

    def _generate_signal_interpretations(
        self, signals: list[ScoredSignal], context: UserContext
    ) -> list[dict]:
        interpretations = []

        for signal in signals:
            if signal.output_priority == "background":
                continue

            interpretation_text = self._interpret_signal(signal, context)

            interpretations.append({
                "signal_id": signal.signal_id,
                "name": self._get_signal_name(signal.signal_id),
                "priority": signal.output_priority,
                "direction": signal.direction,
                "evidence": signal.evidence,
                "interpretation": interpretation_text,
                "importance_score": signal.importance_score
            })

        interpretations.sort(key=lambda x: x['importance_score'], reverse=True)
        return interpretations

    def _interpret_signal(self, signal: ScoredSignal, context: UserContext) -> str:
        return signal.interpretation

    def _generate_decision_criteria(
        self, context: UserContext, pattern: PatternResult | None
    ) -> list[DecisionCriteria]:
        criteria = []

        if context.risk_mode == "loss_control":
            criteria.append(DecisionCriteria(
                label="A",
                title="하방 압력 기준",
                description="손실 확대 요인이 실제로 이어지는지를 앞에 두는 기준입니다.",
                rationale=[
                    "외국인의 지속적인 순매도",
                    "20일 이동평균 약화",
                    "지지선이 점진적으로 하락 중"
                ],
                confirmation_conditions=[
                    "외국인 순매도가 3거래일 이상 더 이어지거나 누적 매도금액이 확대될 경우",
                    "현재가가 최근 지지선 아래로 밀려 지지선이 저항선으로 바뀔 경우",
                    "평균보다 큰 거래량을 동반한 하락봉이 나오며 매도 압력이 확인될 경우"
                ],
                risks=[
                    "외국인 매도를 리스크의 중심에 두면 하방 압력은 먼저 잡히지만, RSI 과매도권에서 기관 매수가 붙어 가격이 지지선 위에 머무는 구간은 늦게 읽힐 수 있습니다.",
                    "그 구간에서 거래량이 회복되면 단기 회복이 수급 전환보다 먼저 나타날 수 있어, 읽는 기준이 늦으면 회복 초입을 뒤늦게 보게 됩니다."
                ],
                pattern_reference=None
            ))

            criteria.append(DecisionCriteria(
                label="B",
                title="회복 신뢰도 기준",
                description="반등 단서가 단순 기술 반등을 넘어 수급·거래량으로 이어지는지를 보는 기준입니다.",
                rationale=[
                    "RSI가 과매도 수준에 가까움",
                    "낮은 가격대에서 거래 중",
                    "최근 부정 뉴스가 어느 정도 반영되었을 가능성"
                ],
                confirmation_conditions=[
                    "외국인 순매도 금액이 전일 대비 줄어 매도 강도 둔화가 보일 경우",
                    "외국인 수급이 순매수로 전환되어 하방 압력이 풀리는 경우",
                    "상승일 거래량이 평소보다 늘어 기술적 반등에 실제 매수세가 붙을 경우",
                    "현재가가 20일 이동평균 위로 올라와 단기 추세 회복이 확인될 경우"
                ],
                risks=[
                    "외국인 순매도가 계속되는 동안 반등을 기다리면, 지지선 이탈 시 손실 폭이 더 커질 수 있습니다.",
                    "RSI 반등만 있고 수급 전환이나 거래량이 붙지 않으면, 반등은 짧게 끝나는 기술적 반등에 그칠 수 있습니다."
                ],
                pattern_reference=None
            ))

            criteria.append(DecisionCriteria(
                label="C",
                title="엇갈림 해소 기준",
                description="외국인 매도와 반등 단서가 동시에 잡힐 때 어느 쪽 힘이 오래 남는지를 보는 기준입니다.",
                rationale=[
                    "외국인 순매도 vs 기관 순매수의 혼재",
                    "RSI 반등 신호 vs 약한 거래량",
                    "공시 예정일까지의 기간 고려"
                ],
                confirmation_conditions=[
                    "향후 2-3거래일 동안 외국인 매도와 기관 매수 중 어느 쪽 금액이 더 커지는지",
                    "현재가가 최근 지지선 위에서 버티는지, 지지선 아래로 내려가는지",
                    "신규 공시나 뉴스가 실적 부담을 키우는 악재인지, 이미 반영된 재료를 해소하는 호재성 완화인지"
                ],
                risks=[
                    "공시 전후로 가격이 먼저 움직이면, 관찰하는 동안 지지선 이탈이나 급반등이 먼저 나올 수 있습니다.",
                    "외국인과 기관 수급 중 한쪽이 갑자기 커지면 해석의 결이 또렷해지기 전에 가격이 먼저 반응할 수 있습니다."
                ],
                pattern_reference=None
            ))

        else:
            criteria = self._get_default_criteria(context)

        return criteria

    def _get_default_criteria(self, context: UserContext) -> list[DecisionCriteria]:
        criteria = []

        criteria.append(DecisionCriteria(
            label="A",
            title="중심 신호 기준",
            description="현재 가격을 가장 잘 설명하는 신호가 유지되는지를 보는 기준입니다.",
            rationale=[
                "가장 높은 설명력 신호의 방향",
                "악재성 부담 신호와 호재성 완화 신호의 개수 차이"
            ],
            confirmation_conditions=[
                "가장 높은 설명력 신호가 같은 방향으로 유지되는지",
                "반대 신호가 현재 판독을 뒤집을 만큼 강해지는지"
            ],
            risks=[
                "신호의 급변이 있을 수 있습니다."
            ],
            pattern_reference=None
        ))

        criteria.append(DecisionCriteria(
            label="B",
            title="근거 보강 기준",
            description="주요 신호가 단독으로 움직이지 않고 다른 데이터와 맞물리는지를 보는 기준입니다.",
            rationale=[
                "수급·가격·뉴스 중 같은 방향으로 붙는 근거",
                "새 데이터가 기존 부담 또는 완화 해석을 강화하는지"
            ],
            confirmation_conditions=[
                "수급, 가격 위치, 뉴스 중 두 개 이상이 같은 방향으로 맞물리는지",
                "새 공시나 뉴스가 악재성 부담인지 호재성 완화인지 명확히 분류되는지"
            ],
            risks=[
                "여러 신호가 모두 맞아떨어질 때까지 기다리면, 수급 전환이나 공시 해소에 가격이 먼저 반응한 구간은 뒤늦게 확인될 수 있습니다."
            ],
            pattern_reference=None
        ))

        criteria.append(DecisionCriteria(
            label="C",
            title="결 변화 기준",
            description="새 수급, 공시, 가격 반응이 기존 해석을 바꿀 만큼 커지는지를 보는 기준입니다.",
            rationale=[
                "기존 중심 신호를 뒤집을 만큼 큰 새 수급 변화",
                "공시·뉴스가 기존 해석과 반대로 가격에 반영되는지"
            ],
            confirmation_conditions=[
                "외국인·기관 수급 중 한쪽 금액이 뚜렷하게 커져 기존 판독을 바꾸는지",
                "공시나 뉴스 이후 가격 반응이 기존 부담 또는 완화 해석과 반대로 움직이는지"
            ],
            risks=[
                "해석의 결이 또렷해지기 전에 수급 변화나 공시 이벤트가 가격에 먼저 반영되면, 회복 또는 이탈의 초입은 사후적으로만 확인될 수 있습니다."
            ],
            pattern_reference=None
        ))

        return criteria

    def _get_period_label(self, period: str) -> str:
        labels = {
            "tomorrow": "내일",
            "1d": "내일",
            "1w": "1주",
            "1m": "1개월",
            "3m_plus": "3개월 이상"
        }
        return labels.get(period, period)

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

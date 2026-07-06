from finsight.models import AnalysisResult


class ComplianceGuard:
    """최종 출력 안전 필터.

    추천/확률/모호한 AI 표현/위험 표현을 차단하고 안전한 표현으로 치환한다.
    전체 결과를 재귀적으로 정제해 어떤 필드에도 금지 표현이 남지 않게 한다.
    """

    # 치환 규칙 (긴 표현 먼저 적용해야 부분 문자열 충돌을 막는다)
    REPLACEMENTS = {
        # --- 직접 추천 ---
        "매수 추천": "매수 기준 참고",
        "매도 추천": "매도 기준 참고",
        "매수하세요": "매수 기준을 확인할 수 있습니다",
        "매도하세요": "매도 기준을 확인할 수 있습니다",
        "추천합니다": "참고할 수 있습니다",
        "사세요": "확인할 수 있습니다",
        "파세요": "확인할 수 있습니다",
        "정답입니다": "하나의 판단 기준이 될 수 있습니다",
        "확실합니다": "가능성이 있습니다",
        "보장됩니다": "예상할 수 있습니다",
        "현명합니다": "고려할 가치가 있습니다",
        # --- 확률/성공률 ---
        "매수 성공률": "유사 사례에서 상승한 비율",
        "매도 성공률": "유사 사례에서 하락한 비율",
        "성공률": "유사 사례의 결과 분포",
        "승률": "유사 사례의 결과 분포",
        "적중률": "유사 사례의 결과 분포",
        "하락 확률": "하락한 사례 비율",
        "상승 확률": "상승한 사례 비율",
        "확률상 팔아야": "과거 분포상 하락 사례가 많았고",
        "확률상 사야": "과거 분포상 상승 사례가 많았고",
        # --- 모호한 AI 표현 ---
        "종합적으로 고려해야 합니다": "지금은 먼저 볼 신호를 확인하고, 그다음 순서로 점검할 수 있습니다",
        "종합적으로 고려": "먼저 볼 신호부터 순서대로 확인",
        "신중한 접근": "확인 순서 점검",
        "투자 성향에 따라": "확인 기준에 따라",
        "추가적인 확인이 필요합니다": "다음 항목을 확인할 수 있습니다",
        "추가적인 확인": "다음 확인 항목",
        "여러 요소를 함께": "확인 순서대로",
        "복합적으로 판단": "확인 순서대로 점검",
        "시그널이 혼재": "두 신호가 갈립니다",
        "신호가 혼재되어 바로": "두 신호가 갈려 바로",
        "신호가 혼재되어 있습니다": "두 신호가 갈립니다",
        "신호가 혼재되어": "두 신호가 갈려",
        "신호가 혼재": "두 신호가 갈립니다",
        "순매sell": "순매도",
        "연속 sell": "연속 매도",
        "연속 buy": "연속 매수",
        " vs ": " 대 ",
        # --- 어색/위험 표현 ---
        "반등의 필수 조건입니다": "반등 신뢰도를 높이는 주요 확인 조건입니다.",
        "반등의 필수 조건": "반등 신뢰도를 높이는 주요 확인 조건",
        "필수 조건": "주요 확인 조건",
        "지지선이 돌파될 경우": "지지선이 이탈될 경우",
        "바닥에서 팔 수 있습니다": "지지선 위에서 가격이 버티고 거래량이 붙으면 단기 회복이 먼저 나타날 수 있어, 읽는 기준이 늦을 경우 회복 초입을 뒤늦게 보게 됩니다",
        "최적의 진입/이탈 시점을 놓칠 수 있습니다": "해석의 결이 또렷해지기 전에 수급 변화나 공시 이벤트가 가격에 먼저 반영될 수 있습니다",
        "최적의 진입/이탈 시점": "해석의 결이 또렷해지기 전에 나타나는 가격 변동",
    }

    LEGAL_CAVEAT = (
        "이 분석은 현재 확인 가능한 시장 신호와 과거 유사 사례를 바탕으로 한 "
        "정보 제공용 해석입니다. 특정 종목의 매수 또는 매도 권유 목적이 없고, "
        "최종 투자 결정은 사용자 본인의 판단과 책임에 따라 이루어져야 합니다."
    )

    def __init__(self):
        # 긴 표현 우선 적용
        self._ordered = sorted(self.REPLACEMENTS.items(), key=lambda kv: len(kv[0]), reverse=True)

    def guard_result(self, result: AnalysisResult) -> AnalysisResult:
        result.legal_caveat = self.LEGAL_CAVEAT

        result.headline_summary = self._clean_text(result.headline_summary)

        for signal in (result.priority_signals or []) + (result.supporting_signals or []) \
                + (result.reference_signals or []):
            self._clean_signal(signal)

        for interp in result.signal_interpretations or []:
            self._clean_dict_inplace(interp)

        for conflict in result.conflict_results or []:
            conflict.user_explanation = self._clean_text(conflict.user_explanation)
            conflict.why_dominant = self._clean_text(conflict.why_dominant)
            conflict.decision_criteria = [self._clean_text(c) for c in conflict.decision_criteria]

        if result.pattern_result:
            result.pattern_result.interpretation = self._clean_text(result.pattern_result.interpretation)
            result.pattern_result.caveats = [self._clean_text(c) for c in result.pattern_result.caveats]

        for criteria in result.decision_criteria or []:
            criteria.title = self._clean_text(criteria.title)
            criteria.description = self._clean_text(criteria.description)
            criteria.rationale = [self._clean_text(r) for r in criteria.rationale]
            criteria.confirmation_conditions = [self._clean_text(r) for r in criteria.confirmation_conditions]
            criteria.risks = [self._clean_text(r) for r in criteria.risks]

        # 재귀 정제가 필요한 자유형 dict/list 필드
        result.explanation = self._clean_obj(result.explanation)
        result.summary_30s = self._clean_obj(result.summary_30s)
        result.position_basis = self._clean_obj(result.position_basis)
        result.data_source_status = self._clean_obj(result.data_source_status)
        result.market_detail_brief = self._clean_obj(result.market_detail_brief)
        result.stock_profile_brief = self._clean_obj(result.stock_profile_brief)
        result.data_limitations = [self._clean_text(l) for l in (result.data_limitations or [])]
        result.next_checks = [self._clean_text(n) for n in (result.next_checks or [])]
        result.since_entry_changes = [self._clean_text(c) for c in (result.since_entry_changes or [])]

        return result

    # ---------------- helpers ----------------

    def _clean_signal(self, signal) -> None:
        signal.interpretation = self._clean_text(signal.interpretation)
        if signal.evidence:
            signal.evidence = [self._clean_text(e) for e in signal.evidence]
        if signal.caveats:
            signal.caveats = [self._clean_text(c) for c in signal.caveats]

    def _clean_dict_inplace(self, d: dict) -> None:
        for key, value in list(d.items()):
            d[key] = self._clean_obj(value)

    def _clean_obj(self, obj):
        if isinstance(obj, str):
            return self._clean_text(obj)
        if isinstance(obj, dict):
            return {k: self._clean_obj(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._clean_obj(v) for v in obj]
        if isinstance(obj, tuple):
            return tuple(self._clean_obj(v) for v in obj)
        return obj

    def _clean_text(self, text):
        if not text or not isinstance(text, str):
            return text
        cleaned = text
        for phrase, replacement in self._ordered:
            if phrase in cleaned:
                cleaned = cleaned.replace(phrase, replacement)
        return cleaned

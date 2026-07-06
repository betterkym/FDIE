import json
from pathlib import Path
from finsight.models import PatternResult, RawDataBundle, UserContext, ScoredSignal


class PatternEngine:
    def __init__(self):
        self.template_path = Path(__file__).parent.parent.parent / "data" / "mock" / "pattern_templates.json"
        self._load_templates()

    def _load_templates(self):
        """패턴 템플릿 로드"""
        try:
            with open(self.template_path, 'r', encoding='utf-8') as f:
                self.templates = json.load(f)
        except Exception:
            self.templates = {}

    def _select_template(self, signals: list | None) -> dict:
        """신호의 방향에 따라 적절한 템플릿 선택"""
        if not signals:
            return self.templates.get('default_pattern', {})

        # 신호 방향 분석
        bullish_count = sum(1 for s in signals if 'bullish' in str(s.direction))
        bearish_count = sum(1 for s in signals if 'bearish' in str(s.direction))

        if bearish_count > bullish_count + 2:
            return self.templates.get('bearish_pattern', self.templates.get('default_pattern', {}))
        elif bullish_count > bearish_count + 2:
            return self.templates.get('bullish_pattern', self.templates.get('default_pattern', {}))
        else:
            return self.templates.get('neutral_pattern', self.templates.get('default_pattern', {}))

    def match_patterns(
        self, data: RawDataBundle, context: UserContext, signals: list[ScoredSignal] | None = None
    ) -> PatternResult | None:
        # 실제 패턴 데이터가 있으면 우선 사용
        if data.pattern_data:
            pattern = data.pattern_data
            is_mock = False
        else:
            # 패턴 데이터 없으면 템플릿 선택
            pattern = self._select_template(signals)
            is_mock = True

        if not pattern:
            return None
        window = self._get_outcome_window(context.period)
        outcomes = pattern.get('outcomes', {})
        window_outcomes = outcomes.get(window, {})

        interpretation = self._generate_interpretation(
            pattern, window, window_outcomes, context, is_mock
        )

        caveats = [
            "과거 유사 사례는 미래를 예측하지 않습니다.",
            "현재 시장 상황과 정확히 동일하지 않을 수 있습니다.",
            "통계는 참고 자료일 뿐입니다."
        ]

        # Mock 템플릿 사용 시 추가 고지
        if is_mock:
            caveats.insert(0, "이 표본은 통계 기준 모음이며, 현재 종목의 정확한 과거 사례가 아닙니다.")

        return PatternResult(
            sample_count=pattern.get('sample_count', 0),
            match_method=pattern.get('match_method', 'unknown'),
            avg_similarity=pattern.get('avg_similarity', 0.0),
            pattern_reliability=pattern.get('pattern_reliability', 0.0),
            outcome_window_focus=window,
            outcomes=window_outcomes,
            interpretation=interpretation,
            caveats=caveats,
            representative_cases=pattern.get("representative_cases", [])[:3],
        )

    def _get_outcome_window(self, period: str) -> str:
        if period in ["tomorrow", "1d"]:
            return "1d"
        elif period == "1w":
            return "5d"
        else:
            return "20d"

    def _generate_interpretation(
        self, pattern: dict, window: str, window_outcomes: dict, context: UserContext, is_mock: bool = False
    ) -> str:
        sample_count = pattern.get('sample_count', 0)
        up_ratio = window_outcomes.get('up_ratio', 0)
        down_ratio = window_outcomes.get('down_ratio', 0)
        flat_ratio = window_outcomes.get('flat_ratio', 100 - up_ratio - down_ratio)
        avg_return = window_outcomes.get('avg_return', 0)
        median_return = window_outcomes.get('median_return')
        volatility = window_outcomes.get('volatility', 0)

        window_label = self._get_window_label(window)

        # 표본 부족 시 (실제 데이터이고 30건 미만)
        if not is_mock and sample_count < 30:
            return (
                "유사 사례 수가 부족해 과거 통계는 표시하지 않습니다. "
                "이번 분석은 현재 신호의 방향과 데이터 품질을 중심으로 읽습니다."
            )

        median_part = ""
        if median_return is not None:
            median_part = f" 중앙값 수익률은 {median_return:+.2f}%,"

        # Mock 데이터 사용 시 표현 변경
        data_source = "통계 표본" if is_mock else "유사 사례"
        certainty_phrase = "참고할 수 있는" if is_mock else "참고할 수 있는"

        interpretation = (
            f"시장 신호 기준 {data_source} {sample_count}건의 {window_label} 후 "
            f"상승 {up_ratio}%, 하락 {down_ratio}%, 횡보 {flat_ratio}% 분포입니다. "
            f"평균 수익률 {avg_return:+.2f}%,{median_part} 변동성 {volatility:.1f}%. "
            f"이 분포는 현재 결과 예측이 아니라 {certainty_phrase} 참고 자료입니다."
        )
        return interpretation

    def _get_window_label(self, window: str) -> str:
        labels = {
            "1d": "1거래일",
            "5d": "5거래일",
            "20d": "20거래일"
        }
        return labels.get(window, window)

    def _get_period_label(self, period: str) -> str:
        labels = {
            "tomorrow": "내일",
            "1d": "내일",
            "1w": "1주",
            "1m": "1개월",
            "3m_plus": "3개월 이상"
        }
        return labels.get(period, period)

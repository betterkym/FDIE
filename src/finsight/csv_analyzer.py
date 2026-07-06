"""CSV 파일 기반 배치 분석"""
import pandas as pd
from typing import List, Dict, Tuple, Optional
from finsight.models import UserRequest, AnalysisResult
from finsight.engines.decision_engine import FinSightDecisionEngine


class CSVAnalyzer:
    """CSV 파일의 거래 내역을 자동으로 분석"""

    # 가능한 컬럼 이름 변형들
    SYMBOL_COLS = ['종목코드', 'symbol', 'ticker', '코드', 'code']
    COMPANY_COLS = ['회사명', 'company', 'name', '종목명', 'company_name']
    ACTION_COLS = ['의도', 'action', 'type', '거래유형', '매매']
    PRICE_COLS = ['현재가', 'price', 'current_price', '가격']
    AVG_PRICE_COLS = ['평균취득가', 'avg_price', '평균가', '평가손익기준가']
    PERIOD_COLS = ['투자기간', 'period', '기간', 'timeframe']
    CONCERN_COLS = ['관심사', 'concern', '주요질문', 'question', '비고']

    def __init__(self):
        self.engine = FinSightDecisionEngine()

    def detect_columns(self, df: pd.DataFrame) -> Dict[str, Optional[str]]:
        """CSV의 컬럼을 자동 감지"""
        detected = {
            'symbol': None,
            'company': None,
            'action': None,
            'current_price': None,
            'avg_price': None,
            'period': None,
            'concern': None,
        }

        df_cols_lower = [col.lower() for col in df.columns]

        for col in df.columns:
            col_lower = col.lower()

            if not detected['symbol'] and any(x in col_lower for x in self.SYMBOL_COLS):
                detected['symbol'] = col
            elif not detected['company'] and any(x in col_lower for x in self.COMPANY_COLS):
                detected['company'] = col
            elif not detected['action'] and any(x in col_lower for x in self.ACTION_COLS):
                detected['action'] = col
            elif not detected['current_price'] and any(x in col_lower for x in self.PRICE_COLS):
                detected['current_price'] = col
            elif not detected['avg_price'] and any(x in col_lower for x in self.AVG_PRICE_COLS):
                detected['avg_price'] = col
            elif not detected['period'] and any(x in col_lower for x in self.PERIOD_COLS):
                detected['period'] = col
            elif not detected['concern'] and any(x in col_lower for x in self.CONCERN_COLS):
                detected['concern'] = col

        return detected

    def normalize_action(self, action_str: str) -> str:
        """거래 의도 정규화"""
        if not action_str:
            return "analysis"

        action_lower = str(action_str).lower()

        if any(x in action_lower for x in ['sell', '매도', '판매', '팔']):
            return "sell"
        elif any(x in action_lower for x in ['buy', '매수', '구매', '삼']):
            return "buy"
        else:
            return "analysis"

    def normalize_period(self, period_str: str) -> str:
        """투자 기간 정규화"""
        if not period_str:
            return "1w"

        period_lower = str(period_str).lower()

        if any(x in period_lower for x in ['내일', 'tomorrow', '1d', 'day']):
            return "tomorrow"
        elif any(x in period_lower for x in ['1주', '1w', 'week']):
            return "1w"
        elif any(x in period_lower for x in ['1개월', '1m', 'month']):
            return "1m"
        elif any(x in period_lower for x in ['3개월', '3m', '장기', 'long']):
            return "3m_plus"
        else:
            return "1w"

    def analyze_csv(
        self, df: pd.DataFrame, column_mapping: Optional[Dict[str, str]] = None
    ) -> Tuple[List[AnalysisResult], List[Dict]]:
        """CSV 전체 분석"""

        # 컬럼 자동 감지
        if column_mapping is None:
            column_mapping = self.detect_columns(df)

        results = []
        errors = []

        for idx, row in df.iterrows():
            try:
                # 필수 데이터 추출
                symbol = str(row.get(column_mapping['symbol'], '')).strip()
                if not symbol:
                    errors.append({
                        'row': idx + 2,  # 헤더 + 1
                        'error': '종목코드 없음'
                    })
                    continue

                company = str(row.get(column_mapping['company'], symbol)).strip()
                action = self.normalize_action(row.get(column_mapping['action'], 'analysis'))

                # 가격 정보
                try:
                    current_price = float(row.get(column_mapping['current_price'], 0))
                except (ValueError, TypeError):
                    current_price = None

                try:
                    avg_price = float(row.get(column_mapping['avg_price'], None)) if column_mapping['avg_price'] else None
                except (ValueError, TypeError):
                    avg_price = None

                period = self.normalize_period(row.get(column_mapping['period'], '1w'))
                concern = str(row.get(column_mapping['concern'], '')).strip() or None

                # UserRequest 생성
                request = UserRequest(
                    symbol=symbol,
                    company_name=company,
                    action=action,
                    avg_price=avg_price,
                    current_price=current_price,
                    period=period,
                    concern=concern
                )

                # 분석 실행
                result = self.engine.analyze(request)
                results.append(result)

            except Exception as e:
                errors.append({
                    'row': idx + 2,
                    'error': str(e)
                })

        return results, errors

    def export_results_to_dataframe(self, results: List[AnalysisResult]) -> pd.DataFrame:
        """분석 결과를 DataFrame으로 변환 (UI 표시용)"""
        data = []

        for result in results:
            # 우선 신호 추출
            primary_signals = ', '.join([s.signal_id for s in result.priority_signals]) if result.priority_signals else 'N/A'

            # 충돌 정보
            conflicts = ', '.join([c.conflict_type for c in result.conflict_results]) if result.conflict_results else '없음'

            row = {
                '종목': f"{result.user_context.action} / {result.user_context.period}",
                '현재포지션': result.user_context.position_state or 'N/A',
                '손익률': f"{result.user_context.pnl_pct:+.2f}%" if result.user_context.pnl_pct else 'N/A',
                '주요신호': primary_signals,
                '충돌': conflicts,
                '헤드라인': result.headline_summary[:60] + '...' if len(result.headline_summary) > 60 else result.headline_summary,
            }
            data.append(row)

        return pd.DataFrame(data)

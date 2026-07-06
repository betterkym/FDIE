import requests
import os
from typing import Dict
from finsight.data_providers.base import DataProvider
from finsight.models import RawDataBundle, UserRequest


class EcosDataProvider(DataProvider):
    """한국은행 경제통계시스템 (ECOS) API 제공자 - 거시경제 지표"""

    def __init__(self):
        self.api_key = os.getenv('ECOS_API_KEY')
        self.base_url = "https://ecos.bok.or.kr/api"

    def fetch_data(self, request: UserRequest) -> RawDataBundle:
        """ECOS API에서 경제 지표 조회"""
        try:
            macro_data = self._fetch_macro_indicators()
            return RawDataBundle(
                price_data={},
                flow_data={},
                technical_data={},
                disclosure_data={},
                news_data={},
                pattern_data=macro_data,
                data_quality={
                    'source': 'ecos',
                    'timestamp': 'latest',
                    'completeness': 0.75
                }
            )
        except Exception as e:
            print(f"ECOS API Error: {e}")
            return RawDataBundle(
                price_data={},
                flow_data={},
                technical_data={},
                disclosure_data={},
                news_data={},
                data_quality={'source': 'ecos_error', 'completeness': 0.0}
            )

    def _fetch_macro_indicators(self) -> Dict:
        """주요 거시경제 지표 조회"""
        try:
            # 주요 지표들
            indicators = {
                'INTEREST_RATE': '060000',  # 기준금리
                'INFLATION': '010150001',    # 소비자물가
                'KOSPI': '0064000001',       # KOSPI
                'KOSDAQ': '0064100001',      # KOSDAQ
                'EXPORTS': '010061005',      # 수출
                'UNEMPLOYMENT': '901Y001',   # 실업률
            }

            macro_data = {}

            for name, code in indicators.items():
                try:
                    params = {
                        'authentication': self.api_key,
                        'statistic_code': code,
                        'period': 'M',
                        'data_format': 'json'
                    }

                    response = requests.get(
                        f"{self.base_url}/StatisticSearch",
                        params=params,
                        timeout=5
                    )

                    if response.status_code == 200:
                        data = response.json()
                        macro_data[name] = self._parse_ecos_response(data)
                except Exception as e:
                    print(f"Failed to fetch {name}: {e}")
                    macro_data[name] = {}

            return {
                'macro_indicators': macro_data,
                'market_context': self._analyze_macro_context(macro_data)
            }

        except Exception as e:
            print(f"Failed to fetch macro indicators: {e}")
            return {}

    def _parse_ecos_response(self, data: Dict) -> Dict:
        """ECOS API 응답 파싱"""
        try:
            result = data.get('StatisticSearch', {})
            if result.get('result', {}).get('code') == '00':
                rows = result.get('row', [])
                if rows:
                    return {
                        'latest': rows[0] if isinstance(rows, list) else rows,
                        'count': len(rows) if isinstance(rows, list) else 1
                    }
        except Exception as e:
            print(f"Failed to parse ECOS response: {e}")
        return {}

    def _analyze_macro_context(self, macro_data: Dict) -> str:
        """거시경제 상황 분석"""
        try:
            # 간단한 분석: 금리, 인플레이션 등을 보고 시장 환경 판단
            # 이 부분은 실제 데이터가 들어오면 더 정교하게 구현 가능
            return "macro_context_pending"
        except Exception:
            return "analysis_failed"

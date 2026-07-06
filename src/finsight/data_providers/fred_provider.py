import requests
import os
from typing import Dict, List
from finsight.data_providers.base import DataProvider
from finsight.models import RawDataBundle, UserRequest


class FredDataProvider(DataProvider):
    """미국 연방준비제도 경제 데이터 API (FRED) 제공자"""

    def __init__(self):
        self.api_key = os.getenv('FRED_API_KEY')
        self.base_url = "https://api.stlouisfed.org/fred"

    def fetch_data(self, request: UserRequest) -> RawDataBundle:
        """FRED API에서 미국 경제 지표 조회"""
        try:
            us_indicators = self._fetch_us_economic_indicators()
            return RawDataBundle(
                price_data={},
                flow_data={},
                technical_data={},
                disclosure_data={},
                news_data={},
                pattern_data=us_indicators,
                data_quality={
                    'source': 'fred',
                    'timestamp': 'latest',
                    'completeness': 0.7
                }
            )
        except Exception as e:
            print(f"FRED API Error: {e}")
            return RawDataBundle(
                price_data={},
                flow_data={},
                technical_data={},
                disclosure_data={},
                news_data={},
                data_quality={'source': 'fred_error', 'completeness': 0.0}
            )

    def _fetch_us_economic_indicators(self) -> Dict:
        """미국 주요 경제 지표 조회"""
        try:
            # 주요 경제 지표 코드들
            indicators = {
                'US_GDP': 'A191RL1Q225SBEA',           # 실질 GDP 성장률
                'US_UNEMPLOYMENT': 'UNRATE',           # 실업률
                'US_INFLATION': 'CPIAUCSL',            # 소비자물가지수
                'US_FED_RATE': 'FEDFUNDS',             # 연방기금금리
                'US_10Y_YIELD': 'DGS10',               # 10년물 수익률
                'VIX_INDEX': 'VIXCLS',                 # VIX 지수
                'DXY_INDEX': 'DEXUSEU',                # 달러 인덱스
            }

            us_data = {}

            for name, series_id in indicators.items():
                try:
                    us_data[name] = self._fetch_series(series_id)
                except Exception as e:
                    print(f"Failed to fetch {name}: {e}")
                    us_data[name] = {}

            return {
                'us_indicators': us_data,
                'global_market_context': self._analyze_global_context(us_data)
            }

        except Exception as e:
            print(f"Failed to fetch US economic indicators: {e}")
            return {}

    def _fetch_series(self, series_id: str) -> Dict:
        """FRED 시계열 데이터 조회"""
        try:
            params = {
                'api_key': self.api_key,
                'file_type': 'json',
                'limit': 10  # 최근 10개 데이터 포인트
            }

            response = requests.get(
                f"{self.base_url}/series/data",
                params={**params, 'series_id': series_id},
                timeout=5
            )

            if response.status_code == 200:
                data = response.json()
                observations = data.get('observations', [])
                if observations:
                    return {
                        'series_id': series_id,
                        'latest_value': observations[-1].get('value'),
                        'latest_date': observations[-1].get('date'),
                        'recent_trend': self._calculate_trend(observations),
                        'data_points': len(observations)
                    }
            return {}
        except Exception as e:
            print(f"Failed to fetch series {series_id}: {e}")
            return {}

    def _calculate_trend(self, observations: List[Dict]) -> str:
        """최근 추세 계산"""
        try:
            if len(observations) < 2:
                return 'insufficient_data'

            values = []
            for obs in observations[-5:]:  # 최근 5개
                val = obs.get('value')
                if val and val != '.':
                    try:
                        values.append(float(val))
                    except Exception:
                        pass

            if len(values) < 2:
                return 'unknown'

            if values[-1] > values[0]:
                return 'increasing'
            elif values[-1] < values[0]:
                return 'decreasing'
            else:
                return 'stable'
        except Exception:
            return 'unknown'

    def _analyze_global_context(self, us_data: Dict) -> Dict:
        """글로벌 시장 환경 분석"""
        try:
            analysis = {
                'fed_policy': self._interpret_fed_policy(us_data),
                'dollar_strength': self._interpret_dollar_strength(us_data),
                'risk_sentiment': self._interpret_risk_sentiment(us_data),
            }
            return analysis
        except Exception as e:
            print(f"Failed to analyze global context: {e}")
            return {}

    def _interpret_fed_policy(self, us_data: Dict) -> str:
        """연준 정책 해석"""
        fed_rate = us_data.get('US_FED_RATE', {})
        if fed_rate.get('latest_trend') == 'increasing':
            return 'tightening'
        elif fed_rate.get('latest_trend') == 'decreasing':
            return 'easing'
        return 'neutral'

    def _interpret_dollar_strength(self, us_data: Dict) -> str:
        """달러 강도 해석"""
        dxy = us_data.get('DXY_INDEX', {})
        if dxy.get('latest_trend') == 'increasing':
            return 'strong_dollar'
        elif dxy.get('latest_trend') == 'decreasing':
            return 'weak_dollar'
        return 'neutral'

    def _interpret_risk_sentiment(self, us_data: Dict) -> str:
        """리스크 심리 해석"""
        vix = us_data.get('VIX_INDEX', {})
        try:
            vix_value = float(vix.get('latest_value', 0))
            if vix_value > 20:
                return 'risk_off'
            elif vix_value < 12:
                return 'risk_on'
            else:
                return 'neutral'
        except Exception:
            return 'unknown'

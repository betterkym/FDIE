import requests
import os
from typing import Dict, List
from datetime import datetime, timedelta
from finsight.data_providers.base import DataProvider
from finsight.models import RawDataBundle, UserRequest


class NaverDataProvider(DataProvider):
    """Naver 뉴스 및 주식 정보 API 제공자"""

    def __init__(self):
        self.client_id = os.getenv('NAVER_CLIENT_ID')
        self.client_secret = os.getenv('NAVER_CLIENT_SECRET')
        self.base_url = "https://openapi.naver.com/v1"

    def fetch_data(self, request: UserRequest) -> RawDataBundle:
        """Naver API에서 뉴스 및 주식 정보 조회"""
        try:
            news = self._fetch_news(request.company_name)
            return RawDataBundle(
                price_data={},
                flow_data={},
                technical_data={},
                disclosure_data={},
                news_data=news,
                data_quality={
                    'source': 'naver',
                    'timestamp': 'latest',
                    'completeness': 0.7
                }
            )
        except Exception as e:
            print(f"Naver API Error: {e}")
            return RawDataBundle(
                price_data={},
                flow_data={},
                technical_data={},
                disclosure_data={},
                news_data={},
                data_quality={'source': 'naver_error', 'completeness': 0.0}
            )

    def _fetch_news(self, company_name: str) -> Dict:
        """최근 뉴스 조회"""
        try:
            headers = {
                'X-Naver-Client-Id': self.client_id,
                'X-Naver-Client-Secret': self.client_secret
            }

            params = {
                'query': company_name,
                'display': 10,
                'sort': 'date'
            }

            response = requests.get(
                f"{self.base_url}/search/news.json",
                headers=headers,
                params=params,
                timeout=5
            )

            if response.status_code == 200:
                data = response.json()
                return self._parse_news(data.get('items', []))
            return {}
        except Exception as e:
            print(f"Failed to fetch news: {e}")
            return {}

    def _parse_news(self, items: List[Dict]) -> Dict:
        """뉴스 데이터 파싱"""
        news_list = []
        for item in items[:10]:
            news_list.append({
                'title': self._remove_html_tags(item.get('title', '')),
                'description': self._remove_html_tags(item.get('description', '')),
                'link': item.get('link', ''),
                'pubDate': item.get('pubDate', ''),
            })

        return {
            'recent_news': news_list,
            'total_count': len(news_list),
            'sentiment': self._analyze_sentiment(news_list)
        }

    def _remove_html_tags(self, text: str) -> str:
        """HTML 태그 제거"""
        import re
        return re.sub(r'<[^>]+>', '', text)

    def _analyze_sentiment(self, news_list: List[Dict]) -> str:
        """뉴스 감성 분석"""
        positive_keywords = ['상승', '호재', '상향', '수주', '흑자', '개선']
        negative_keywords = ['하락', '악재', '하향', '손절', '적자', '악화']

        positive_count = 0
        negative_count = 0

        for news in news_list:
            title = news.get('title', '').lower()
            positive_count += sum(1 for kw in positive_keywords if kw in title)
            negative_count += sum(1 for kw in negative_keywords if kw in title)

        if positive_count > negative_count:
            return 'bullish'
        elif negative_count > positive_count:
            return 'bearish'
        else:
            return 'neutral'

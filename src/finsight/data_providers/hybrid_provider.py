import os
from finsight.data_providers.base import DataProvider
from finsight.data_providers.mock_provider import MockDataProvider
from finsight.data_providers.dart_provider import DartDataProvider
from finsight.data_providers.naver_provider import NaverDataProvider
from finsight.data_providers.ecos_provider import EcosDataProvider
from finsight.data_providers.fred_provider import FredDataProvider
from finsight.models import RawDataBundle, UserRequest


class HybridDataProvider(DataProvider):
    """Mock, DART, Naver, ECOS, FRED 등 여러 소스에서 데이터를 수집하는 하이브리드 제공자"""

    def __init__(self, *_, **__):
        self.mode = 'hybrid'  # Hybrid 모드로 고정
        self.mock_provider = MockDataProvider()
        self.dart_provider = DartDataProvider()
        self.naver_provider = NaverDataProvider()
        self.ecos_provider = EcosDataProvider()
        self.fred_provider = FredDataProvider()

    def fetch_data(self, request: UserRequest) -> RawDataBundle:
        """여러 데이터 소스를 결합하여 데이터 조회"""

        if self.mode == 'mock':
            return self.mock_provider.fetch_data(request)

        elif self.mode == 'hybrid':
            # Mock 기본 데이터 + 실제 API
            base_data = self.mock_provider.fetch_data(request)

            # DART 공시 추가
            dart_data = self.dart_provider.fetch_data(request)
            base_data.disclosure_data.update(dart_data.disclosure_data)

            # Naver 뉴스 추가
            naver_data = self.naver_provider.fetch_data(request)
            base_data.news_data.update(naver_data.news_data)

            # ECOS 거시경제 추가
            ecos_data = self.ecos_provider.fetch_data(request)
            if ecos_data.pattern_data:
                base_data.pattern_data.update(ecos_data.pattern_data)

            # FRED 미국경제 추가
            fred_data = self.fred_provider.fetch_data(request)
            if fred_data.pattern_data:
                base_data.pattern_data.update(fred_data.pattern_data)

            # 데이터 품질 업데이트
            base_data.data_quality = {
                'source': 'hybrid (mock + dart + naver + ecos + fred)',
                'timestamp': 'latest',
                'completeness': 0.85
            }

            return base_data

        else:
            # live mode - 실제 모든 API 사용
            dart_data = self.dart_provider.fetch_data(request)
            naver_data = self.naver_provider.fetch_data(request)
            ecos_data = self.ecos_provider.fetch_data(request)
            fred_data = self.fred_provider.fetch_data(request)

            # 패턴 데이터 병합
            pattern_data = {}
            if ecos_data.pattern_data:
                pattern_data.update(ecos_data.pattern_data)
            if fred_data.pattern_data:
                pattern_data.update(fred_data.pattern_data)

            combined_data = RawDataBundle(
                price_data=dart_data.price_data or {},
                flow_data=dart_data.flow_data or {},
                technical_data=dart_data.technical_data or {},
                disclosure_data=dart_data.disclosure_data or {},
                news_data=naver_data.news_data or {},
                pattern_data=pattern_data if pattern_data else None,
                data_quality={
                    'source': 'live (dart + naver + ecos + fred)',
                    'timestamp': 'latest',
                    'completeness': 0.65
                }
            )

            return combined_data

import json
import os
from pathlib import Path
from finsight.data_providers.base import DataProvider
from finsight.models import RawDataBundle, UserRequest


class MockDataProvider(DataProvider):
    def __init__(self):
        base_dir = Path(__file__).parent.parent.parent.parent
        self.mock_data_path = base_dir / "data" / "mock" / "samsung_sample.json"

    def fetch_data(self, request: UserRequest) -> RawDataBundle:
        with open(self.mock_data_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        return RawDataBundle(
            price_data=data['price_data'],
            flow_data=data['flow_data'],
            technical_data=data['technical_data'],
            disclosure_data=data['disclosure_data'],
            news_data=data['news_data'],
            pattern_data=data.get('pattern_data'),
            data_quality={
                'source': 'mock',
                'timestamp': '2026-06-30T00:00:00Z',
                'completeness': 1.0
            }
        )

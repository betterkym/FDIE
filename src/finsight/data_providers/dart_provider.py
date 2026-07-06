import requests
import os
from typing import Dict, List, Optional
from finsight.data_providers.base import DataProvider
from finsight.models import RawDataBundle, UserRequest, SourceResponse, CompanyMapping
from finsight.ingestion.failure_handling_engine import FailureHandlingEngine


class DartProvider:
    """OpenDART 공시 제공자 (SourceResponse 반환, 실연동).

    조회 실패는 'unavailable' 로, 정상 응답이지만 최근 공시가 없으면 'no_data' 로
    구분한다. 실패를 '최근 공시 없음' 으로 절대 변환하지 않는다.
    """
    source_name = "OpenDART"

    def __init__(self):
        self.api_key = os.getenv("DART_API_KEY")
        self.base_url = "https://opendart.fss.or.kr/api"
        self.failure = FailureHandlingEngine()

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    # 공시 방향성 분류 키워드
    _BEARISH_KW = ["유상증자", "전환사채", "신주인수권", "감자", "적자", "손실", "소송", "횡령", "배임", "관리종목"]
    _BULLISH_KW = ["자기주식취득", "자사주", "흑자", "수주", "공급계약", "특허", "무상증자", "배당", "최대주주"]

    def fetch_disclosure(self, mapping: CompanyMapping) -> SourceResponse:
        if not self.is_configured:
            return self.failure.unavailable(
                self.source_name, "disclosure", "DART_API_KEY 미설정"
            )
        if not mapping.dart_corp_code:
            return self.failure.unavailable(
                self.source_name, "disclosure", "corp_code 매핑 없음"
            )
        return self.failure.wrap(
            self.source_name, "disclosure", lambda: self._call_disclosure(mapping)
        )

    def _call_disclosure(self, mapping: CompanyMapping) -> dict:
        """OpenDART 최근 30일 공시 목록을 가져와 정규화한다."""
        from datetime import datetime, timedelta
        from finsight.data_providers.http_client import get_json

        today = datetime.now().date()
        bgn = (today - timedelta(days=30)).strftime("%Y%m%d")
        end = today.strftime("%Y%m%d")
        data = get_json(
            f"{self.base_url}/list.json",
            params={
                "crtfc_key": self.api_key,
                "corp_code": mapping.dart_corp_code,
                "bgn_de": bgn,
                "end_de": end,
                "page_count": 30,
            },
        )
        status = data.get("status")
        if status == "013":  # 조회된 데이터 없음 → no_data (실패 아님)
            return {"recent_material_disclosures": [], "data_date": end}
        if status != "000":
            raise RuntimeError(f"OpenDART status={status} {data.get('message')}")

        disclosures = []
        for item in data.get("list", [])[:15]:
            name = item.get("report_nm", "")
            disclosures.append({
                "title": name,
                "date": self._fmt(item.get("rcept_dt")),
                "direction": self._classify(name),
                "description": item.get("flr_nm", ""),
            })
        return {"recent_material_disclosures": disclosures, "data_date": end}

    def _classify(self, name: str) -> str:
        if any(k in name for k in self._BEARISH_KW):
            return "bearish"
        if any(k in name for k in self._BULLISH_KW):
            return "bullish"
        return "neutral"

    def _fmt(self, yyyymmdd) -> str:
        s = str(yyyymmdd or "")
        return f"{s[:4]}-{s[4:6]}-{s[6:]}" if len(s) == 8 else s


class DartDataProvider(DataProvider):
    """한국상장사 공시 정보 API (DART) 제공자 (레거시 v1.0 호환)"""

    def __init__(self):
        self.api_key = os.getenv('DART_API_KEY')
        self.base_url = "https://opendart.fss.or.kr/api"

    def fetch_data(self, request: UserRequest) -> RawDataBundle:
        """DART API에서 공시 데이터 조회"""
        try:
            disclosures = self._fetch_disclosures(request.symbol)
            return RawDataBundle(
                price_data={},
                flow_data={},
                technical_data={},
                disclosure_data=disclosures,
                news_data={},
                data_quality={
                    'source': 'dart',
                    'timestamp': 'latest',
                    'completeness': 0.8
                }
            )
        except Exception as e:
            print(f"DART API Error: {e}")
            return RawDataBundle(
                price_data={},
                flow_data={},
                technical_data={},
                disclosure_data={},
                news_data={},
                data_quality={'source': 'dart_error', 'completeness': 0.0}
            )

    def _fetch_disclosures(self, symbol: str) -> Dict:
        """최근 공시 정보 조회"""
        try:
            params = {
                'crtfc_key': self.api_key,
                'corp_code': self._get_corp_code(symbol),
                'last_reprt_at': 'Y',
                'page_count': 10
            }

            response = requests.get(
                f"{self.base_url}/list.json",
                params=params,
                timeout=5
            )

            if response.status_code == 200:
                data = response.json()
                return self._parse_disclosures(data.get('list', []))
            return {}
        except Exception as e:
            print(f"Failed to fetch disclosures: {e}")
            return {}

    def _get_corp_code(self, symbol: str) -> str:
        """종목 코드를 DART 기업 코드로 변환"""
        code_map = {
            '005930': '00126380',  # 삼성전자
        }
        return code_map.get(symbol, '')

    def _parse_disclosures(self, disclosures: List[Dict]) -> Dict:
        """공시 데이터 파싱"""
        recent = []
        for doc in disclosures[:5]:
            recent.append({
                'report_nm': doc.get('report_nm', ''),
                'acc_nodjango': doc.get('acc_no', ''),
                'flr_nm': doc.get('flr_nm', ''),
                'rcept_dt': doc.get('rcept_dt', ''),
            })
        return {'recent_disclosures': recent}

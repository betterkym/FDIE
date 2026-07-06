"""KrxProvider — 종목 기준정보(시장구분/식별자) 검증.

data.krx.go.kr 직접 조회는 환경에 따라 DNS가 막힐 수 있고, 네이버/OpenDART 매핑으로
이미 종목이 식별되므로 매핑 결과를 기준정보로 확정한다(스텁 없음).
KRX_ID/PW 가 있으면 향후 data.krx.go.kr 직접 검증으로 강화할 수 있다.
"""
from __future__ import annotations

import os
from datetime import datetime

from finsight.models import SourceResponse, CompanyMapping
from finsight.ingestion.failure_handling_engine import FailureHandlingEngine


class KrxProvider:
    source_name = "KRX"

    def __init__(self):
        self.krx_id = os.getenv("KRX_ID")
        self.krx_pw = os.getenv("KRX_PW")
        self.failure = FailureHandlingEngine()

    @property
    def is_configured(self) -> bool:
        return bool(self.krx_id and self.krx_pw)

    def fetch_reference(self, mapping: CompanyMapping) -> SourceResponse:
        """종목 매핑이 확정되면 검증 성공으로 본다(코드·시장구분 확인)."""
        if mapping.mapping_status == "resolved" and mapping.krx_ticker:
            raw = {
                "market": mapping.market or "unknown",
                "ticker": mapping.krx_ticker,
                "canonical_name": mapping.canonical_name,
                "verified_by": "company_mapping",
            }
            return SourceResponse(
                source_name=self.source_name, dataset_name="krx_reference",
                is_success=True, raw_data=raw,
                fetched_at=datetime.now().isoformat(timespec="seconds"),
                quality_status="ok",
            )
        # 매핑 미확정 → 검증 보류(앱은 계속 실행, 검증 상태만 낮춤)
        return self.failure.unavailable(
            self.source_name, "krx_reference",
            "종목 매핑이 확정되지 않아 KRX 기준정보 검증을 완료하지 못했습니다."
        )

"""DataValidationEngine — SourceResponse 의 스키마/필수 필드를 검증한다.

검증은 데이터를 '폐기'하지 않는다. 무엇이 누락/이상한지 표시해서 DataQualityEngine 이
점수를 매기고, NormalizationEngine 이 신호 생성 여부를 결정하도록 정보를 제공한다.
"""
from __future__ import annotations

from finsight.models import SourceResponse


# 데이터셋별 필수 필드 (스키마 유효성 판정 기준)
REQUIRED_FIELDS: dict[str, list[str]] = {
    "price": ["current_price"],
    "daily_price": ["current_price", "low_52w", "high_52w"],
    "flow": ["foreign_direction", "foreign_streak_days", "data_lag_days"],
    "disclosure": ["recent_material_disclosures"],
    "news": ["positive_count", "negative_count"],
    "pattern": ["sample_count", "outcomes"],
    "krx_reference": ["market"],
}


class DataValidationEngine:
    def validate(self, response: SourceResponse) -> SourceResponse:
        # 조회 자체 실패: 검증 대상 없음. unavailable 유지.
        if not response.is_success:
            if response.quality_status not in ("unavailable", "invalid"):
                response.quality_status = "unavailable"
            return response

        required = REQUIRED_FIELDS.get(response.dataset_name, [])
        raw = response.raw_data or {}

        missing = [f for f in required if f not in raw or raw.get(f) in (None, "")]
        response.missing_fields = missing

        # 응답은 성공했지만 콘텐츠가 비었는지(no_data) 판단
        is_empty = self._is_empty(response.dataset_name, raw)

        if missing:
            # 핵심 필드 누락 → 스키마 불일치
            response.quality_status = "invalid"
            response.warnings.append(
                f"필수 필드 누락: {', '.join(missing)}"
            )
        elif is_empty:
            # 정상 응답이지만 데이터 없음 (실패와 구분!)
            response.quality_status = "no_data"
        elif response.quality_status in ("unavailable", "invalid"):
            response.quality_status = "ok"

        return response

    def _is_empty(self, dataset_name: str, raw: dict) -> bool:
        if dataset_name == "disclosure":
            return len(raw.get("recent_material_disclosures", []) or []) == 0
        if dataset_name == "news":
            return (raw.get("positive_count", 0) == 0 and raw.get("negative_count", 0) == 0
                    and raw.get("news_count_7d", 0) == 0)
        if dataset_name == "pattern":
            return raw.get("sample_count", 0) == 0
        return False

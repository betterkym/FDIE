"""DataQualityEngine — 검증된 SourceResponse 를 데이터셋 품질 점수로 변환한다.

핵심 안전 규칙:
- unavailable(조회 실패) → is_available=False, quality_score=0 → 신호 생성 금지
- no_data(정상·데이터 없음) → is_available=True, 별도 상태 유지 → '없음'은 사실로 허용
이 둘을 절대 동일하게 취급하지 않는다.
"""
from __future__ import annotations

from datetime import datetime

from finsight.models import SourceResponse, DataQuality


# 소스별 기본 신뢰도 (Signal Taxonomy reliability 기준과 정렬)
SOURCE_RELIABILITY: dict[str, float] = {
    "KIS": 80.0,
    "KRX": 80.0,
    "DART": 90.0,
    "OpenDART": 90.0,
    "News": 45.0,
    "NaverNews": 45.0,
    "Mock": 70.0,
}


class DataQualityEngine:
    def assess(
        self,
        response: SourceResponse,
        analysis_date: str | None = None,
        cross_source_consistency: float = 100.0,
    ) -> DataQuality:
        source_reliability = SOURCE_RELIABILITY.get(response.source_name, 50.0)

        # --- 조회 실패: 신호 생성 불가 ---
        if not response.is_success or response.quality_status == "unavailable":
            return DataQuality(
                source=response.source_name,
                dataset=response.dataset_name,
                is_available=False,
                quality_status="unavailable",
                quality_score=0.0,
                completeness_score=0.0,
                freshness_score=0.0,
                schema_validity_score=0.0,
                cross_source_consistency_score=0.0,
                source_reliability_score=source_reliability,
                data_date=response.data_date,
                fetched_at=response.fetched_at,
                missing_fields=response.missing_fields,
                warnings=response.warnings,
                error=response.error or "데이터 조회 실패",
            )

        # --- 스키마 불일치: 사용 불가 처리 ---
        if response.quality_status == "invalid":
            return DataQuality(
                source=response.source_name,
                dataset=response.dataset_name,
                is_available=False,
                quality_status="invalid",
                quality_score=0.0,
                completeness_score=self._completeness(response),
                freshness_score=0.0,
                schema_validity_score=0.0,
                cross_source_consistency_score=cross_source_consistency,
                source_reliability_score=source_reliability,
                data_date=response.data_date,
                fetched_at=response.fetched_at,
                missing_fields=response.missing_fields,
                warnings=response.warnings + ["스키마 검증 실패로 신호 생성에서 제외됩니다."],
                error=response.error,
            )

        completeness = self._completeness(response)
        freshness = self._freshness(response, analysis_date)
        schema_validity = 100.0
        lag = self._lag_days(response, analysis_date)

        # --- no_data: 정상 응답, 데이터 없음 (실패와 구분) ---
        if response.quality_status == "no_data":
            # 빈 결과 자체는 신뢰할 수 있는 사실. 단 freshness 만 적용.
            quality_score = round(0.5 * source_reliability + 0.5 * freshness, 1)
            return DataQuality(
                source=response.source_name,
                dataset=response.dataset_name,
                is_available=True,
                quality_status="no_data",
                quality_score=quality_score,
                completeness_score=100.0,
                freshness_score=freshness,
                schema_validity_score=schema_validity,
                cross_source_consistency_score=cross_source_consistency,
                source_reliability_score=source_reliability,
                data_date=response.data_date,
                fetched_at=response.fetched_at,
                missing_fields=[],
                warnings=response.warnings,
                error=None,
            )

        # --- ok / stale ---
        status = "stale" if (lag is not None and lag >= 3) else "ok"
        if status == "stale" and "후행" not in " ".join(response.warnings):
            response.warnings.append(
                f"데이터 기준일이 분석일 대비 {lag}거래일 후행되어 있습니다."
            )

        quality_score = round(
            0.30 * completeness
            + 0.25 * freshness
            + 0.20 * schema_validity
            + 0.10 * cross_source_consistency
            + 0.15 * source_reliability,
            1,
        )
        if response.source_name == "Mock":
            quality_score = min(quality_score, 65.0)
            status = "partial"
            if "샘플 보완 데이터이므로 실시간 원천보다 낮은 품질로 표시합니다." not in response.warnings:
                response.warnings.append("샘플 보완 데이터이므로 실시간 원천보다 낮은 품질로 표시합니다.")

        return DataQuality(
            source=response.source_name,
            dataset=response.dataset_name,
            is_available=True,
            quality_status=status,
            quality_score=quality_score,
            completeness_score=completeness,
            freshness_score=freshness,
            schema_validity_score=schema_validity,
            cross_source_consistency_score=cross_source_consistency,
            source_reliability_score=source_reliability,
            data_date=response.data_date,
            fetched_at=response.fetched_at,
            missing_fields=response.missing_fields,
            warnings=response.warnings,
            error=None,
        )

    def _completeness(self, response: SourceResponse) -> float:
        raw = response.raw_data or {}
        if not raw:
            return 0.0
        total = len(raw)
        if total == 0:
            return 0.0
        missing = len(response.missing_fields)
        return round(max(0.0, (total - missing) / total) * 100, 1)

    def _lag_days(self, response: SourceResponse, analysis_date: str | None) -> int | None:
        if not response.data_date or not analysis_date:
            return None
        try:
            d1 = datetime.fromisoformat(response.data_date).date()
            d2 = datetime.fromisoformat(analysis_date).date()
            return max(0, (d2 - d1).days)
        except ValueError:
            return None

    def _freshness(self, response: SourceResponse, analysis_date: str | None) -> float:
        lag = self._lag_days(response, analysis_date)
        if lag is None:
            return 60.0
        if lag <= 1:
            return 100.0
        if lag <= 2:
            return 80.0
        if lag <= 5:
            return 60.0
        if lag <= 10:
            return 40.0
        if lag <= 20:
            return 20.0
        return 10.0

    def global_quality(self, qualities: list[DataQuality]) -> tuple[float, str, list[str]]:
        available = [q for q in qualities if q.is_available]
        warnings: list[str] = []
        for q in qualities:
            if not q.is_available:
                warnings.append(f"{q.dataset}({q.source}) 데이터를 확인하지 못했습니다.")
        if not available:
            return 0.0, "unavailable", warnings
        score = round(sum(q.quality_score for q in available) / len(available), 1)
        if score >= 70:
            status = "ok"
        elif score >= 40:
            status = "partial"
        else:
            status = "degraded"
        return score, status, warnings

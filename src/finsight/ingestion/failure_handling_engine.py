"""FailureHandlingEngine — 소스 조회 실패/예외를 안전한 SourceResponse 로 변환한다.

절대 규칙: 실패를 빈 정상 데이터로 둔갑시키지 않는다. 실패는 항상
is_success=False, quality_status='unavailable' 로 표식되어 하류에서 '확인 불가'가 된다.
"""
from __future__ import annotations

from datetime import datetime

from finsight.models import SourceResponse


class FailureHandlingEngine:
    def wrap(self, source_name: str, dataset_name: str, fetch_fn) -> SourceResponse:
        """fetch_fn() 은 raw dict 를 반환하거나 예외를 던진다."""
        fetched_at = datetime.now().isoformat(timespec="seconds")
        try:
            raw = fetch_fn()
            if raw is None:
                return self.unavailable(
                    source_name, dataset_name, "응답이 비어 있음 (None)", fetched_at
                )
            return SourceResponse(
                source_name=source_name,
                dataset_name=dataset_name,
                is_success=True,
                raw_data=raw,
                fetched_at=fetched_at,
                data_date=raw.get("data_date") if isinstance(raw, dict) else None,
                quality_status="ok",
            )
        except Exception as exc:  # 네트워크/파싱/인증 등 모든 실패
            return self.unavailable(source_name, dataset_name, str(exc), fetched_at)

    def unavailable(
        self, source_name: str, dataset_name: str, error: str, fetched_at: str | None = None
    ) -> SourceResponse:
        return SourceResponse(
            source_name=source_name,
            dataset_name=dataset_name,
            is_success=False,
            raw_data=None,
            fetched_at=fetched_at or datetime.now().isoformat(timespec="seconds"),
            quality_status="unavailable",
            warnings=[f"{source_name} {dataset_name} 조회 실패 — 신호를 생성하지 않습니다."],
            error=error,
        )

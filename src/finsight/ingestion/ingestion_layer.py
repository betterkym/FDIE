"""DataIngestionLayer — v1.1 데이터 수집/검증/품질 오케스트레이터.

Mock Mode 에서는 MockProvider 의 레거시 페이로드를 그대로 쓰되, 각 데이터셋을
SourceResponse → 검증 → DataQuality 로 감싸 dataset_quality 를 채운다.
실제 모드에서는 KIS/네이버/OpenDART 실데이터를 사용하며, 실패한 소스는
'확인 불가(unavailable)'로 표식되어 신호 생성에서 제외된다.
"""
from __future__ import annotations

import os
from datetime import datetime

from finsight.models import RawDataBundle, SourceResponse, UserRequest
from finsight.data_providers.mock_provider import MockDataProvider
from finsight.data_providers.kis_provider import KISProvider
from finsight.data_providers.krx_provider import KrxProvider
from finsight.data_providers.news_provider import NewsProvider
from finsight.data_providers.dart_provider import DartProvider
from finsight.ingestion.company_mapping_engine import CompanyMappingEngine
from finsight.ingestion.trading_calendar_engine import TradingCalendarEngine
from finsight.ingestion.data_validation_engine import DataValidationEngine
from finsight.ingestion.data_quality_engine import DataQualityEngine
from finsight.ingestion.failure_handling_engine import FailureHandlingEngine


# dataset 이름 → RawDataBundle 의 레거시 페이로드 필드
_DATASET_TO_FIELD = {
    "price": "price_data",
    "flow": "flow_data",
    "technical": "technical_data",
    "disclosure": "disclosure_data",
    "news": "news_data",
    "pattern": "pattern_data",
}


class DataIngestionLayer:
    def __init__(self):
        self.mode = "hybrid"  # 실제 데이터 우선, 실패 시 폴백
        self.mock = MockDataProvider()
        self.mapper = CompanyMappingEngine()
        self.calendar = TradingCalendarEngine()
        self.validator = DataValidationEngine()
        self.quality = DataQualityEngine()
        self.failure = FailureHandlingEngine()
        self.kis = KISProvider()
        self.krx = KrxProvider()
        self.news = NewsProvider()
        self.dart = DartProvider()

    def ingest(self, request: UserRequest) -> RawDataBundle:
        mapping = self.mapper.map(request.company_name or request.symbol, request.symbol)
        calendar = self.calendar.build()
        analysis_date = calendar.analysis_date

        # 폴백용 Mock 데이터
        base = self.mock.fetch_data(request)
        base.company_mapping = mapping
        base.calendar_context = calendar

        dataset_quality = {}

        # Mock 페이로드를 폴백 SourceResponse 로 감싸 품질 부여
        for dataset, field in _DATASET_TO_FIELD.items():
            payload = getattr(base, field, None)
            if dataset == "technical":
                continue
            resp = SourceResponse(
                source_name="Mock",
                dataset_name=dataset,
                is_success=payload is not None,
                raw_data=payload if isinstance(payload, dict) else None,
                fetched_at=datetime.now().isoformat(timespec="seconds"),
                data_date=base.flow_data.get("data_date", analysis_date) if dataset == "flow" else analysis_date,
                quality_status="ok" if payload else "unavailable",
            )
            resp = self.validator.validate(resp)
            dataset_quality[dataset] = self.quality.assess(resp, analysis_date)

        live_sources_used: list[str] = []
        fallback_sources_used: list[str] = []

        # KIS(설정 시) → 네이버/OpenDART → 샘플 보완 데이터 순으로 적용
        self._apply_real_data(
            base, mapping, analysis_date, dataset_quality,
            live_sources_used, fallback_sources_used,
            strict=False,
        )

        base.dataset_quality = dataset_quality
        gscore, gstatus, gwarn = self.quality.global_quality(list(dataset_quality.values()))
        base.global_quality_score = gscore
        base.global_quality_status = gstatus
        base.global_warnings = gwarn + list(mapping.warnings) + list(calendar.warnings)

        # 폴백 사용 여부를 source 문자열에 반영 (mock/fallback 감지에 사용)
        source = f"ingestion:{self.mode}"
        if fallback_sources_used:
            source += "+fallback"
        base.data_quality = {
            "source": source,
            "global_quality_score": gscore,
            "global_quality_status": gstatus,
            "live_sources_used": live_sources_used,
            "fallback_sources_used": fallback_sources_used,
        }
        return base

    def _apply_real_data(
        self, base, mapping, analysis_date, dataset_quality,
        live_sources_used: list, fallback_sources_used: list, strict: bool = False
    ) -> None:
        """실데이터 적용. 우선순위: KIS(설정 시) → 네이버/OpenDART → mock.

        strict=True(live): 실패 시 dataset 을 unavailable 로 표시(신호 제외).
        strict=False(hybrid/live_first_hybrid): 실패 시 mock 데이터 유지(fallback).
        """
        from datetime import datetime
        from finsight.data_providers import live_market as lm

        symbol = mapping.kis_ticker or mapping.krx_ticker or (mapping.user_input or "")
        market = mapping.market
        now = datetime.now().isoformat(timespec="seconds")
        kis_on = self.kis.is_configured

        def _ok(dataset, source_name, raw, ddate):
            resp = SourceResponse(source_name=source_name, dataset_name=dataset,
                                  is_success=True, raw_data=raw, fetched_at=now,
                                  data_date=ddate, quality_status="ok")
            return resp

        def _fail(dataset, label):
            if strict:
                resp = self.failure.unavailable(label, dataset, "실시간 조회 실패")
                dataset_quality[dataset] = self.quality.assess(resp, analysis_date)
            else:
                fallback_sources_used.append(f"Mock {self._kor(dataset)}")

        # --- 가격 + 기술지표: KIS → 네이버 일봉 ---
        applied = False
        if kis_on:
            try:
                pd_, td_, ddate = self.kis.fetch_price_technical(mapping)
                base.price_data, base.technical_data = pd_, td_
                resp = _ok("price", "KIS", pd_, ddate); base.price_response = resp
                dataset_quality["price"] = self.quality.assess(self.validator.validate(resp), analysis_date)
                live_sources_used.append("KIS 시세(현재가·이동평균·RSI)")
                applied = True
            except Exception:
                pass
        if not applied:
            try:
                pd_, td_, ddate = lm.fetch_price_technical(symbol, market)
                base.price_data, base.technical_data = pd_, td_
                resp = _ok("price", "NaverFinance", pd_, ddate); base.price_response = resp
                dataset_quality["price"] = self.quality.assess(self.validator.validate(resp), analysis_date)
                live_sources_used.append("네이버 일봉(가격·이동평균·RSI)")
                applied = True
            except Exception:
                _fail("price", "가격")

        # --- 수급: KIS → 네이버 투자자별 ---
        applied = False
        if kis_on:
            try:
                fd_, fdate = self.kis.fetch_flow(mapping)
                base.flow_data = fd_
                resp = _ok("flow", "KIS", fd_, fdate); base.flow_response = resp
                dataset_quality["flow"] = self.quality.assess(self.validator.validate(resp), analysis_date)
                live_sources_used.append("KIS 투자자별 수급")
                applied = True
            except Exception:
                pass
        if not applied:
            try:
                fd_, fdate = lm.fetch_flow(symbol)
                base.flow_data = fd_
                resp = _ok("flow", "NaverFinance", fd_, fdate); base.flow_response = resp
                dataset_quality["flow"] = self.quality.assess(self.validator.validate(resp), analysis_date)
                live_sources_used.append("네이버 투자자별 수급")
                applied = True
            except Exception:
                _fail("flow", "수급")

        # --- 호가창(KIS 전용, 설정 시) — 향후 확장 신호용으로 보관 ---
        if kis_on:
            try:
                ob = self.kis.fetch_orderbook(mapping)
                base.price_data = {**(base.price_data or {}), "orderbook": ob}
            except Exception:
                pass

        # --- 공시: OpenDART ---
        disc_resp = self.dart.fetch_disclosure(mapping)
        if disc_resp.is_success and disc_resp.raw_data is not None:
            disc_data = dict(disc_resp.raw_data)
            try:
                ev = lm.fetch_upcoming_event(symbol)
                if ev:
                    disc_data["upcoming_event"] = ev
            except Exception:
                pass
            base.disclosure_data = disc_data
            base.disclosure_response = disc_resp
            dataset_quality["disclosure"] = self.quality.assess(
                self.validator.validate(disc_resp), analysis_date)
            live_sources_used.append("OpenDART 공시")
        else:
            if strict:
                dataset_quality["disclosure"] = self.quality.assess(disc_resp, analysis_date)
            else:
                fallback_sources_used.append("Mock 공시 (OpenDART 조회 실패)")

        # --- 뉴스: 네이버 뉴스 ---
        news_resp = self.news.fetch_news(mapping)
        if news_resp.is_success and news_resp.raw_data is not None:
            base.news_data = news_resp.raw_data
            base.news_response = news_resp
            dataset_quality["news"] = self.quality.assess(
                self.validator.validate(news_resp), analysis_date)
            live_sources_used.append("네이버 뉴스")
        else:
            if strict:
                dataset_quality["news"] = self.quality.assess(news_resp, analysis_date)
            else:
                fallback_sources_used.append("Mock 뉴스 (조회 실패)")

        # KRX 종목 검증 — 매핑 기반 확정
        krx_resp = self.krx.fetch_reference(mapping)
        base.krx_reference_response = krx_resp
        if krx_resp.is_success:
            live_sources_used.append("KRX 종목 검증")

        # --- 과거 패턴 분포: 종목 자신의 2년 일봉에서 실측 ---
        try:
            from finsight.data_providers import pattern_db as pdb
            rows = lm.fetch_daily_rows(symbol, 760)
            real_pattern = pdb.build_pattern_distribution(rows)
            if real_pattern and real_pattern.get("sample_count", 0) > 0:
                base.pattern_data = real_pattern
                resp = _ok("pattern", "NaverFinance", real_pattern,
                           real_pattern.get("data_date", analysis_date))
                base.pattern_response = resp
                dataset_quality["pattern"] = self.quality.assess(
                    self.validator.validate(resp), analysis_date)
                live_sources_used.append("과거 패턴(종목 2년 실측)")
            else:
                fallback_sources_used.append("Mock 패턴 DB(표본 부족)")
        except Exception:
            fallback_sources_used.append("Mock 패턴 DB(조회 실패)")

    def _kor(self, dataset: str) -> str:
        return {
            "price": "가격", "flow": "수급", "disclosure": "공시",
            "news": "뉴스", "pattern": "패턴 DB",
        }.get(dataset, dataset)

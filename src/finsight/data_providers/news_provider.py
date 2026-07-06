"""NewsProvider — 뉴스 제목/발행일 기반 신호 (Naver 검색 API 실연동).

본문 NLP 는 하지 않는다. 제목 키워드 + 발행일만 사용한다(reliability 낮음).
조회 실패 시 'unavailable' 을 반환하며 절대 '뉴스 중립'으로 두지 않는다.
"""
from __future__ import annotations

import os
import re

from finsight.models import SourceResponse, CompanyMapping
from finsight.ingestion.failure_handling_engine import FailureHandlingEngine

POSITIVE_KEYWORDS = ["수주", "흑자전환", "자사주", "실적 개선", "목표가 상향", "증설", "계약", "승인"]
NEGATIVE_KEYWORDS = ["실적 쇼크", "적자", "하향", "소송", "유상증자", "전환사채", "급락", "리콜", "제재"]


class NewsProvider:
    source_name = "News"

    def __init__(self):
        self.client_id = os.getenv("NAVER_CLIENT_ID")
        self.client_secret = os.getenv("NAVER_CLIENT_SECRET")
        self.failure = FailureHandlingEngine()

    @property
    def is_configured(self) -> bool:
        return bool(self.client_id and self.client_secret)

    def fetch_news(self, mapping: CompanyMapping) -> SourceResponse:
        if not self.is_configured:
            return self.failure.unavailable(
                self.source_name, "news", "NAVER_CLIENT_ID/SECRET 미설정"
            )
        query = mapping.canonical_name or mapping.user_input
        return self.failure.wrap(self.source_name, "news", lambda: self._call_news(query))

    def _call_news(self, query: str) -> dict:
        """Naver 뉴스 검색 → 제목/발행일 기반 타이밍 신호로 정규화."""
        import re
        from datetime import datetime, timezone
        from email.utils import parsedate_to_datetime
        from finsight.data_providers.http_client import get_json

        data = get_json(
            "https://openapi.naver.com/v1/search/news.json",
            params={"query": query, "display": 30, "sort": "date"},
            headers={
                "X-Naver-Client-Id": self.client_id,
                "X-Naver-Client-Secret": self.client_secret,
            },
        )
        items = data.get("items", [])
        if not items:
            return {"news_count_7d": 0, "positive_count": 0, "negative_count": 0,
                    "main_news_title": "", "main_news_days_ago": None,
                    "price_reacted_after_news": False}

        now = datetime.now(timezone.utc)
        tag = re.compile(r"<[^>]+>")
        pos = neg = count_7d = 0
        main_title, main_days = "", None
        for it in items:
            title = tag.sub("", it.get("title", ""))
            try:
                pub = parsedate_to_datetime(it.get("pubDate", ""))
                days = (now - pub).days
            except Exception:
                days = None
            if days is not None and days <= 7:
                count_7d += 1
                pos += sum(1 for k in POSITIVE_KEYWORDS if k in title)
                neg += sum(1 for k in NEGATIVE_KEYWORDS if k in title)
            if main_days is None and days is not None:
                main_title, main_days = title, days

        return {
            "news_count_7d": count_7d,
            "positive_count": pos,
            "negative_count": neg,
            "main_news_title": main_title,
            "main_news_days_ago": main_days if main_days is not None else 0,
            # 주요 뉴스가 2일 이상 지났으면 가격에 반영됐을 가능성으로 본다
            "price_reacted_after_news": bool(main_days is not None and main_days >= 2),
        }

    @staticmethod
    def classify_titles(titles: list[str]) -> dict:
        """제목 리스트 → 긍정/부정 카운트 (제목+발행일 기준 해석용 헬퍼)."""
        pos = sum(1 for t in titles if any(k in t for k in POSITIVE_KEYWORDS))
        neg = sum(1 for t in titles if any(k in t for k in NEGATIVE_KEYWORDS))
        return {"positive_count": pos, "negative_count": neg, "news_count_7d": len(titles)}

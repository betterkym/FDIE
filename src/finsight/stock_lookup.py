from __future__ import annotations

from dataclasses import dataclass
from difflib import get_close_matches
import re


@dataclass(frozen=True)
class StockMatch:
    symbol: str
    company_name: str
    matched_by: str
    confidence: float


KR_STOCKS: dict[str, str] = {
    "삼성전자": "005930",
    "삼성전자우": "005935",
    "SK하이닉스": "000660",
    "LG에너지솔루션": "373220",
    "삼성바이오로직스": "207940",
    "현대차": "005380",
    "기아": "000270",
    "셀트리온": "068270",
    "NAVER": "035420",
    "네이버": "035420",
    "카카오": "035720",
    "POSCO홀딩스": "005490",
    "포스코홀딩스": "005490",
    "KB금융": "105560",
    "신한지주": "055550",
    "하나금융지주": "086790",
    "삼성물산": "028260",
    "LG화학": "051910",
    "현대모비스": "012330",
    "삼성SDI": "006400",
    "삼성전기": "009150",
    "LG전자": "066570",
    "SK이노베이션": "096770",
    "SK텔레콤": "017670",
    "KT&G": "033780",
    "한국전력": "015760",
    "한화에어로스페이스": "012450",
    "두산에너빌리티": "034020",
    "HD현대중공업": "329180",
    "현대글로비스": "086280",
    "LG": "003550",
    "SK": "034730",
    "삼성생명": "032830",
    "삼성화재": "000810",
    "대한항공": "003490",
    "아모레퍼시픽": "090430",
    "크래프톤": "259960",
    "엔씨소프트": "036570",
    "하이브": "352820",
    "에코프로": "086520",
    "에코프로비엠": "247540",
    "엘앤에프": "066970",
    "카카오뱅크": "323410",
    "카카오페이": "377300",
}


def normalize_company_name(value: str | None) -> str:
    text = (value or "").strip()
    return re.sub(r"\s+", "", text)


def resolve_stock(query: str | None, fallback_symbol: str | None = None) -> StockMatch | None:
    normalized = normalize_company_name(query)
    if not normalized:
        return None

    if re.fullmatch(r"\d{6}", normalized):
        company_name = company_name_for_symbol(normalized) or normalized
        return StockMatch(
            symbol=normalized,
            company_name=company_name,
            matched_by="symbol",
            confidence=1.0,
        )

    exact_map = {normalize_company_name(name): (name, symbol) for name, symbol in KR_STOCKS.items()}
    if normalized in exact_map:
        company_name, symbol = exact_map[normalized]
        return StockMatch(symbol=symbol, company_name=company_name, matched_by="exact", confidence=1.0)

    names = list(exact_map.keys())
    matches = get_close_matches(normalized, names, n=1, cutoff=0.62)
    if matches:
        company_name, symbol = exact_map[matches[0]]
        return StockMatch(symbol=symbol, company_name=company_name, matched_by="fuzzy", confidence=0.76)

    if fallback_symbol and re.fullmatch(r"\d{6}", fallback_symbol.strip()):
        return StockMatch(
            symbol=fallback_symbol.strip(),
            company_name=query.strip(),
            matched_by="manual",
            confidence=0.65,
        )

    return None


def company_name_for_symbol(symbol: str) -> str | None:
    for company_name, code in KR_STOCKS.items():
        if code == symbol:
            return company_name
    return None


def stock_options() -> list[str]:
    return sorted(KR_STOCKS.keys())

"""CompanyMappingEngine — 사용자 입력을 각 소스 식별자로 정규화한다.

stock_lookup 의 한국 상장사 사전을 재사용한다. DART corp_code 는 v1.1 에서
일부 종목만 매핑하며, 나머지는 미해결(warnings)로 표시한다.
"""
from __future__ import annotations

import json
from pathlib import Path

from finsight.models import CompanyMapping
from finsight.stock_lookup import resolve_stock, company_name_for_symbol


def _load_corp_codes() -> dict[str, str]:
    """OpenDART 전체 기업코드에서 추출한 종목코드→corp_code 매핑을 로드한다."""
    path = Path(__file__).parent.parent.parent.parent / "data" / "dart_corp_codes.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        # 파일이 없으면 핵심 종목만 최소 보장
        return {
            "005930": "00126380",  # 삼성전자
            "000660": "00164779",  # SK하이닉스
            "035420": "01515323",  # NAVER
        }


DART_CORP_CODES: dict[str, str] = _load_corp_codes()

# KOSDAQ 종목 코드 일부 (나머지는 KOSPI 로 가정하지 않고 unknown 처리)
KOSDAQ_TICKERS = {"068270", "247540", "086520", "066970", "036570", "035720"}


class CompanyMappingEngine:
    def map(self, user_input: str | None, fallback_symbol: str | None = None) -> CompanyMapping:
        warnings: list[str] = []
        match = resolve_stock(user_input, fallback_symbol)

        if not match:
            return CompanyMapping(
                user_input=user_input or "",
                mapping_status="unresolved",
                mapping_confidence=0.0,
                warnings=["회사명/종목코드를 식별하지 못했습니다. 6자리 종목코드를 직접 입력해 주세요."],
            )

        symbol = match.symbol
        corp_code = DART_CORP_CODES.get(symbol)
        if not corp_code:
            warnings.append("OpenDART corp_code 매핑이 없어 공시 데이터가 제한될 수 있습니다.")

        market = "unknown"
        if symbol in KOSDAQ_TICKERS:
            market = "KOSDAQ"
        elif company_name_for_symbol(symbol):
            market = "KOSPI"

        status = "resolved" if match.matched_by in ("symbol", "exact") else "ambiguous"
        if match.matched_by == "fuzzy":
            warnings.append("회사명을 유사 매칭으로 연결했습니다. 정확한지 확인해 주세요.")

        return CompanyMapping(
            user_input=user_input or "",
            canonical_name=match.company_name,
            market=market,
            kis_ticker=symbol,
            krx_ticker=symbol,
            dart_corp_code=corp_code,
            aliases=[match.company_name],
            mapping_status=status,
            mapping_confidence=match.confidence,
            warnings=warnings,
        )

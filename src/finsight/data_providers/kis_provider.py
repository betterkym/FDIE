"""KISProvider — 한국투자증권 OpenAPI 실연동 (v1.3).

KIS_APP_KEY / KIS_APP_SECRET 가 설정되면 즉시 동작한다(별도 코드 변경 불필요).
- 현재가/52주: inquiry-price (FHKST01010100)
- 일봉(MA/RSI용): inquiry-daily-itemchartprice (FHKST03010100)
- 투자자별 수급: inquiry-investor (FHKST01010900)
- 호가창(잔량): inquiry-asking-price (FHKST01010200)
- 분봉: inquiry-time-itemchartprice (FHKST03010200)

토큰은 발급 후 파일에 캐시한다(KIS 토큰 발급 1회/분 제한 회피).
실시간 모드 = 운영 도메인, 모의투자는 KIS_PAPER=1 로 전환.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path

from finsight.models import SourceResponse, CompanyMapping
from finsight.ingestion.failure_handling_engine import FailureHandlingEngine

try:
    import requests
    try:
        import certifi
        _VERIFY = certifi.where()
    except Exception:
        _VERIFY = True
except Exception:  # requests 없으면 비활성
    requests = None
    _VERIFY = True

_REAL_DOMAIN = "https://openapi.koreainvestment.com:9443"
_PAPER_DOMAIN = "https://openapivts.koreainvestment.com:29443"
_TOKEN_CACHE = Path(__file__).parent.parent.parent.parent / "data" / ".kis_token.json"


class KISProvider:
    source_name = "KIS"

    def __init__(self):
        self.app_key = os.getenv("KIS_APP_KEY")
        self.app_secret = os.getenv("KIS_APP_SECRET")
        self.paper = os.getenv("KIS_PAPER", "0") == "1"
        self.domain = _PAPER_DOMAIN if self.paper else _REAL_DOMAIN
        self.failure = FailureHandlingEngine()
        self._token = None
        self._token_exp = 0.0

    @property
    def is_configured(self) -> bool:
        return bool(self.app_key and self.app_secret and requests is not None)

    # ----------------- 토큰 -----------------

    def _access_token(self) -> str:
        # 1) 메모리 캐시
        if self._token and time.time() < self._token_exp - 60:
            return self._token
        # 2) 파일 캐시
        cached = self._read_token_cache()
        if cached:
            self._token, self._token_exp = cached
            return self._token
        # 3) 신규 발급
        resp = requests.post(
            f"{self.domain}/oauth2/tokenP",
            json={"grant_type": "client_credentials",
                  "appkey": self.app_key, "appsecret": self.app_secret},
            timeout=10, verify=_VERIFY,
        )
        resp.raise_for_status()
        data = resp.json()
        token = data["access_token"]
        # expires_in 초(보통 86400). 안전 마진 적용.
        exp = time.time() + int(data.get("expires_in", 86400))
        self._token, self._token_exp = token, exp
        self._write_token_cache(token, exp)
        return token

    def _read_token_cache(self):
        try:
            d = json.loads(_TOKEN_CACHE.read_text())
            if d.get("domain") == self.domain and time.time() < d["exp"] - 120:
                return d["token"], d["exp"]
        except Exception:
            pass
        return None

    def _write_token_cache(self, token: str, exp: float) -> None:
        try:
            _TOKEN_CACHE.write_text(json.dumps(
                {"token": token, "exp": exp, "domain": self.domain}))
        except Exception:
            pass

    def _headers(self, tr_id: str) -> dict:
        return {
            "authorization": f"Bearer {self._access_token()}",
            "appkey": self.app_key,
            "appsecret": self.app_secret,
            "tr_id": tr_id,
            "custtype": "P",
            "content-type": "application/json; charset=utf-8",
        }

    def _get(self, path: str, tr_id: str, params: dict) -> dict:
        r = requests.get(f"{self.domain}{path}", headers=self._headers(tr_id),
                         params=params, timeout=10, verify=_VERIFY)
        r.raise_for_status()
        data = r.json()
        if str(data.get("rt_cd", "0")) != "0":
            raise RuntimeError(f"KIS {tr_id} rt_cd={data.get('rt_cd')} {data.get('msg1')}")
        return data

    # ----------------- 가격 + 기술지표 -----------------

    def fetch_price_technical(self, mapping: CompanyMapping) -> tuple[dict, dict, str]:
        """현재가/52주 + 일봉 기반 MA·RSI 를 정규화 스키마로 반환."""
        code = mapping.kis_ticker or mapping.krx_ticker
        price = self._get(
            "/uapi/domestic-stock/v1/quotations/inquire-price",
            "FHKST01010100",
            {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code},
        )["output"]

        closes, last_date = self._daily_closes(code)
        current = _f(price.get("stck_prpr")) or (closes[-1] if closes else 0)
        recent = closes[-20:] if len(closes) >= 20 else closes

        price_data = {
            "current_price": round(current),
            "low_52w": round(_f(price.get("w52_lwpr")) or (min(closes) if closes else current)),
            "high_52w": round(_f(price.get("w52_hgpr")) or (max(closes) if closes else current)),
            "recent_support": round(min(recent)) if recent else round(current),
            "recent_resistance": round(max(recent)) if recent else round(current),
            "data_date": last_date,
        }
        technical_data = {
            "ma5": _sma(closes, 5), "ma20": _sma(closes, 20),
            "ma60": _sma(closes, 60), "rsi": _rsi(closes, 14),
        }
        return price_data, technical_data, last_date

    def _daily_closes(self, code: str) -> tuple[list[float], str]:
        end = datetime.now().strftime("%Y%m%d")
        start = (datetime.now() - timedelta(days=400)).strftime("%Y%m%d")
        data = self._get(
            "/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice",
            "FHKST03010100",
            {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code,
             "FID_INPUT_DATE_1": start, "FID_INPUT_DATE_2": end,
             "FID_PERIOD_DIV_CODE": "D", "FID_ORG_ADJ_PRC": "0"},
        )
        rows = data.get("output2", []) or []
        # KIS 는 최신이 앞쪽 → 과거순으로 뒤집는다
        rows = [r for r in rows if r.get("stck_clpr")]
        rows.reverse()
        closes = [_f(r["stck_clpr"]) for r in rows]
        last_date = _fmt(rows[-1]["stck_bsop_date"]) if rows else datetime.now().date().isoformat()
        return closes, last_date

    # ----------------- 투자자별 수급 -----------------

    def fetch_flow(self, mapping: CompanyMapping) -> tuple[dict, str]:
        code = mapping.kis_ticker or mapping.krx_ticker
        data = self._get(
            "/uapi/domestic-stock/v1/quotations/inquire-investor",
            "FHKST01010900",
            {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code},
        )
        rows = data.get("output", []) or []  # 최신이 앞쪽
        if not rows:
            raise RuntimeError("KIS 투자자별 응답 비어 있음")
        last_close = _f(rows[0].get("stck_clpr")) or 0
        ddate = _fmt(rows[0].get("stck_bsop_date"))

        foreign = _flow_side(rows, "frgn_ntby_qty", last_close)
        institution = _flow_side(rows, "orgn_ntby_qty", last_close)
        retail = _flow_side(rows, "prsn_ntby_qty", last_close)
        return {
            "foreign_direction": foreign["direction"],
            "foreign_streak_days": foreign["streak"],
            "foreign_cumulative_amount_krw": foreign["amount_krw"],
            "institution_direction": institution["direction"],
            "institution_streak_days": institution["streak"],
            "institution_cumulative_amount_krw": institution["amount_krw"],
            "retail_direction": retail["direction"],
            "retail_cumulative_amount_krw": retail["amount_krw"],
            "data_lag_days": 0,  # KIS 는 당일 제공
            "data_date": ddate,
        }, ddate

    # ----------------- 호가창 (v1.3 확장 신호용) -----------------

    def fetch_orderbook(self, mapping: CompanyMapping) -> dict:
        """매수/매도 호가 총잔량 → 잔량 비율(매수세 우위 여부)."""
        code = mapping.kis_ticker or mapping.krx_ticker
        out = self._get(
            "/uapi/domestic-stock/v1/quotations/inquire-asking-price-exp-ccn",
            "FHKST01010200",
            {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code},
        ).get("output1", {})
        total_bid = _f(out.get("total_bidp_rsqn"))   # 매수 총잔량
        total_ask = _f(out.get("total_askp_rsqn"))   # 매도 총잔량
        ratio = None
        if total_bid is not None and total_ask is not None and (total_bid + total_ask) > 0:
            ratio = round(total_bid / (total_bid + total_ask) * 100, 1)
        return {"total_bid_qty": total_bid, "total_ask_qty": total_ask,
                "bid_ratio_pct": ratio}

    # ----------------- SourceResponse 래퍼 -----------------

    def price_response(self, mapping: CompanyMapping) -> SourceResponse:
        if not self.is_configured:
            return self.failure.unavailable(self.source_name, "price", "KIS 키 미설정")
        return self.failure.wrap(self.source_name, "price",
                                 lambda: self.fetch_price_technical(mapping)[0])

    def flow_response(self, mapping: CompanyMapping) -> SourceResponse:
        if not self.is_configured:
            return self.failure.unavailable(self.source_name, "flow", "KIS 키 미설정")
        return self.failure.wrap(self.source_name, "flow",
                                 lambda: self.fetch_flow(mapping)[0])


# ----------------------- 공용 계산 헬퍼 -----------------------

def _f(v):
    if v is None:
        return None
    try:
        return float(str(v).replace(",", ""))
    except (ValueError, TypeError):
        return None


def _sma(values: list[float], window: int):
    if len(values) < window:
        return None
    return round(sum(values[-window:]) / window, 1)


def _rsi(values: list[float], period: int = 14):
    if len(values) < period + 1:
        return None
    gains = losses = 0.0
    for i in range(-period, 0):
        diff = values[i] - values[i - 1]
        gains += max(diff, 0.0)
        losses += max(-diff, 0.0)
    if losses == 0:
        return 100.0
    rs = (gains / period) / (losses / period)
    return round(100 - (100 / (1 + rs)), 1)


def _flow_side(rows: list, field: str, last_close: float) -> dict:
    qtys = [_f(r.get(field)) or 0 for r in rows]  # rows[0]=최신
    latest = qtys[0]
    direction = "buy" if latest > 0 else "sell" if latest < 0 else "neutral"
    streak = 0
    if direction != "neutral":
        sign = 1 if direction == "buy" else -1
        for q in qtys:
            if (q > 0 and sign > 0) or (q < 0 and sign < 0):
                streak += 1
            else:
                break
    cum = sum(qtys[:streak]) if streak else latest
    return {"direction": direction, "streak": streak,
            "amount_krw": int(abs(cum) * (last_close or 0))}


def _fmt(yyyymmdd) -> str:
    s = str(yyyymmdd or "")
    return f"{s[:4]}-{s[4:6]}-{s[6:]}" if len(s) == 8 else datetime.now().date().isoformat()

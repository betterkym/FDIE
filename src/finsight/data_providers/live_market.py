"""실데이터 시장 어댑터 — KIS/KRX 없이 가격·기술지표·수급을 가져온다.

- 가격/기술지표(MA·RSI·52주·지지/저항): Yahoo Finance 일봉(OHLCV)
- 수급(외국인/기관/개인 순매매 streak): Naver 모바일 trend API
- 현재가: Naver/ Yahoo

모든 함수는 정규화 엔진이 기대하는 dict 스키마로 매핑해 반환한다.
실패하면 예외를 던져 상위(FailureHandlingEngine)가 fallback 처리하게 한다.
"""
from __future__ import annotations

import ast
import json
from datetime import datetime, timedelta

from finsight.data_providers.http_client import get_json, get_text

# Naver 일봉(OHLCV) — 안정적, 무인증, rate-limit 없음
NAVER_SISE = ("https://api.finance.naver.com/siseJson.naver"
              "?symbol={code}&requestType=1&startTime={start}&endTime={end}&timeframe=day")
NAVER_TREND = "https://m.stock.naver.com/api/stock/{code}/trend"
NAVER_INTEGRATION = "https://m.stock.naver.com/api/stock/{code}/integration"


# ----------------------- 지표 계산 -----------------------

def _sma(values: list[float], window: int) -> float | None:
    if len(values) < window:
        return None
    return round(sum(values[-window:]) / window, 1)


def _rsi(values: list[float], period: int = 14) -> float | None:
    if len(values) < period + 1:
        return None
    gains, losses = [], []
    for i in range(-period, 0):
        diff = values[i] - values[i - 1]
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 1)


def _parse_qty(text) -> int:
    """'-2,627,167' -> -2627167"""
    if text is None:
        return 0
    s = str(text).replace(",", "").replace("+", "").strip()
    try:
        return int(s)
    except ValueError:
        try:
            return int(float(s))
        except ValueError:
            return 0


# ----------------------- 가격 / 기술지표 -----------------------

def _parse_sise(text: str) -> list[list]:
    """Naver siseJson 응답(파이썬 리터럴 유사 배열)을 파싱한다."""
    text = text.strip()
    try:
        return ast.literal_eval(text)
    except Exception:
        try:
            return json.loads(text.replace("'", '"'))
        except Exception:
            return []


def fetch_daily_rows(symbol: str, days: int = 760) -> list[list]:
    """과거 일봉 원본 행 리스트([날짜,시가,고가,저가,종가,거래량,외국인소진율])."""
    today = datetime.now().date()
    start = (today - timedelta(days=days)).strftime("%Y%m%d")
    end = today.strftime("%Y%m%d")
    rows = _parse_sise(get_text(NAVER_SISE.format(code=symbol, start=start, end=end)))
    if not rows or len(rows) < 2:
        raise RuntimeError("Naver 일봉 응답 비어 있음")
    return [r for r in rows[1:] if len(r) >= 6 and r[4]]  # 헤더 제외


def fetch_price_technical(symbol: str, market: str | None = None) -> tuple[dict, dict, str]:
    """Naver 일봉(OHLCV)으로 price_data, technical_data 를 만든다."""
    today = datetime.now().date()
    start = today.replace(year=today.year - 1).strftime("%Y%m%d")
    end = today.strftime("%Y%m%d")
    text = get_text(NAVER_SISE.format(code=symbol, start=start, end=end))
    rows = _parse_sise(text)
    if not rows or len(rows) < 2:
        raise RuntimeError("Naver 일봉 응답 비어 있음")

    # rows[0] = 헤더 ['날짜','시가','고가','저가','종가','거래량','외국인소진율']
    body = rows[1:]
    closes = [float(r[4]) for r in body if len(r) > 4 and r[4] not in (None, "")]
    if len(closes) < 60:
        raise RuntimeError(f"Naver 일봉 부족 ({len(closes)}일)")

    current = closes[-1]
    win = closes[-252:] if len(closes) >= 252 else closes
    recent = closes[-20:]

    data_date = _fmt_date(str(body[-1][0])) if body else today.isoformat()
    price_data = {
        "current_price": round(current),
        "low_52w": round(min(win)),
        "high_52w": round(max(win)),
        "recent_support": round(min(recent)),
        "recent_resistance": round(max(recent)),
        "data_date": data_date,
    }
    technical_data = {
        "ma5": _sma(closes, 5),
        "ma20": _sma(closes, 20),
        "ma60": _sma(closes, 60),
        "rsi": _rsi(closes, 14),
    }
    return price_data, technical_data, data_date


# ----------------------- 수급 (Naver trend) -----------------------

def fetch_flow(symbol: str) -> tuple[dict, str]:
    """Naver trend(투자자별 순매매)로 flow_data 를 만든다.

    trend 는 최신일이 [0] (역순). 연속 같은 방향(streak)을 계산한다.
    """
    rows = get_json(NAVER_TREND.format(code=symbol))
    if not isinstance(rows, list) or not rows:
        raise RuntimeError("Naver trend 응답 비어 있음")

    # 최신일 종가(수급 금액 환산용)
    last_close = _parse_qty(rows[0].get("closePrice")) or 0
    data_date = _fmt_date(rows[0].get("bizdate"))

    foreign = _flow_side(rows, "foreignerPureBuyQuant", last_close)
    institution = _flow_side(rows, "organPureBuyQuant", last_close)
    retail = _flow_side(rows, "individualPureBuyQuant", last_close)

    flow_data = {
        "foreign_direction": foreign["direction"],
        "foreign_streak_days": foreign["streak"],
        "foreign_cumulative_amount_krw": foreign["amount_krw"],
        "institution_direction": institution["direction"],
        "institution_streak_days": institution["streak"],
        "institution_cumulative_amount_krw": institution["amount_krw"],
        "retail_direction": retail["direction"],
        "retail_cumulative_amount_krw": retail["amount_krw"],
        "data_lag_days": 1,  # 투자자별 매매동향은 T+1 후행
        "data_date": data_date,
    }
    return flow_data, data_date


def _flow_side(rows: list, field: str, last_close: int) -> dict:
    qtys = [_parse_qty(r.get(field)) for r in rows]  # rows[0] = 최신
    latest = qtys[0]
    if latest > 0:
        direction = "buy"
    elif latest < 0:
        direction = "sell"
    else:
        direction = "neutral"

    streak = 0
    if direction in ("buy", "sell"):
        sign = 1 if direction == "buy" else -1
        for q in qtys:
            if (q > 0 and sign > 0) or (q < 0 and sign < 0):
                streak += 1
            else:
                break
    cum_qty = sum(qtys[:streak]) if streak else latest
    amount_krw = abs(cum_qty) * (last_close or 0)
    return {"direction": direction, "streak": streak, "amount_krw": int(amount_krw)}


def _fmt_date(yyyymmdd: str | None) -> str:
    if yyyymmdd and len(str(yyyymmdd)) == 8:
        s = str(yyyymmdd)
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    return datetime.now().date().isoformat()


# ----------------------- 예정 이벤트 (Naver integration) -----------------------

def fetch_upcoming_event(symbol: str) -> dict:
    """IR 일정/주총 등 예정 이벤트. 없으면 빈 dict."""
    try:
        j = get_json(NAVER_INTEGRATION.format(code=symbol))
    except Exception:
        return {}
    ir = j.get("irScheduleInfo")
    if isinstance(ir, dict) and ir.get("date"):
        return {"title": ir.get("title", "IR/공시 일정"), "date": ir.get("date")}
    meeting = j.get("shareholdersMeetingInfo")
    if isinstance(meeting, dict) and meeting.get("date"):
        return {"title": "주주총회", "date": meeting.get("date")}
    return {}

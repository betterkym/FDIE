"""TradeContextEngine — 사용자의 실제 포지션 맥락을 계산한다.

avg_price 만 있어도 동작하며(하위호환), entry_price/entry_date 가 있으면
보유기간·손익·진입 이후 변화까지 해석한다. 데이터가 없으면 에러가 아니라
limitation 메시지를 남긴다.
"""
from __future__ import annotations

from datetime import datetime, date

from finsight.models import UserRequest, TradeContext, RawDataBundle


_POSITION_BANDS = [
    (7.0, "strong_profit"),
    (3.0, "profit"),
    (-3.0, "near_break_even"),
    (-7.0, "loss"),
]


class TradeContextEngine:
    def build(self, request: UserRequest, data: RawDataBundle | None = None) -> TradeContext:
        warnings: list[str] = []

        # 1. 진입가 (entry_price 우선, 없으면 avg_price)
        entry_price = request.entry_price if request.entry_price is not None else request.avg_price

        # 2. 현재가
        current_price = request.current_price
        if current_price is None and data is not None:
            current_price = (data.price_data or {}).get("current_price")

        # 3~4. 손익
        pnl_pct = None
        pnl_amount = None
        if entry_price and current_price and entry_price > 0:
            pnl_pct = ((current_price - entry_price) / entry_price) * 100
            qty = request.quantity if request.quantity is not None else request.position_size
            if qty:
                pnl_amount = (current_price - entry_price) * qty

        # 분석 기준시각
        analysis_dt = request.analysis_datetime or self._calendar_now(data)

        # 5~6. 보유기간
        holding_calendar_days = None
        holding_trading_days = None
        entry_date = request.entry_date or self._date_from_datetime(request.entry_datetime)
        if entry_date:
            holding_calendar_days = self._calendar_days(entry_date, analysis_dt)
            holding_trading_days = self._trading_days(entry_date, analysis_dt)
        else:
            warnings.append("매수일이 입력되지 않아 보유기간 기준 해석은 제한됩니다.")

        # 8. 매수시간 가정
        entry_time = request.entry_time or self._time_from_datetime(request.entry_datetime)
        entry_time_assumption = None
        if entry_date and not entry_time:
            entry_time_assumption = "해당 날짜 종가 기준 (정확한 매수시간 미입력)"
            warnings.append("정확한 매수시간이 입력되지 않아 해당 날짜 기준으로 분석했습니다.")

        # 7. 보유기간 라벨
        time_label = self._time_since_label(holding_calendar_days, entry_date, entry_time)

        # trade_timing_quality
        timing_quality = self._timing_quality(entry_price, entry_date)

        # position_state
        position_state = self._position_state(pnl_pct)

        # 10. since_entry_summary
        since_summary = self._build_since_entry(data, holding_trading_days)

        return TradeContext(
            entry_price=entry_price,
            current_price=current_price,
            entry_date=entry_date,
            entry_time=entry_time,
            entry_datetime=request.entry_datetime,
            analysis_datetime=analysis_dt,
            holding_calendar_days=holding_calendar_days,
            holding_trading_days=holding_trading_days,
            pnl_pct=round(pnl_pct, 2) if pnl_pct is not None else None,
            pnl_amount=round(pnl_amount, 0) if pnl_amount is not None else None,
            position_state=position_state,
            trade_timing_quality=timing_quality,
            time_since_entry_label=time_label,
            entry_time_assumption=entry_time_assumption,
            since_entry_summary=since_summary,
            warnings=warnings,
        )

    # ---------------- helpers ----------------

    def _calendar_now(self, data: RawDataBundle | None) -> str:
        if data is not None and data.calendar_context is not None:
            return data.calendar_context.analysis_datetime
        return datetime.now().isoformat(timespec="minutes")

    def _date_from_datetime(self, dt: str | None) -> str | None:
        if not dt:
            return None
        try:
            return datetime.fromisoformat(dt).date().isoformat()
        except ValueError:
            return None

    def _time_from_datetime(self, dt: str | None) -> str | None:
        if not dt:
            return None
        try:
            return datetime.fromisoformat(dt).strftime("%H:%M")
        except ValueError:
            return None

    def _parse_date(self, value: str) -> date | None:
        try:
            return datetime.fromisoformat(value).date()
        except ValueError:
            try:
                return datetime.strptime(value, "%Y-%m-%d").date()
            except ValueError:
                return None

    def _calendar_days(self, entry_date: str, analysis_dt: str) -> int | None:
        d1 = self._parse_date(entry_date)
        try:
            d2 = datetime.fromisoformat(analysis_dt).date()
        except ValueError:
            d2 = datetime.now().date()
        if d1 is None:
            return None
        return max(0, (d2 - d1).days)

    def _trading_days(self, entry_date: str, analysis_dt: str) -> int | None:
        d1 = self._parse_date(entry_date)
        try:
            d2 = datetime.fromisoformat(analysis_dt).date()
        except ValueError:
            d2 = datetime.now().date()
        if d1 is None:
            return None
        # 주말 제외 영업일 카운트 (공휴일 미반영)
        count = 0
        cursor = d1
        from datetime import timedelta
        while cursor < d2:
            cursor += timedelta(days=1)
            if cursor.weekday() < 5:
                count += 1
        return count

    def _time_since_label(self, calendar_days, entry_date, entry_time) -> str:
        if entry_date is None:
            return "unknown"
        if calendar_days is None:
            return "unknown"
        if calendar_days == 0:
            return "intraday"
        if calendar_days <= 3:
            return "1_3d"
        if calendar_days <= 10:
            return "4_10d"
        if calendar_days <= 30:
            return "11_30d"
        return "30d_plus"

    def _timing_quality(self, entry_price, entry_date) -> str:
        if entry_price is not None and entry_date is not None:
            return "complete"
        if entry_date is not None:
            return "date_only"
        if entry_price is not None:
            return "price_only"
        return "missing"

    def _position_state(self, pnl_pct: float | None) -> str:
        if pnl_pct is None:
            return "unknown"
        for threshold, label in _POSITION_BANDS:
            if pnl_pct >= threshold:
                return label
        return "large_loss"

    def _build_since_entry(self, data: RawDataBundle | None, holding_trading_days) -> dict:
        """매수 이후 새로 확인된 변화 후보를 모은다 (가용 신호 기반)."""
        if data is None:
            return {}
        changes: list[str] = []
        flow = data.flow_data or {}
        if flow.get("foreign_direction") == "sell" and flow.get("foreign_streak_days", 0) >= 2:
            changes.append("외국인 순매도 지속")
        tech = data.technical_data or {}
        price = (data.price_data or {}).get("current_price")
        if tech.get("ma20") and price and price < tech["ma20"]:
            changes.append("20일선 하회")
        if tech.get("rsi") is not None and tech["rsi"] <= 35:
            changes.append("RSI 과매도 구간 접근")
        disc = data.disclosure_data or {}
        if disc.get("upcoming_event"):
            changes.append("예정 공시 이벤트 확인")
        return {
            "holding_trading_days": holding_trading_days,
            "changes": changes[:4],
        }

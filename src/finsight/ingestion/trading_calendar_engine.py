"""TradingCalendarEngine — 분석 시점의 거래일/세션 맥락을 계산한다.

v1.1 은 외부 휴장 캘린더 API 없이 주말만 비거래일로 처리한다(법정공휴일은 warnings).
이 맥락은 수급 데이터의 후행성을 해석할 때 기준이 된다.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from finsight.models import CalendarContext
from finsight.market_calendar import is_trading_day as _is_trading_day, is_year_covered, previous_trading_day

# KRX 정규장 09:00~15:30
_REGULAR_OPEN = (9, 0)
_REGULAR_CLOSE = (15, 30)


class TradingCalendarEngine:
    def build(self, now: datetime | None = None) -> CalendarContext:
        now = now or datetime.now()
        warnings: list[str] = []

        is_trading_day = _is_trading_day(now.date())  # 주말 + KRX 휴장일 반영
        session = self._session(now, is_trading_day)

        last_completed = self._last_completed_trading_day(now, is_trading_day, session)
        current_trading_day = now.date().isoformat() if is_trading_day else None

        if not is_trading_day:
            warnings.append("분석 시점이 비거래일(주말·휴장일)입니다. 최신 데이터는 직전 거래일 기준입니다.")
        if not is_year_covered(now.date()):
            warnings.append("해당 연도의 휴장일 정보가 캘린더에 없어 주말 기준으로만 계산했습니다.")

        return CalendarContext(
            analysis_datetime=now.isoformat(timespec="seconds"),
            analysis_date=now.date().isoformat(),
            market_session=session,
            is_trading_day=is_trading_day,
            current_trading_day=current_trading_day,
            last_completed_trading_day=last_completed,
            warnings=warnings,
        )

    def _session(self, now: datetime, is_trading_day: bool) -> str:
        if not is_trading_day:
            return "closed"
        t = (now.hour, now.minute)
        if t < _REGULAR_OPEN:
            return "pre_market"
        if t <= _REGULAR_CLOSE:
            return "regular"
        return "post_market"

    def _last_completed_trading_day(self, now: datetime, is_trading_day: bool, session: str) -> str:
        # 정규장 종료 후면 오늘이 직전 완료 거래일, 그 외에는 이전 거래일로 역산
        if is_trading_day and session == "post_market":
            return now.date().isoformat()
        return previous_trading_day(now.date()).isoformat()

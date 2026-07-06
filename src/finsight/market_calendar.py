"""KRX 시장 거래일 유틸리티.

주말 + 한국 증시 휴장일(공휴일)을 반영해 거래일 여부와 거래일 수를 계산한다.
2025~2026 휴장일을 내장하며, 범위를 벗어나면 주말 기준으로만 계산하고 경고를 남긴다.
"""
from __future__ import annotations

from datetime import date, timedelta

# KRX 휴장일 (정규 공휴일 + 대체공휴일 + 연말 폐장일 기준, ISO 날짜)
KRX_HOLIDAYS: set[str] = {
    # 2025
    "2025-01-01", "2025-01-28", "2025-01-29", "2025-01-30",
    "2025-03-03", "2025-05-01", "2025-05-05", "2025-05-06",
    "2025-06-06", "2025-08-15", "2025-10-03", "2025-10-06",
    "2025-10-07", "2025-10-08", "2025-10-09", "2025-12-25",
    "2025-12-31",
    # 2026
    "2026-01-01", "2026-02-16", "2026-02-17", "2026-02-18",
    "2026-03-01", "2026-03-02", "2026-05-01", "2026-05-05",
    "2026-05-24", "2026-05-25", "2026-06-06", "2026-08-15",
    "2026-08-17", "2026-09-24", "2026-09-25", "2026-09-26",
    "2026-10-03", "2026-10-05", "2026-10-09", "2026-12-25",
    "2026-12-31",
}

_COVERED_YEARS = {2025, 2026}


def is_holiday(d: date) -> bool:
    return d.isoformat() in KRX_HOLIDAYS


def is_trading_day(d: date) -> bool:
    """주말이 아니고 휴장일이 아니면 거래일."""
    return d.weekday() < 5 and not is_holiday(d)


def is_year_covered(d: date) -> bool:
    return d.year in _COVERED_YEARS


def count_trading_days(start: date, end: date) -> int:
    """start(제외) ~ end(포함) 사이의 거래일 수. start>=end 면 0."""
    if start >= end:
        return 0
    count = 0
    cursor = start
    while cursor < end:
        cursor += timedelta(days=1)
        if is_trading_day(cursor):
            count += 1
    return count


def previous_trading_day(d: date) -> date:
    """d 직전의 거래일."""
    cursor = d - timedelta(days=1)
    while not is_trading_day(cursor):
        cursor -= timedelta(days=1)
    return cursor

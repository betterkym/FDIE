#!/usr/bin/env python3
"""Check final-build environment key coverage without printing secrets."""

from __future__ import annotations

import os


GROUPS = {
    "KIS": [
        "KIS_APP_KEY",
        "KIS_APP_SECRET",
        "KIS_BASE_URL",
        "KIS_ACCOUNT_NO",
        "KIS_ACCESS_TOKEN",
        "KOREAINVEST_APP_KEY",
        "KOREAINVEST_APP_SECRET",
        "KOREA_INVESTMENT_APP_KEY",
        "KOREA_INVESTMENT_APP_SECRET",
    ],
    "DART": ["DART_API_KEY", "OPENDART_API_KEY"],
    "KRX": ["KRX_API_KEY", "KRX_AUTH_KEY", "KRX_BASE_URL"],
    "NEWS": ["NEWS_API_KEY", "NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET", "NEWS_RSS_URL"],
}


def status_for(keys: list[str]) -> str:
    found = [key for key in keys if os.getenv(key)]
    if len(found) == len(keys):
        return "FOUND"
    if found:
        return "PARTIAL"
    return "MISSING"


def main() -> int:
    for group, keys in GROUPS.items():
        print(f"{group}: {status_for(keys)}")
    print("Mock mode must work even when live API keys are MISSING.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

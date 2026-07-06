"""공용 HTTP 클라이언트 — requests + certifi 로 macOS SSL 인증 문제를 회피한다."""
from __future__ import annotations

import requests

try:
    import certifi
    _VERIFY = certifi.where()
except Exception:  # certifi 없으면 시스템 기본
    _VERIFY = True

_SESSION = requests.Session()
_SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36",
})

DEFAULT_TIMEOUT = 8


def get_json(url: str, params: dict | None = None, headers: dict | None = None,
             timeout: int = DEFAULT_TIMEOUT) -> dict | list:
    r = _SESSION.get(url, params=params, headers=headers, timeout=timeout, verify=_VERIFY)
    r.raise_for_status()
    return r.json()


def get_text(url: str, params: dict | None = None, headers: dict | None = None,
             timeout: int = DEFAULT_TIMEOUT) -> str:
    r = _SESSION.get(url, params=params, headers=headers, timeout=timeout, verify=_VERIFY)
    r.raise_for_status()
    return r.text

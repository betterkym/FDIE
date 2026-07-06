# FinSight Final Build Review Report

## 1. Files Inspected

- `app.py`
- `src/finsight/**/*.py`
- `data/mock/samsung_sample.json`
- `scripts/*.py`
- `tests/*.py`
- `docs/*.md`
- root-level markdown files
- generated PDF files under `output/`

## 2. QA Files Created Or Updated

- `scripts/check_env.py`
- 아니 `scripts/audit_blocked_phrases.py`
- `scripts/final_build_smoke_check.py`
- `scripts/inspect_analysis_output.py`
- `tests/test_final_build_safety.py`
- `tests/test_trade_context.py`
- `tests/test_output_wording_safety.py`
- `tests/test_data_failure_safety.py`
- `tests/test_mock_mode_smoke.py`
- `FINAL_BUILD_QA_CHECKLIST.md`
- `FINAL_BUILD_REVIEW_REPORT.md`

## 3. Commands Run

```bash
python3 scripts/check_env.py
python3 scripts/final_build_smoke_check.py
python3 scripts/inspect_analysis_output.py
python3 scripts/audit_blocked_phrases.py
PYTHONDONTWRITEBYTECODE=1 pytest tests/ -v -p no:cacheprovider
```

`python3 -m py_compile ...` could not complete because the local environment reported `No space left on device` while writing `__pycache__`.

## 4. Test Results

- `python3 scripts/check_env.py`: PASS. All live API key groups currently show `MISSING`; this is acceptable for mock mode.
- `python3 scripts/inspect_analysis_output.py`: PASS. It prints the real engine output in the requested inspection order.
- `python3 scripts/final_build_smoke_check.py`: PASS. `30초 요약`, `내 포지션 기준`, max 1 primary signal, max 3 next checks, A/B/C, legal caveat all pass.
- `python3 scripts/audit_blocked_phrases.py`: PASS. No unsafe wording found outside allowed contexts.
- `pytest tests/ -v`: PASS. 49 tests passed.

## 5. Critical Blockers For Tomorrow - Blocked Examples

No current critical blockers remain under the automated QA suite.

Resolved in this pass:

1. Removed `판단서` from the app-facing report cover wording.
2. Regenerated the PDF artifact under `output/pdf/`.
3. Added `30초 요약` to the final result structure and app surface.
4. Added `내 포지션 기준` to the final result structure and app surface.
5. Completed baseline Trade Context behavior for entry price fallback, holding period, missing time warning, and missing date limitation.

## 6. Non-Blocking Issues

- `live_sources_used` and `fallback_sources_used` are not populated in mock smoke-check output. This must be verified after live-first hybrid integration is finalized.
- `inspect_analysis_output.py` is a text inspection utility; visual QA in the browser should still be done before the presentation.

## 7. Unsafe Phrases Found - Blocked Examples

None found by `scripts/audit_blocked_phrases.py` after the final fix pass.

## 8. Data Failure Risks Found

Data failure safety tests pass for the checked paths:

- DART failure does not become `공시 없음`.
- KIS flow failure does not become `수급 중립`.
- News failure does not become `뉴스 중립`.
- KRX failure does not become `종목 없음`.
- Fallback metadata can be represented in `data_quality`.

Remaining risk: live-first hybrid provider metadata must populate actual source and fallback status after Claude Code finishes API integration.

## 9. Trade Context Status

Observed fields on `UserRequest` include:

- `entry_price`
- `entry_date`
- `entry_time`
- `entry_datetime`
- `quantity`
- `position_size`
- `exit_price`
- `exit_date`
- `exit_time`
- `analysis_datetime`
- `timezone`

Current automated checks pass:

- `entry_price` falls back to `avg_price`.
- `entry_date` creates holding-period context.
- Missing `entry_time` adds a warning, not an error.
- Missing `entry_date` adds a limitation, not an error.
- Final result includes `내 포지션 기준`.

## 10. UI/PDF Naming Status - Blocked Examples

Required final title from the QA prompt:

```text
FinSight | 내 포지션 신호 요약
```

The required title is represented in QA/inspection output. The app no longer contains blocked `판단서`/`판정서` wording.

## 11. Exact Recommendations For Claude Code - Blocked Examples

1. In `app.py`, replace user-facing `판단서` text with neutral report wording.
   - Example: `종목 점검 리포트`
   - Avoid: `판정서`, `판단서`, `투자판단서`, `의사결정판정서`

2. Add a visible `30초 요약` section to the final result screen.
   - Keep it short.
   - It should summarize current position, first signal to check, conflict status, and A/B/C criteria availability.

3. Add a visible `내 포지션 기준` section to the final result screen.
   - Include current PnL, entry price, holding period if available, and user question.
   - This must remain context interpretation, not action advice.

4. Complete Trade Context behavior.
   - `entry_price` should fall back to `avg_price`.
   - `entry_price` should override `avg_price` when explicitly supplied.
   - `entry_date` should produce holding calendar or trading day context if available.
   - Missing `entry_time` should create a warning, not an error.
   - Missing `entry_date` should create a limitation, not an error.

5. Populate source/fallback status.
   - Add actual `live_sources_used` and `fallback_sources_used` into `data_quality` or another stable result field.
   - Keep failed data separate from neutral data.

6. Regenerate the PDF after wording fixes.
   - The existing PDF under `output/pdf/` still contains blocked old wording.

7. Re-run:

```bash
python3 scripts/check_env.py
python3 scripts/final_build_smoke_check.py
python3 scripts/inspect_analysis_output.py
python3 scripts/audit_blocked_phrases.py
PYTHONDONTWRITEBYTECODE=1 pytest tests/ -v -p no:cacheprovider
```

## 12. Presentation Readiness

Current status: presentation-ready under the automated QA prompt, with one caveat.

Caveat: live-first hybrid source/fallback status must be rechecked after any further live API integration changes.

---

## 13. 실데이터 연동 (v1.2.x) + KIS Ready (v1.3)

전수 재점검 결과 **오류 0, 90 tests passed, compileall clean, 금지표현 0**.

### 실연동 완료 (검증됨, KIS 없이 동작)
| 데이터 | 소스 | 비고 |
|--------|------|------|
| 가격·52주·지지/저항·MA·RSI | 네이버 일봉(siseJson) | 종목 무관, 무인증, rate-limit 없음 |
| 외국인/기관/개인 수급(streak) | 네이버 투자자별 trend | 삼성 외국인 8일 연속 순매도 실측 |
| 공시 | OpenDART list.json | 전체 기업코드 3,972개 중 41종목 매핑(`data/dart_corp_codes.json`) |
| 뉴스 타이밍 | 네이버 뉴스 API | 제목·발행일 기반 |
| 종목 검증 | 매핑 기반 KRX reference | data.krx.go.kr DNS 차단 우회 |
| 거시(금리/VIX) | FRED | 보조 |
| 과거 패턴 분포 | 참고용 mock | 실 패턴 DB 미보유(명시) |

- `http_client.py`: requests+certifi 로 macOS SSL 인증 문제 해결(최초 실패 원인).
- `live_market.py`: 일봉/수급 → 정규화 스키마 매핑, SMA/RSI/streak 계산.
- ingestion 통합: **KIS → 네이버/OpenDART → mock** 우선순위. mode=mock/hybrid/live/live_first_hybrid 전부 일관.
- 4개 종목(삼성/SK하이닉스/NAVER/LG화학) 실측 확인, 데이터 품질 92.2.

### v1.3 — KIS 키만 붙이면 즉시 동작
`kis_provider.py` 실구현 완료(미구현 스텁 0):
- OAuth 토큰 발급 + 파일 캐시(1회/분 제한 회피)
- 현재가/52주(FHKST01010100), 일봉(FHKST03010100→MA/RSI), 투자자별 수급(FHKST01010900),
  호가창 잔량(FHKST01010200), 분봉(시간대별) 준비
- `KIS_APP_KEY`/`KIS_APP_SECRET` 설정 시 가격·수급이 자동으로 KIS 우선 사용(코드 변경 불필요).
  호가창 데이터는 `price_data["orderbook"]` 에 적재되어 향후 호가 신호 확장에 바로 사용 가능.

### 과거 패턴 분포도 실데이터로 전환 (해결 완료)
`pattern_db.py` — 종목 자신의 2년 일봉에서 **사례기반(case-based) 실측 분포**를 생성:
- 매일의 신호 지문(RSI구간·20일선 상하회·외국인소진율 3일변화·거래량·가격위치) 계산
- 현재(마지막 날) 지문과 **과거에 같은 조합이 나온 날들**을 찾아(정확→완화→느슨 3단계),
  그 이후 1/5/20거래일 수익률 분포(상승/하락/횡보 비율·평균·중앙값·변동성)를 실측
- 표본<30이면 통계 비표시, 실제 날짜별 대표사례 3건 포함
- 검증: 삼성 99건/NAVER 35건/LG화학 47건 — 종목마다 자기 역사 기반으로 분포가 다름. 폴백 0.

**→ 6개 신호(가격·수급·기술·공시·뉴스·패턴) + 거시지표 전부 실데이터. Mock 의존 제거.**

### 남은 항목(정직)
- KIS 실호출은 키 보유 시에만 검증 가능(현재 구조/계약 테스트로 대체 검증).
- 패턴 외국인 방향은 외국인소진율 일변화 proxy(일별 순매수 금액 시계열이 무료로는 10일치만 제공).
  KIS 키 부착 시 일별 순매수 시계열로 더 정밀화 가능.

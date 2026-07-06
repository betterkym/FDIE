# FinSight Final Build Readiness Report

Do not modify app.py or src/finsight engines in this QA pass to avoid conflict with live API integration work.

## 1. QA Files Added

- `scripts/check_env.py`
- `scripts/audit_blocked_phrases.py`
- `scripts/final_build_smoke_check.py`
- `scripts/inspect_analysis_output.py`
- `tests/test_final_build_safety.py`
- `tests/test_output_wording_safety.py`
- `tests/test_mock_mode_smoke.py`
- `docs/final_build_troubleshooting.md`
- `FINAL_BUILD_QA_CHECKLIST.md`
- `FINAL_BUILD_REPORT.md`

## 2. What They Check

- Environment key coverage without printing secrets.
- Real engine execution against the Samsung Electronics mock scenario.
- Mock mode behavior when live API keys are absent.
- Presence of headline, legal caveat, A/B/C decision criteria, conflicts, pattern result, and data limitations.
- Recursive output wording safety across the final `AnalysisResult`.
- Static unsafe wording audit across app, source, docs, and root markdown files.
- Clean text inspection of the actual product output.

## 3. Commands To Run

Run from the repository root.

```bash
python scripts/check_env.py
python scripts/final_build_smoke_check.py
python scripts/inspect_analysis_output.py
python scripts/audit_blocked_phrases.py
pytest tests/ -v
streamlit run app.py
```

## 4. Remaining Risks - Blocked Phrases Check

- The current product output may still contain wording that the final hardening prompt classifies as unsafe, especially forceful condition phrasing such as `필수 조건`.
- Static phrase scanning may surface existing compliance dictionaries or legacy constants if wording-list contexts are changed later.
- Live data integration is being implemented separately, so live-first hybrid stability cannot be fully certified until that branch is merged.
- API failure semantics must distinguish "data unavailable" from "neutral signal"; this needs re-check after live provider integration.

## 4.1 Current QA Run Result

- `python scripts/check_env.py`: PASS. All live API groups are currently `MISSING`, and mock mode remains expected to work.
- `python scripts/inspect_analysis_output.py`: PASS. The Samsung mock output prints successfully.
- `python scripts/final_build_smoke_check.py`: PASS. The real Samsung mock `AnalysisResult` is generated and passes blocked-phrase checks.
- `python scripts/audit_blocked_phrases.py`: PASS after removing stale root documentation wording that used `recommendation` outside a blocked-phrase section.
- `pytest tests/ -v`: PASS. 30 tests passed.

## 5. Checks After Claude Code Finishes Live API Integration

- Confirm the final mode name for live-first hybrid execution.
- Run `python scripts/final_build_smoke_check.py` with mock mode.
- Run the real live-first hybrid path with missing, partial, and valid API keys.
- Verify KIS, DART, KRX, and news failures do not crash the app.
- Verify data failures appear as limitations or unavailable states, not neutral signals.
- Re-run `python scripts/audit_blocked_phrases.py`.
- Re-run `pytest tests/ -v`.
- Generate one PDF judgment brief and confirm legal caveat and A/B/C decision-criteria framing.

## 6. What Must Not Be Changed Before Presentation

- Do not create a separate demo app.
- Do not bypass the real `FinSightDecisionEngine`.
- Do not add buy/sell recommendation logic.
- Do not remove legal caveat output.
- Do not reinterpret A/B/C as ranked recommendations.
- Do not print API key values in logs or UI.
- Do not mask data failures as neutral market signals.

## 7. Current Source-Code Recommendations Not Applied - Blocked Phrases Check

This QA pass intentionally did not modify `app.py` or `src/finsight/**/*.py`.

- Keep final-output wording such as `필수 조건` out of user-facing analysis. Use softer decision-support wording such as `확인 조건` or `중요 확인 항목`.
- Replace high-pressure risk wording such as `바닥에서 팔 수 있습니다` with neutral risk framing, for example `낮은 가격대에서 이탈 판단을 하게 될 수 있습니다`.
- Replace event wording such as `지지선이 돌파될 경우` with `지지선 이탈 여부가 확인될 경우`.
- Confirm compliance cleanup covers `DecisionCriteria.confirmation_conditions` as well as descriptions, rationale, and risks.

---

## v1.2 정교화 (Refinement pass)

코드 전수 재점검 결과 **오류 없음** (70 tests passed, `compileall` clean). 추가로 정교화한 항목:

1. **손익을 행동과 무관한 사실로 계산** — `ContextEngine` 이 매도뿐 아니라 매수·복기에서도 진입가·현재가가 있으면 `pnl_pct`/`position_state` 를 계산한다. (매수 검토 시 손익이 비어 보이던 문제 해결)
2. **KRX 휴장일 반영 거래일 계산** — `market_calendar.py` 신설(2025~2026 공휴일 내장). `ContextEngine` 보유 거래일과 `TradingCalendarEngine` 의 거래일 판정/직전 거래일 산출에 적용. 범위 밖 연도는 주말 기준 + 경고.
3. **'매수 이후 변화' 실데이터 도출** — `since_entry_changes` 를 실제 수급/이동평균/RSI/예정공시 신호에서 산출(외국인 순매도 지속·20일선 하회·RSI 과매도 접근·예정 공시). 진입일 없으면 한계 메시지만 표기.
4. **PRICE_001(손익) 시장압력 제외** — Signal Taxonomy 원칙대로 사용자 손익 상태는 `pressure_score` 에 기여하지 않도록 0 처리(허위 강세/약세 압력 제거).

테스트: `test_refinements_v12.py` 5종 추가. 전체 **70 passed**.

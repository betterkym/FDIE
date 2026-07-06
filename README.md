# FinSight 의사결정 지능형 엔진 v1.0

## 개요

FinSight는 개인 투자자의 의사결정을 지원하는 정보 제공 서비스입니다. 투자 상품 추천 서비스가 아닙니다.

## FinSight의 목표

FinSight는 투자자가 다음을 이해하도록 돕습니다:

1. **현재 확인 가능한 시장 신호** - 현재 가격, 수급, 기술적 신호 등
2. **신호 우선순위** - 투자자의 상황에서 어느 신호를 먼저 확인할 것인가
3. **신호 간 충돌 해석** - 서로 다른 신호를 어떻게 이해할 것인가
4. **과거 유사 사례** - 비슷한 신호 조합의 과거 결과 분포
5. **의사결정 기준 A/B/C** - 투자자가 고려할 수 있는 의사결정 기준

## FinSight의 금지사항

FinSight는 절대로 다음을 하지 않습니다:

- ❌ 지금 사세요 / 지금 파세요
- ❌ 당신은 매수해야 합니다 / 당신은 매도해야 합니다
- ❌ 이것이 정답입니다
- ❌ 이것은 보장됩니다
- ❌ 성공률은 XX%입니다

FinSight가 대신 말하는 것:

- ✅ 이 신호를 먼저 확인할 수 있습니다
- ✅ 이 신호는 당신의 상황에서 X를 의미합니다
- ✅ 유사한 과거 사례의 결과는 X 분포였습니다
- ✅ 다음 기준을 고려할 수 있습니다
- ✅ 최종 결정은 당신의 책임입니다

## 설치

```bash
cd finsight-engine-v1
pip install -r requirements.txt
```

## 사용법

### Streamlit 앱 실행

```bash
streamlit run app.py
```

브라우저에서 `http://localhost:8501`에 접속하면 UI를 볼 수 있습니다.

### 프로그래매틱 사용

```python
from finsight.models import UserRequest
from finsight.engines.decision_engine import FinSightDecisionEngine

engine = FinSightDecisionEngine()

request = UserRequest(
    symbol="005930",
    company_name="삼성전자",
    action="sell",
    avg_price=72000.0,
    current_price=70000.0,
    period="1w",
    concern="손실 중인데 더 볼까 팔까"
)

result = engine.analyze(request)
print(result.headline_summary)
```

## 프로젝트 구조

```
finsight-engine-v1/
├── app.py                              # Streamlit UI
├── requirements.txt                    # 의존성
├── data/
│   ├── mock/
│   │   └── samsung_sample.json        # Mock 데이터
│   └── pattern_db/
├── src/finsight/
│   ├── models.py                      # Pydantic 데이터 모델
│   ├── data_providers/
│   │   ├── base.py                    # 데이터 제공자 인터페이스
│   │   └── mock_provider.py           # Mock 데이터 제공자
│   └── engines/
│       ├── decision_engine.py         # 주 오케스트레이션
│       ├── context_engine.py          # 사용자 맥락 분석
│       ├── normalization_engine.py    # 신호 정규화
│       ├── scoring_engine.py          # 신호 점수 계산
│       ├── conflict_engine.py         # 신호 간 충돌 감지
│       ├── pattern_engine.py          # 과거 패턴 매칭
│       ├── interpretation_engine.py   # 사용자 해석 생성
│       ├── explanation_engine.py      # 분석 논리 생성
│       └── compliance_guard.py        # 규정 준수 검수
└── tests/
    ├── test_scoring_engine.py
    ├── test_context_engine.py
    ├── test_conflict_engine.py
    ├── test_pattern_engine.py
    └── test_compliance_guard.py
```

## Mock Mode

v1.0은 완전히 Mock Mode로 실행됩니다.

- 모든 데이터는 `data/mock/samsung_sample.json`에서 로드됩니다
- 입력된 종목 코드에 관계없이 삼성전자 데이터를 반환합니다
- 실제 API는 연결되지 않습니다
- API 키가 필요하지 않습니다

향후 v2.0에서 실제 API가 추가될 예정입니다.

## 핵심 엔진

### 1. ContextEngine
사용자의 투자 맥락을 분석합니다.

- 손익률 계산
- 포지션 상태 분류 (strong_profit, profit, near_break_even, loss, large_loss)
- 리스크 모드 결정 (loss_control, profit_protection, entry_timing, post_trade_learning)
- 우선 확인 신호 제안

### 2. NormalizationEngine
12개의 신호를 정규화합니다.

**신호 분류:**
- **PRICE**: 가격 신호 (3개)
- **FLOW**: 수급 신호 (3개)
- **TECH**: 기술적 신호 (2개)
- **DISC**: 공시 신호 (2개)
- **NEWS**: 뉴스 신호 (1개)
- **PATT**: 패턴 신호 (1개)

### 3. ScoringEngine
각 신호에 다차원 점수를 부여합니다.

**점수 요소:**
- direction_score: 방향성
- strength_score: 강도
- freshness_score: 신선도
- reliability_score: 신뢰도
- time_fit_score: 투자기간 적합성
- context_score: 사용자 맥락 적합성
- importance_score: 최종 중요도 (정규화된 가중치)

**투자기간별 가중치:**
- **tomorrow/1w**: strength 20%, freshness 25%, reliability 15%, time_fit 25%, context 15%
- **1m**: strength 25%, freshness 15%, reliability 25%, time_fit 20%, context 15%
- **3m+**: strength 20%, freshness 10%, reliability 30%, time_fit 15%, context 25%

### 4. ConflictEngine
신호 간 충돌을 감지합니다.

**감지 충돌:**
1. **RSI 과매도 vs 외국인 매도** - RSI 반등 신호와 외국인 수급 약세의 충돌
2. **부정 뉴스 선반영** - 이미 가격에 반영된 뉴스의 해석
3. **외국인 vs 기관 혼재** - 외국인 매도와 기관 매수의 혼조

### 5. PatternEngine
과거 유사 사례를 찾습니다.

- 유사 신호 조합의 과거 142건 사례
- 투자기간별 결과 분포 제시
- 평균 수익률, 변동성, 상승/하락/횡보 비율

### 6. InterpretationEngine
한국어 사용자 해석을 생성합니다.

- 헤드라인 요약
- 신호별 해석
- 의사결정 기준 A/B/C 생성

### 7. ExplanationEngine
분석 논리를 구조화합니다.

- 핵심 설명
- 논리 트리
- 우선순위 근거
- 신뢰도 수준
- 데이터 제한사항

### 8. ComplianceGuard
규정 준수를 검수합니다.

- 금지된 표현 치환
- 법적 면책사항 추가
- 모든 출력 정제

## 테스트 실행

```bash
pytest tests/
```

**테스트 범위:**
- ✅ ScoringEngine: 점수 계산 검증
- ✅ ContextEngine: 맥락 분석 검증
- ✅ ConflictEngine: 충돌 감지 검증
- ✅ PatternEngine: 패턴 매칭 검증
- ✅ ComplianceGuard: 규정 준수 검증

## 데이터 모델

모든 데이터는 Pydantic BaseModel로 정의됩니다:

- `UserRequest`: 입력 요청
- `UserContext`: 사용자 맥락
- `RawDataBundle`: 원본 데이터
- `NormalizedSignal`: 정규화된 신호
- `ScoredSignal`: 점수 부여된 신호
- `ConflictResult`: 신호 간 충돌
- `PatternResult`: 패턴 매칭 결과
- `DecisionCriteria`: 의사결정 기준
- `AnalysisResult`: 최종 분석 결과

## 법적 면책사항

이 분석은 현재 확인 가능한 시장 신호와 과거 유사 사례를 바탕으로 한 정보 제공용 해석입니다. 특정 종목의 매수 또는 매도를 권유하는 것이 아니며, 최종 투자 결정은 사용자 본인의 판단과 책임에 따라 이루어져야 합니다.

## 향후 계획 (v2.0+)

- [ ] 실제 시장 데이터 API 연결
- [ ] 추가 기술적 지표
- [ ] 산업 비교 분석
- [ ] 실시간 공시 수신
- [ ] 포트폴리오 분석
- [ ] 사용자 학습 히스토리

## 라이선스

This project is for educational and research purposes.

## 기술 스택

- **Python 3.9+**
- **Pydantic**: 데이터 검증
- **Streamlit**: 웹 UI
- **Pandas**: 데이터 처리
- **NumPy**: 수치 계산
- **Pytest**: 단위 테스트

## 지원

문제가 발생하면 GitHub Issues를 참고하세요.

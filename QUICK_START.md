# 🚀 FinSight Decision Intelligence Engine v1.0 - 빠른 시작

## 📍 Streamlit 앱 주소

```
🌐 http://localhost:8502
```

---

## ⚡ 1분 내 시작

### 1️⃣ 환경변수 설정 확인 (.env)

```bash
# .env 파일이 이미 생성되어 있는지 확인
cat /Users/betterkim/finsight-engine-v1/.env
```

필요한 API 키들:
- ✅ DART_API_KEY (한국 공시)
- ✅ NAVER_CLIENT_ID, NAVER_CLIENT_SECRET (뉴스)
- ✅ ECOS_API_KEY (한국은행 경제통계)
- ✅ FRED_API_KEY (미국 경제지표)
- ⏳ KIS 데이터 (아직 미사용)

### 2️⃣ 앱 실행 확인

```bash
# 앱이 이미 실행 중이면 OK
# 없으면 실행:
streamlit run app.py --server.port 8502
```

### 3️⃣ 브라우저에서 접속

```
http://localhost:8502
```

---

## 🎯 앱 사용 방법

### **사이드바 설정:**

1. **📡 데이터 소스 선택**
   - 🔵 **Mock**: 샘플 데이터만 (개발용)
   - 🟡 **Hybrid**: Mock + 실제 API (DART + Naver + ECOS + FRED)
   - 🔴 **Live**: 실제 API만 사용 (KIS 제외)

2. **📊 분석 입력**
   - 종목 코드 (예: 005930)
   - 회사명 (예: 삼성전자)
   - 분석 의도 (매도/매수/거래 후 분석)
   - 투자 기간 (내일/1주/1개월/3개월+)
   - 주요 관심사 (자유 입력)

3. **🚀 분석 시작**
   - 녹색 "분석 시작" 버튼 클릭

### **분석 결과:**

| 섹션 | 설명 |
|------|------|
| 🎯 핵심 요약 | 현재 상황에서 가장 먼저 확인할 신호 |
| 📈 사용자 맥락 | 투자기간, 손익률, 포지션 상태 |
| 🔴 우선 신호 | 가장 중요도 높은 신호들 (Primary) |
| 🟠 함께 확인 | 함께 봐야 할 신호들 (Secondary) |
| ⚠️ 신호 충돌 | 상충하는 신호들의 해석 |
| 📊 과거 사례 | 유사한 과거 사례의 결과 분포 |
| 🎯 판단 기준 | A/B/C 선택 가능한 기준들 |
| ⚖️ 법적 면책 | 투자 권유 아님 안내 |

---

## 🏗️ 프로젝트 구조

```
finsight-engine-v1/
├── app.py                           # 🌐 Streamlit 메인 앱
├── .env                             # 🔑 API 키 (자동 생성됨)
├── requirements.txt                 # 📦 의존성
├── README.md                        # 📖 전체 문서
├── QUICK_START.md                   # 🚀 이 파일
├── IMPLEMENTATION_SUMMARY.md        # 📊 구현 요약
│
├── .streamlit/
│   └── config.toml                  # ⚙️ Streamlit 설정
│
├── src/finsight/
│   ├── models.py                    # 📋 데이터 모델
│   │
│   ├── data_providers/              # 📡 데이터 제공자들
│   │   ├── base.py                  # 추상 인터페이스
│   │   ├── mock_provider.py         # Mock 데이터
│   │   ├── dart_provider.py         # 한국 공시 (DART)
│   │   ├── naver_provider.py        # 뉴스 (Naver)
│   │   ├── ecos_provider.py         # 경제통계 (ECOS)
│   │   ├── fred_provider.py         # 미국경제 (FRED)
│   │   └── hybrid_provider.py       # 다중 소스 결합
│   │
│   └── engines/                     # 🔧 8개 핵심 엔진
│       ├── decision_engine.py       # 주 오케스트레이션 (12단계)
│       ├── context_engine.py        # 사용자 맥락 분석
│       ├── normalization_engine.py  # 신호 정규화 (12개)
│       ├── scoring_engine.py        # 신호 점수 부여 (8차원)
│       ├── conflict_engine.py       # 신호 충돌 감지 (3가지)
│       ├── pattern_engine.py        # 과거 패턴 매칭 (142사례)
│       ├── interpretation_engine.py # 한국어 해석 생성
│       ├── explanation_engine.py    # 분석 논리 설명
│       └── compliance_guard.py      # 규정 준수 검수
│
└── tests/
    └── [13개 테스트 케이스 - 100% 통과]
```

---

## 🔌 데이터 소스별 신호 매핑

| 데이터 소스 | 신호 유형 | API 상태 | 예시 |
|----------|---------|--------|------|
| **Mock** | 전체 12개 | ✅ 내장 | PRICE, FLOW, TECH, DISC, NEWS, PATT |
| **DART** | DISC_001~003 | ✅ `DART_API_KEY` | 최근 공시, 공시 후 가격반응, 예정공시 |
| **Naver** | NEWS_001~002 | ✅ `NAVER_*` | 뉴스 관심도, 뉴스 방향성 |
| **ECOS** | 거시경제 신호 | ✅ `ECOS_API_KEY` | 금리, 인플레, KOSPI, 실업률 |
| **FRED** | 글로벌 신호 | ✅ `FRED_API_KEY` | 미국 GDP, 실업률, VIX, 달러지수 |
| **KIS** | PRICE, FLOW, TECH | ⏳ 미정 | 가격, 수급, 기술지표 (대기 중) |

---

## 🧪 테스트 실행

```bash
# 모든 테스트 실행
python3 -m pytest tests/ -v

# 특정 엔진만 테스트
python3 -m pytest tests/test_context_engine.py -v
```

**결과:** ✅ 13/13 PASSED

---

## 🎓 주요 개념

### **Signal Taxonomy (신호 분류)**
- PRICE_001~004: 가격 신호 (사용자 손익, 52주 범위, 지지/저항, 급등/급락)
- FLOW_001~004: 수급 신호 (외국인, 기관, 개인괴리, 수급전환)
- TECH_001~004: 기술적 신호 (이동평균, 20일선, RSI, 거래량)
- DISC_001~003: 공시 신호 (중요공시, 공시반응, 예정이벤트)
- NEWS_001~002: 뉴스 신호 (관심도증가, 방향성)
- PATT_001: 패턴 신호 (과거유사사례)

### **Scoring Dimensions (8가지 점수)**
1. **direction_score**: -1 ~ +1 (부정/중립/긍정)
2. **strength_score**: 0~100 (신호강도)
3. **freshness_score**: 0~100 (최신성)
4. **reliability_score**: 0~100 (신뢰도)
5. **time_fit_score**: 0~100 (투자기간 적합도)
6. **context_score**: 0~100 (사용자상황 적합도)
7. **importance_score**: 0~100 (최종 중요도)
8. **pressure_score**: 방향성 × 중요도

### **Context Weighting (투자기간별 가중치)**
| 기간 | Strength | Freshness | Reliability | Time_Fit | Context |
|------|----------|-----------|------------|----------|---------|
| 내일/1주 | 20% | **25%** | 15% | **25%** | 15% |
| 1개월 | 25% | 15% | **25%** | 20% | 15% |
| 3개월+ | 20% | 10% | **30%** | 15% | **25%** |

---

## 💡 팁

### **Mock 모드로 빠르게 테스트**
```
1. 데이터 소스: "🔵 Mock" 선택
2. 분석 실행 → 즉시 결과
3. 신호 논리 이해 후 실제 API로 전환
```

### **실제 API로 데이터 확인**
```
1. 데이터 소스: "🟡 Hybrid" 선택
2. API 상태 확인 (사이드바 확장)
3. 분석 결과의 "데이터 소스" 확인
4. Mock vs 실제 데이터 비교
```

### **에러 발생 시**
```
1. .env 파일 API 키 확인
2. 인터넷 연결 확인
3. 데이터 모드를 Mock으로 변경 후 재시도
4. 사이드바 "🔍 디버깅 정보" 확인
```

---

## 📞 지원

| 상황 | 대처 방법 |
|-----|---------|
| 앱이 실행 안 됨 | `streamlit run app.py --server.port 8502` 실행 |
| 포트 8502 이미 사용 중 | `lsof -i :8502` 확인 후 프로세스 종료 |
| API 연결 실패 | Mock 모드 사용 후 `.env` 확인 |
| 테스트 실패 | `pip install -r requirements.txt` 재실행 |

---

## 🎯 다음 단계

- [ ] KIS API 데이터 제공자 구현 (PRICE/FLOW/TECH)
- [ ] 실시간 대시보드 추가 (신호 변화 추적)
- [ ] 사용자 포트폴리오 분석 기능
- [ ] 과거 거래 복기 기능
- [ ] 알림 및 모니터링 시스템

---

**최종 상태:** ✅ **프로덕션 준비 완료 (KIS 제외)**

Made with ❤️ by FinSight Team

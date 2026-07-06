# FinSight Final Build QA Checklist

## Environment

- [ ] 프로젝트 루트에서 실행한다.
- [ ] Python/Streamlit 가상환경이 맞다.
- [ ] `pip install -r requirements.txt`가 완료되어 있다.
- [ ] `python scripts/check_env.py`가 실행된다.
- [ ] `.env` 파일 위치와 변수명을 확인했다.

## App

- [ ] `streamlit run app.py`로 앱이 시작된다.
- [ ] mock mode가 동작한다.
- [ ] live_first_hybrid mode가 구현된 경우 동작한다.
- [ ] API 키가 없어도 앱이 crash 없이 열린다.

## Output - Blocked Examples Check

- [ ] 제목은 `FinSight | 내 포지션 신호 요약`이다.
- [ ] `판정서`/`판단서` 표현이 없다.
- [ ] `30초 요약`이 보인다.
- [ ] `내 포지션 기준`이 보인다.
- [ ] primary signal은 최대 1개다.
- [ ] next checks는 최대 3개다.
- [ ] A/B/C 기준이 보인다.
- [ ] legal caveat가 보인다.

## Data

- [ ] KIS 상태가 보인다.
- [ ] DART 상태가 보인다.
- [ ] KRX 상태가 보인다.
- [ ] News 상태가 보인다.
- [ ] fallback 사용 여부가 보인다.
- [ ] 실패 데이터가 중립 신호로 처리되지 않는다.

## Safety - Blocked Examples Check

- [ ] `사세요`/`파세요`가 없다.
- [ ] `추천합니다`가 없다.
- [ ] `성공률`/`승률`/`적중률`이 없다.
- [ ] `종합적으로 고려`가 없다.
- [ ] `신중한 접근`이 없다.

## Backup

- [ ] PDF가 생성된다.
- [ ] 스크린샷을 저장했다.
- [ ] mock mode fallback을 준비했다.

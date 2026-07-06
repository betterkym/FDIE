import sys
from pathlib import Path
import os
import streamlit as st
import json
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

st.set_page_config(
    page_title="설정",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("설정 및 데이터 상태")
st.markdown("연결된 데이터 원천, 미연결 원천, 샘플 보완 여부를 확인합니다.")

# ============= 탭 =============
tab1, tab2, tab3, tab4 = st.tabs(["API 키", "데이터 소스", "세션 데이터", "정보"])

# ============= API 키 탭 =============
with tab1:
    st.header("API 키 설정 상태")

    api_keys = {
        "DART_API_KEY": {
            "name": "DART (한국상장사 공시)",
            "required": True,
            "example": "aa387998d4b169f3..."
        },
        "NAVER_CLIENT_ID": {
            "name": "Naver (뉴스)",
            "required": True,
            "example": "2grv7U_UUrYZ8tCj..."
        },
        "NAVER_CLIENT_SECRET": {
            "name": "Naver Secret",
            "required": True,
            "example": "mhFVUsNpdR..."
        },
        "ECOS_API_KEY": {
            "name": "ECOS (경제통계)",
            "required": True,
            "example": "DKI6XQ5IU4FVYC6U..."
        },
        "FRED_API_KEY": {
            "name": "FRED (미국경제)",
            "required": True,
            "example": "ea17f823a42ec738..."
        },
        "KIS_APP_KEY": {
            "name": "KIS (시세·수급)",
            "required": False,
            "example": "PS..."
        },
        "KIS_APP_SECRET": {
            "name": "KIS Secret",
            "required": False,
            "example": "..."
        },
    }

    st.subheader("연결 상태")

    for key, info in api_keys.items():
        col1, col2, col3 = st.columns([2, 1, 1])

        with col1:
            st.caption(f"**{info['name']}**")
        with col2:
            status = "연결됨" if os.getenv(key) else "미설정"
            st.caption(f"{status} {key}")
        with col3:
            if os.getenv(key):
                # 마스킹된 키 표시
                masked = os.getenv(key)[:10] + "..." if len(os.getenv(key)) > 10 else "***"
                st.caption(f"설정됨: {masked}")
            else:
                st.caption("미설정")

    st.divider()

    st.subheader("환경 변수 예시")
    st.markdown("""
    `.env` 파일을 생성하거나 수정하세요:

    ```bash
    DART_API_KEY=your_dart_key
    NAVER_CLIENT_ID=your_naver_id
    NAVER_CLIENT_SECRET=your_naver_secret
    ECOS_API_KEY=your_ecos_key
    FRED_API_KEY=your_fred_key
    KIS_APP_KEY=your_kis_app_key
    KIS_APP_SECRET=your_kis_app_secret
    KIS_PAPER=1
    ```

    **파일 위치:**
    ```
    /Users/betterkim/finsight-engine-v1/.env
    ```
    """)

# ============= 데이터 소스 탭 =============
with tab2:
    st.header("데이터 소스 정보")

    sources = {
        "샘플 보완 데이터": {
            "status": "항상 사용 가능",
            "signals": "PRICE, FLOW, TECH, DISC, NEWS, PATT",
            "description": "API 키가 없거나 실데이터가 실패했을 때 전체 리포트 흐름을 유지하는 보완 데이터",
            "latency": "즉시",
            "scope": "서비스 구조 검증용"
        },
        "DART": {
            "status": "연결 가능" if os.getenv('DART_API_KEY') else "미설정",
            "signals": "DISC_001, DISC_002, DISC_003",
            "description": "한국상장사 공시 정보",
            "latency": "1-2초",
            "scope": "공식 공시 확인"
        },
        "Naver": {
            "status": "연결 가능" if os.getenv('NAVER_CLIENT_ID') else "미설정",
            "signals": "NEWS_001, NEWS_002",
            "description": "뉴스 제목·발행일 기반 이슈 확인",
            "latency": "1-2초",
            "scope": "뉴스 반영도 참고"
        },
        "ECOS": {
            "status": "연결 가능" if os.getenv('ECOS_API_KEY') else "미설정",
            "signals": "거시경제 지표",
            "description": "한국은행 경제통계",
            "latency": "2-3초",
            "scope": "시장 배경 참고"
        },
        "FRED": {
            "status": "연결 가능" if os.getenv('FRED_API_KEY') else "미설정",
            "signals": "글로벌 시장 신호",
            "description": "미국 연방준비제도 경제 데이터",
            "latency": "2-3초",
            "scope": "글로벌 배경 참고"
        },
        "KIS": {
            "status": "연결 가능" if os.getenv("KIS_APP_KEY") and os.getenv("KIS_APP_SECRET") else "미설정",
            "signals": "PRICE, FLOW, TECH",
            "description": "한국투자증권 실시간 데이터",
            "latency": "실시간",
            "scope": "시세·투자자별 수급"
        }
    }

    for source, info in sources.items():
        with st.container(border=True):
            col1, col2 = st.columns([1, 2])
            with col1:
                st.subheader(source)
                st.caption(info['status'])
            with col2:
                st.markdown(f"""
                **신호:** {info['signals']}

                **설명:** {info['description']}

                **지연시간:** {info['latency']} | **용도:** {info['scope']}
                """)

# ============= 캐시 탭 =============
with tab3:
    st.header("세션 데이터")

    col1, col2 = st.columns([2, 1])
    with col1:
        st.subheader("현재 세션")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("분석 캐시", "세션 기준")
        with col2:
            st.metric("저장 방식", "브라우저 세션")
        with col3:
            st.metric("파일 저장", "수동 내보내기 필요")

    with col2:
        if st.button("세션 상태 새로고침", type="secondary", use_container_width=True):
            st.success("현재 화면 상태를 다시 불러왔습니다")
            st.rerun()

    st.divider()

    st.subheader("저장된 데이터")
    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("거래 기록 내보내기", use_container_width=True):
            st.info("거래 기록 내보내기는 거래 복기 화면의 세션 데이터와 연결할 예정입니다.")

    with col2:
        if st.button("거래 기록 가져오기", use_container_width=True):
            st.info("거래 기록 가져오기는 파일 업로드 UI가 연결된 뒤 활성화됩니다.")

    with col3:
        if st.button("세션 데이터 안내", type="secondary", use_container_width=True):
            st.warning("현재 거래·포트폴리오 입력값은 브라우저 세션 안에서만 유지됩니다.")

# ============= 정보 탭 =============
with tab4:
    st.header("시스템 정보")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("버전 정보")
        st.markdown("""
        **FinSight Decision Intelligence Engine**

        - **현재 상태:** 발표·시연용 하드닝 진행 중
        - **Python 버전:** 3.9+
        - **Streamlit 버전:** 1.28+
        - **주의:** 실데이터 연결 여부에 따라 샘플 보완 데이터가 섞일 수 있습니다.
        """)

    with col2:
        st.subheader("구성 정보")
        st.markdown("""
        - **핵심 엔진:** context, normalization, scoring, conflict, pattern, interpretation, explanation
        - **주요 출력:** 화면 브리핑, PDF 브리핑, A/B/C 검토 기준
        - **보완 데이터:** API 미설정 또는 실패 시 전체 흐름 확인용으로 사용
        - **법적 성격:** 투자 권유가 아닌 의사결정 보조 정보
        """)

    st.divider()

    st.subheader("문서 위치")
    st.markdown("""
    - README.md
    - QUICK_START.md
    - FINAL_BUILD_REPORT.md
    - FINAL_BUILD_REVIEW_REPORT.md
    """)

    st.divider()

    st.subheader("❓ FAQ")
    with st.expander("Q: KIS API 데이터를 사용하려면?"):
        st.markdown("""
        KIS API 키를 받으신 후 `.env` 파일에 추가하면 됩니다.
        추가되면 자동으로 실시간 가격, 수급, 기술지표 데이터를 사용할 수 있습니다.
        """)

    with st.expander("Q: 샘플 보완 데이터는 언제 섞이나요?"):
        st.markdown("""
        현재 구조는 사용자가 데이터 경로를 고르는 방식이 아닙니다.

        - KIS, OpenDART, Naver 등 실시간 원천을 먼저 시도합니다.
        - 실패하거나 키가 없는 원천은 샘플 보완 데이터로 빈칸을 메웁니다.
        - 보완 데이터가 쓰인 항목은 데이터 소스 상태와 한계에 표시됩니다.

        따라서 결과를 읽을 때는 본문과 PDF의 데이터 기준 및 한계 섹션을 같이 확인해야 합니다.
        """)

    with st.expander("Q: 데이터가 자동으로 저장되나요?"):
        st.markdown("""
        현재 거래 기록은 세션 동안만 저장됩니다.
        거래 복기 페이지에서 "내보내기"로 JSON으로 저장할 수 있습니다.
        """)

# ============= 푸터 =============
st.divider()
st.caption(f"마지막 업데이트: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

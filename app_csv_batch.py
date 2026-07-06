"""CSV 배치 분석 페이지 (메인 앱과 함께 사용)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import streamlit as st
import pandas as pd
from finsight.csv_analyzer import CSVAnalyzer

st.set_page_config(
    page_title="FinSight CSV 배치 분석",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("📊 FinSight CSV 배치 분석")
st.markdown("거래 내역이 담긴 CSV 파일을 업로드하면 자동으로 분석합니다.")

# ============= 사이드바 =============
with st.sidebar:
    st.header("ℹ️ CSV 형식 가이드")

    st.subheader("지원하는 컬럼")
    st.markdown("""
    **필수:**
    - 종목코드 (code, symbol, ticker)
    - 현재가 (current_price, price)

    **선택:**
    - 회사명 (company, name)
    - 의도 (action, type) - 매도/매수/분석
    - 평균취득가 (avg_price)
    - 투자기간 (period) - 내일/1주/1개월/3개월+
    - 관심사 (concern, question)
    """)

    st.subheader("예제")
    example_csv = """종목코드,회사명,의도,평균취득가,현재가,투자기간,관심사
005930,삼성전자,매도,72000,70000,1w,손실중인데더볼까팔까
000660,LG전자,매도,120000,115000,1m,손실관리
035420,네이버,매수,,70000,1w,진입신호확인"""

    st.code(example_csv, language="csv")

# ============= 메인 =============
tab1, tab2 = st.tabs(["📤 파일 업로드", "📋 결과"])

with tab1:
    st.subheader("CSV 파일 업로드")

    uploaded_file = st.file_uploader(
        "CSV 파일을 선택하세요",
        type=['csv'],
        help="컬럼 이름은 위의 가이드를 참고하세요"
    )

    if uploaded_file is not None:
        try:
            # CSV 읽기
            df = pd.read_csv(uploaded_file)

            st.success(f"✅ 파일 로드 완료: {len(df)}개 행")

            # 컬럼 미리보기
            with st.expander("📋 CSV 미리보기"):
                st.dataframe(df, use_container_width=True)

            # 컬럼 자동 감지
            analyzer = CSVAnalyzer()
            detected = analyzer.detect_columns(df)

            st.subheader("🔍 컬럼 자동 감지 결과")

            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.info(f"종목코드: {detected['symbol']}")
            with col2:
                st.info(f"현재가: {detected['current_price']}")
            with col3:
                st.info(f"평균취득가: {detected['avg_price']}")
            with col4:
                st.info(f"투자기간: {detected['period']}")

            col1, col2, col3 = st.columns(3)
            with col1:
                st.info(f"의도: {detected['action']}")
            with col2:
                st.info(f"회사명: {detected['company']}")
            with col3:
                st.info(f"관심사: {detected['concern']}")

            # 컬럼 매뉴얼 조정 (필요시)
            with st.expander("⚙️ 컬럼 수동 조정"):
                st.markdown("자동 감지가 틀렸다면 여기서 수정하세요:")

                col1, col2 = st.columns(2)
                with col1:
                    detected['symbol'] = st.selectbox(
                        "종목코드 컬럼",
                        [None] + list(df.columns),
                        index=list(df.columns).index(detected['symbol']) + 1 if detected['symbol'] else 0
                    )
                    detected['current_price'] = st.selectbox(
                        "현재가 컬럼",
                        [None] + list(df.columns),
                        index=list(df.columns).index(detected['current_price']) + 1 if detected['current_price'] else 0
                    )
                    detected['action'] = st.selectbox(
                        "의도 컬럼",
                        [None] + list(df.columns),
                        index=list(df.columns).index(detected['action']) + 1 if detected['action'] else 0
                    )

                with col2:
                    detected['company'] = st.selectbox(
                        "회사명 컬럼",
                        [None] + list(df.columns),
                        index=list(df.columns).index(detected['company']) + 1 if detected['company'] else 0
                    )
                    detected['avg_price'] = st.selectbox(
                        "평균취득가 컬럼",
                        [None] + list(df.columns),
                        index=list(df.columns).index(detected['avg_price']) + 1 if detected['avg_price'] else 0
                    )
                    detected['period'] = st.selectbox(
                        "투자기간 컬럼",
                        [None] + list(df.columns),
                        index=list(df.columns).index(detected['period']) + 1 if detected['period'] else 0
                    )

            # 분석 실행
            if st.button("🚀 배치 분석 시작", type="primary", use_container_width=True):
                with st.spinner("분석 중... (시간이 걸릴 수 있습니다)"):
                    results, errors = analyzer.analyze_csv(df, detected)

                # 결과 저장
                st.session_state['batch_results'] = results
                st.session_state['batch_errors'] = errors
                st.session_state['batch_df'] = df
                st.session_state['batch_mapping'] = detected

                st.success(f"✅ 분석 완료: {len(results)}개 성공, {len(errors)}개 오류")

                if errors:
                    st.warning("⚠️ 오류 발생:")
                    for error in errors:
                        st.error(f"  행 {error['row']}: {error['error']}")

                st.rerun()

        except Exception as e:
            st.error(f"❌ 파일 처리 오류: {e}")

with tab2:
    if 'batch_results' not in st.session_state or not st.session_state['batch_results']:
        st.info("📤 왼쪽 탭에서 CSV를 업로드하고 분석을 실행하세요.")
    else:
        results = st.session_state['batch_results']

        st.subheader(f"📊 분석 결과 ({len(results)}개 종목)")

        # 요약 테이블
        analyzer = CSVAnalyzer()
        summary_df = analyzer.export_results_to_dataframe(results)

        st.dataframe(summary_df, use_container_width=True, hide_index=True)

        # 상세 분석
        st.subheader("📝 상세 분석")

        for i, result in enumerate(results):
            with st.expander(
                f"**{i+1}. {result.user_context.action}** - {result.headline_summary[:50]}...",
                expanded=False
            ):
                col1, col2, col3, col4 = st.columns(4)

                with col1:
                    st.metric("기간", result.user_context.period)
                with col2:
                    st.metric("손익률", f"{result.user_context.pnl_pct:+.2f}%" if result.user_context.pnl_pct else "N/A")
                with col3:
                    st.metric("포지션", result.user_context.position_state or "N/A")
                with col4:
                    st.metric("우선신호", len(result.priority_signals))

                st.markdown(f"**헤드라인:** {result.headline_summary}")

                if result.priority_signals:
                    st.markdown("**주요 신호:**")
                    for sig in result.priority_signals[:3]:
                        st.caption(f"• {sig.signal_id}: {sig.interpretation} (중요도: {sig.importance_score:.0f})")

                if result.conflict_results:
                    st.markdown("**신호 충돌:**")
                    for conflict in result.conflict_results:
                        st.caption(f"• {conflict.conflict_type}: {conflict.user_explanation[:80]}...")

        # 다운로드 버튼
        st.divider()
        st.subheader("💾 결과 다운로드")

        # CSV로 내보내기
        csv_data = summary_df.to_csv(index=False, encoding='utf-8-sig')
        st.download_button(
            label="📥 결과를 CSV로 다운로드",
            data=csv_data,
            file_name="finsight_batch_results.csv",
            mime="text/csv"
        )

        # JSON으로 내보내기
        import json
        json_data = json.dumps(
            [
                {
                    'headline': r.headline_summary,
                    'position_state': r.user_context.position_state,
                    'pnl': r.user_context.pnl_pct,
                    'priority_signals': [s.signal_id for s in r.priority_signals],
                    'conflicts': [c.conflict_type for c in r.conflict_results],
                }
                for r in results
            ],
            ensure_ascii=False,
            indent=2
        )
        st.download_button(
            label="📥 상세 결과를 JSON으로 다운로드",
            data=json_data,
            file_name="finsight_batch_results.json",
            mime="application/json"
        )

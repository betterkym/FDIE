import sys
from pathlib import Path
import os
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import json

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from finsight.models import UserRequest
from finsight.engines.decision_engine import FinSightDecisionEngine
from finsight.presentation_reading import (
    checked_results,
    current_price_source_label,
    data_source_label,
    data_status_label,
    decision_criteria_brief,
    directional_read,
    market_mood_brief,
    pattern_basis_read,
    pattern_case_plain,
    signal_material_label,
    signal_name,
)
from finsight.stock_lookup import resolve_stock, stock_options
from finsight.utils import sort_by_importance, format_percentage

st.set_page_config(
    page_title="실시간 신호 모니터링",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("실시간 모니터링")
st.markdown(
    "여러 종목을 같은 기준으로 다시 읽어, 어느 종목에서 부담 신호나 완화 신호가 먼저 커지는지 보는 관찰 보드입니다."
)


def add_stock(symbol: str, company_name: str) -> None:
    st.session_state.monitored_stocks[symbol] = {
        "company_name": company_name,
        "added_at": datetime.now().isoformat(),
        "analyses": [],
    }


def signal_direction_icon(direction: str) -> str:
    if direction in {"bearish", "bearish_attention", "correction_risk", "event_risk"}:
        return "부담"
    if direction in {"bullish", "bullish_attention", "potential_bounce"}:
        return "완화"
    if direction == "mixed":
        return "혼재"
    return "제한"

# ============= 세션 상태 =============
if 'monitored_stocks' not in st.session_state:
    st.session_state.monitored_stocks = {}
if 'engine' not in st.session_state:
    st.session_state.engine = FinSightDecisionEngine()

# ============= 모니터링 설정 =============
with st.sidebar:
    st.header("모니터링 설정")

    # 모니터링할 종목 추가
    st.subheader("종목 추가")
    new_company = st.selectbox(
        "회사명",
        stock_options(),
        index=stock_options().index("삼성전자"),
        key="new_company",
        help="회사명만 선택하면 종목 코드는 자동으로 연결됩니다.",
    )
    with st.expander("종목코드 직접 지정", expanded=False):
        st.caption("자동 매칭이 맞지 않을 때만 사용합니다.")
        new_symbol = st.text_input("종목코드", max_chars=6, key="new_symbol")

    if st.button("추가", use_container_width=True):
        stock_match = resolve_stock(new_company, new_symbol)
        if stock_match:
            add_stock(stock_match.symbol, stock_match.company_name)
            st.success(f"{stock_match.company_name}({stock_match.symbol}) 추가됨")
            st.rerun()
        else:
            st.error("회사명을 종목코드로 연결하지 못했습니다. 직접 지정에서 6자리 종목코드를 입력해주세요.")

    st.divider()

    # 모니터링 중인 종목들
    st.subheader("모니터링 중인 종목")
    if st.session_state.monitored_stocks:
        for symbol, info in st.session_state.monitored_stocks.items():
            col1, col2 = st.columns([3, 1])
            with col1:
                st.caption(f"{symbol} - {info['company_name']}")
            with col2:
                if st.button("삭제", key=f"delete_{symbol}", help="삭제"):
                    del st.session_state.monitored_stocks[symbol]
                    st.rerun()
    else:
        st.info("종목을 추가하면 같은 기준으로 신호를 비교합니다.")

    st.divider()

    # 분석 옵션
    st.subheader("분석 옵션")
    monitoring_period = st.radio(
        "투자 기간",
        ["내일", "1주", "1개월", "3개월+"],
        horizontal=True
    )
    period_map = {"내일": "tomorrow", "1주": "1w", "1개월": "1m", "3개월+": "3m_plus"}
    period_code = period_map[monitoring_period]

    monitoring_action = st.radio(
        "분석 의도",
        ["매도 검토", "매수 검토"],
        horizontal=True
    )
    action_map = {"매도 검토": "sell", "매수 검토": "buy"}
    action_code = action_map[monitoring_action]

    # 자동 새로고침
    st.divider()
    auto_refresh = st.checkbox("자동 새로고침", value=False)
    if auto_refresh:
        refresh_interval = st.slider("새로고침 간격 (초)", 30, 300, 60)
        st.caption(f"매 {refresh_interval}초마다 새로고침")

# ============= 메인 대시보드 =============
if st.session_state.monitored_stocks:
    # 실시간 분석 실행
    st.info("이 화면은 자동매매가 아니라 신호 관찰 보드입니다. 각 종목의 현재 판독, 신호 성격, 충돌 여부를 같은 형식으로 비교합니다.")
    run_analysis = st.button("전체 종목 다시 읽기", type="primary", use_container_width=True)

    if run_analysis:
        with st.spinner("분석 중..."):
            for symbol, info in st.session_state.monitored_stocks.items():
                try:
                    request = UserRequest(
                        symbol=symbol,
                        company_name=info['company_name'],
                        action=action_code,
                        avg_price=None,
                        current_price=None,
                        period=period_code,
                        concern=None
                    )

                    result = st.session_state.engine.analyze(request)
                    all_signals = result.priority_signals + result.supporting_signals + result.reference_signals
                    top_signal = max(all_signals, key=lambda item: item.importance_score, default=None)
                    checked = checked_results(result, getattr(result, "next_checks", []) or None, 3)
                    mood = market_mood_brief(result)
                    data_status = result.data_source_status or {}
                    pattern = result.pattern_result
                    pattern_summary = ""
                    pattern_cases = []
                    if pattern is not None:
                        outcomes = pattern.outcomes or {}
                        pattern_summary = (
                            f"{pattern_basis_read(pattern)} "
                            f"{pattern.outcome_window_focus} 기준 분포는 상승 {outcomes.get('up_ratio', 0)}%, "
                            f"하락 {outcomes.get('down_ratio', 0)}%, 횡보 {outcomes.get('flat_ratio', 0)}%, "
                            f"평균 {float(outcomes.get('avg_return', 0) or 0):+.2f}%입니다."
                        )
                        pattern_cases = [
                            pattern_case_plain(case)
                            for case in (pattern.representative_cases or [])[:2]
                        ]

                    # 분석 결과 저장
                    analysis = {
                        "timestamp": datetime.now().isoformat(),
                        "headline": result.headline_summary,
                        "mood_title": mood.get("title"),
                        "directional_read": mood.get("lead") or directional_read(result),
                        "mood_lines": mood.get("lines", []),
                        "data_mode": data_source_label((result.data_quality or {}).get("source")),
                        "data_quality_score": data_status.get("global_quality_score"),
                        "data_quality_status": data_status_label(data_status.get("global_quality_status")),
                        "current_price_source": current_price_source_label((result.position_basis or {}).get("current_price_source")),
                        "conflict_count": len(result.conflict_results or []),
                        "priority_signals": [
                            {
                                "id": s.signal_id,
                                "name": signal_name(s.signal_id),
                                "importance": s.importance_score,
                                "quality": s.data_quality_score,
                                "quality_status": data_status_label(s.data_quality_status),
                                "direction": s.direction,
                                "direction_label": signal_direction_icon(s.direction),
                                "material": signal_material_label(s),
                                "evidence": " / ".join((s.evidence or [])[:2]),
                            }
                            for s in (all_signals or [])[:5]
                        ],
                        "top_signal": signal_name(top_signal.signal_id) if top_signal else "연결 신호 대기",
                        "top_material": signal_material_label(top_signal) if top_signal else "신호 성격 확인 중",
                        "checked": [
                            {
                                "headline": item.headline,
                                "detail": item.detail,
                                "tone": item.tone,
                            }
                            for item in checked
                        ],
                        "pattern_summary": pattern_summary,
                        "pattern_cases": pattern_cases,
                        "decision_criteria": decision_criteria_brief(result),
                        "primary_question": result.user_context.primary_question if result.user_context else "",
                    }

                    if "analyses" not in st.session_state.monitored_stocks[symbol]:
                        st.session_state.monitored_stocks[symbol]["analyses"] = []

                    st.session_state.monitored_stocks[symbol]["analyses"].append(analysis)

                except Exception as e:
                    st.warning(f"{symbol} 분석 실패: {str(e)}")

    # 신호 요약 대시보드
    st.divider()
    st.header("신호 요약")

    # 각 종목별 최신 분석 결과 표시
    cols = st.columns(min(3, len(st.session_state.monitored_stocks)))

    for idx, (symbol, info) in enumerate(st.session_state.monitored_stocks.items()):
        with cols[idx % 3]:
            with st.container(border=True):
                st.subheader(f"{info['company_name']}")
                st.caption(symbol)

                if info.get('analyses'):
                    latest = info['analyses'][-1]

                    # 시간 표시
                    timestamp = datetime.fromisoformat(latest['timestamp'])
                    st.caption(f"{timestamp.strftime('%H:%M:%S')} 기준")

                    # 핵심 요약
                    if latest.get("mood_title"):
                        st.markdown(f"**{latest['mood_title']}**")
                    st.markdown(f"**{latest.get('directional_read', latest['headline'])}**")
                    st.caption(f"핵심 신호: {latest.get('top_signal')} / {latest.get('top_material')}")
                    quality = latest.get("data_quality_score")
                    quality_text = f" · 품질 {float(quality):.0f}점" if quality is not None else ""
                    st.caption(
                        f"충돌 {latest.get('conflict_count', 0)}건 · 데이터 {latest.get('data_mode', '데이터 기준 확인 중')}"
                        f"{quality_text} · 현재가 {latest.get('current_price_source', '현재가 출처 확인 중')}"
                    )

                    # 우선 신호
                    if latest.get('priority_signals'):
                        st.markdown("**신호 성격**")
                        for sig in latest['priority_signals']:
                            quality = sig.get("quality")
                            quality_text = f" · 품질 {float(quality):.0f}점" if quality is not None else ""
                            st.caption(f"{sig['direction_label']} · {sig['name']} · {sig['material']} · 설명력 {sig['importance']:.0f}{quality_text}")
                else:
                    st.info("아직 판독 전입니다. 위의 '전체 종목 다시 읽기'를 눌러 현재 신호를 계산합니다.")

    # 상세 분석 탭
    st.divider()
    st.header("상세 분석")

    # 종목 선택
    selected_symbol = st.selectbox(
        "상세 분석할 종목 선택",
        list(st.session_state.monitored_stocks.keys()),
        format_func=lambda x: f"{x} - {st.session_state.monitored_stocks[x]['company_name']}"
    )

    if selected_symbol:
        selected_info = st.session_state.monitored_stocks[selected_symbol]

        # 분석 히스토리
        if selected_info.get('analyses'):
            st.subheader(f"{selected_symbol} 분석 히스토리")

            # 최신 분석 상세 표시
            latest_analysis = selected_info['analyses'][-1]
            col1, col2 = st.columns([2, 1])

            with col1:
                if latest_analysis.get("mood_title"):
                    st.markdown(f"**{latest_analysis['mood_title']}**")
                st.markdown(f"**현재 판독:** {latest_analysis.get('directional_read', latest_analysis['headline'])}")
            with col2:
                st.caption(f"분석 시간: {latest_analysis['timestamp'][:10]}")
                st.caption(f"충돌 {latest_analysis.get('conflict_count', 0)}건")
                quality = latest_analysis.get("data_quality_score")
                if quality is not None:
                    st.caption(f"데이터 품질 {float(quality):.0f}점 · {latest_analysis.get('data_quality_status', '상태 확인 중')}")

            # 신호 테이블
            if latest_analysis.get('priority_signals'):
                df_signals = pd.DataFrame(latest_analysis['priority_signals'])
                st.dataframe(
                    df_signals,
                    use_container_width=True,
                    column_config={
                        "id": "신호 ID",
                        "name": "신호",
                        "importance": st.column_config.NumberColumn("중요도", format="%.0f"),
                        "direction_label": "판독",
                        "material": "신호 성격",
                        "evidence": "근거",
                    }
                )
            if latest_analysis.get("checked"):
                st.markdown("**FinSight가 읽은 결과**")
                for item in latest_analysis["checked"]:
                    st.markdown(f"- **{item['headline']}**: {item['detail']}")

            if latest_analysis.get("pattern_summary"):
                st.markdown("**과거 패턴은 이렇게 읽습니다**")
                st.markdown(latest_analysis["pattern_summary"])
                for case in latest_analysis.get("pattern_cases", []):
                    st.markdown(f"- {case}")

            if latest_analysis.get("decision_criteria"):
                st.markdown("**선택 가능한 판단 기준**")
                st.caption("A/B/C는 순위가 아니라 같은 종목을 다르게 읽는 기준입니다.")
                for criteria in latest_analysis["decision_criteria"]:
                    with st.expander(f"{criteria['label']} · {criteria['title']}"):
                        st.markdown(criteria["description"])
                        if criteria.get("checked"):
                            st.markdown("**현재 데이터로 읽힌 결과**")
                            for item in criteria["checked"]:
                                st.markdown(f"- **{item['headline']}**: {item['detail']}")
                        if criteria.get("risks"):
                            st.markdown("**놓치기 쉬운 지점**")
                            for item in criteria["risks"]:
                                st.markdown(f"- {item}")

            # 과거 분석 비교
            if len(selected_info['analyses']) > 1:
                with st.expander("분석 히스토리 비교"):
                    history_data = {
                        "시간": [
                            datetime.fromisoformat(a['timestamp']).strftime("%H:%M:%S")
                            for a in selected_info['analyses'][-10:]
                        ],
                        "주요 신호": [
                            f"{len(a.get('priority_signals', []))}개"
                            for a in selected_info['analyses'][-10:]
                        ]
                    }
                    df_history = pd.DataFrame(history_data)
                    st.dataframe(df_history, use_container_width=True, hide_index=True)

        else:
            st.info("아직 분석 결과가 없습니다. '전체 종목 다시 읽기'를 클릭하면 현재 판독이 생성됩니다.")

else:
    st.markdown(
        """
        ### 이 화면에서 하는 일
        - 관심 종목을 여러 개 올려두고 같은 기준으로 다시 읽습니다.
        - 각 종목의 현재 판독이 부담, 완화, 혼재 중 어디에 가까운지 보여줍니다.
        - 신호 성격을 악재성 부담, 호재성 완화, 반등 단서처럼 바로 분류합니다.
        - 실시간 가격 예측이나 자동매매가 아니라, 오늘 먼저 읽어야 할 종목을 좁히는 화면입니다.
        """
    )
    col1, col2 = st.columns([1, 1])
    with col1:
        st.markdown("**처음이면 삼성전자 샘플로 바로 확인할 수 있습니다.**")
        if st.button("삼성전자 샘플 올리기", type="primary", use_container_width=True):
            add_stock("005930", "삼성전자")
            st.rerun()
    with col2:
        st.info("왼쪽에서 회사명만 선택해도 종목코드는 자동으로 연결됩니다.")

# ============= 푸터 =============
st.divider()
st.caption("여러 종목을 동시에 모니터링하고 신호 성격을 비교할 수 있습니다.")

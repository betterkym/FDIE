import sys
from pathlib import Path
import os
import streamlit as st
import pandas as pd
from datetime import datetime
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

st.set_page_config(
    page_title="포트폴리오 분석",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("포트폴리오 신호 점검")
st.markdown("**왜 내가 사면 떨어지고, 팔면 오를까요?**")
st.markdown(
    "보유 종목별 손익과 현재 신호를 같은 기준으로 읽어, 내 포지션 이후 가격·수급·뉴스가 어떻게 엇갈렸는지 구분합니다."
)


def add_sample_portfolio() -> None:
    if any(item["symbol"] == "005930" for item in st.session_state.portfolio):
        return
    current_price = 70000.0
    avg_price = 72000.0
    quantity = 100
    st.session_state.portfolio.append({
        "id": len(st.session_state.portfolio) + 1,
        "symbol": "005930",
        "company_name": "삼성전자",
        "quantity": quantity,
        "avg_price": avg_price,
        "current_price": current_price,
        "pnl": (current_price - avg_price) * quantity,
        "pnl_pct": ((current_price - avg_price) / avg_price) * 100,
        "market_value": current_price * quantity,
        "analysis": None,
    })


def refresh_holding_values(holding: dict, current_price: float | int | None) -> None:
    if current_price in (None, 0):
        return
    current = float(current_price)
    quantity = float(holding.get("quantity") or 0)
    avg_price = float(holding.get("avg_price") or 0)
    holding["current_price"] = current
    holding["market_value"] = current * quantity
    holding["pnl"] = (current - avg_price) * quantity if avg_price else 0.0
    holding["pnl_pct"] = ((current - avg_price) / avg_price) * 100 if avg_price else 0.0

# ============= 세션 상태 =============
if 'portfolio' not in st.session_state:
    st.session_state.portfolio = []
if 'engine' not in st.session_state:
    st.session_state.engine = FinSightDecisionEngine()

# ============= 포트폴리오 추가 =============
with st.sidebar:
    st.header("포트폴리오 종목 추가")

    port_company = st.selectbox(
        "회사명",
        stock_options(),
        index=stock_options().index("삼성전자"),
        key="port_company",
        help="회사명만 선택하면 종목 코드는 자동으로 연결됩니다.",
    )
    with st.expander("종목코드 직접 지정", expanded=False):
        st.caption("자동 매칭이 맞지 않을 때만 사용합니다.")
        port_symbol = st.text_input("종목코드", max_chars=6, key="port_symbol")

    col1, col2 = st.columns(2)
    with col1:
        port_qty = st.number_input("보유수량", value=100, step=1, key="port_qty")
    with col2:
        port_avg_price = st.number_input("평균취득가", value=70000.0, step=1000.0, key="port_avg_price")

    port_current_price = st.number_input("현재가", value=70000.0, step=1000.0, key="port_current")

    if st.button("추가", use_container_width=True, type="primary"):
        stock_match = resolve_stock(port_company, port_symbol)
        if stock_match:
            holding = {
                "id": len(st.session_state.portfolio) + 1,
                "symbol": stock_match.symbol,
                "company_name": stock_match.company_name,
                "quantity": port_qty,
                "avg_price": port_avg_price,
                "current_price": port_current_price,
                "pnl": (port_current_price - port_avg_price) * port_qty,
                "pnl_pct": ((port_current_price - port_avg_price) / port_avg_price) * 100,
                "market_value": port_current_price * port_qty,
                "analysis": None
            }
            st.session_state.portfolio.append(holding)
            st.success(f"{stock_match.company_name} 추가됨")
            st.rerun()
        else:
            st.error("회사명을 종목코드로 연결하지 못했습니다. 직접 지정에서 6자리 종목코드를 입력해주세요.")

    st.divider()

    st.subheader("포트폴리오")
    if st.session_state.portfolio:
        for holding in st.session_state.portfolio:
            col1, col2 = st.columns([3, 1])
            with col1:
                st.caption(f"{holding['symbol']} - {holding['company_name']}")
            with col2:
                if st.button("삭제", key=f"delete_{holding['id']}", help="삭제"):
                    st.session_state.portfolio = [h for h in st.session_state.portfolio if h['id'] != holding['id']]
                    st.rerun()
    else:
        st.info("포트폴리오가 비어있습니다")

# ============= 메인 콘텐츠 =============
if st.session_state.portfolio:
    # 포트폴리오 요약
    st.header("포트폴리오 요약")

    total_market_value = sum(h['market_value'] for h in st.session_state.portfolio)
    total_pnl = sum(h['pnl'] for h in st.session_state.portfolio)
    total_pnl_pct = (total_pnl / (total_market_value - total_pnl)) * 100 if (total_market_value - total_pnl) > 0 else 0

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("보유 종목", len(st.session_state.portfolio))
    with col2:
        st.metric("평가액", f"₩{int(total_market_value):,}")
    with col3:
        st.metric("총 손익", f"₩{int(total_pnl):,}")
    with col4:
        st.metric("수익률", f"{total_pnl_pct:+.2f}%")

    st.divider()

    # 종목별 상세
    st.header("종목별 상세")

    # 테이블
    portfolio_data = []
    for h in st.session_state.portfolio:
        portfolio_data.append({
            "종목": f"{h['symbol']}",
            "회사명": h['company_name'],
            "수량": f"{int(h['quantity']):,}",
            "평균가": f"₩{int(h['avg_price']):,}",
            "현재가": f"₩{int(h['current_price']):,}",
            "평가액": f"₩{int(h['market_value']):,}",
            "손익": f"₩{int(h['pnl']):,}",
            "수익률": float(h['pnl_pct'])
        })

    df_portfolio = pd.DataFrame(portfolio_data)
    st.dataframe(
        df_portfolio,
        use_container_width=True,
        hide_index=True,
        column_config={
            "수익률": st.column_config.ProgressColumn(
                "수익률",
                min_value=-20.0,
                max_value=20.0,
                format="%.1f%%"
            )
        }
    )

    st.divider()

    # 신호 분석
    st.header("신호 점검")

    col1, col2 = st.columns([3, 1])
    with col1:
        analysis_period = st.radio(
            "분석 기간",
            ["내일", "1주", "1개월", "3개월+"],
            horizontal=True
        )
        period_map = {"내일": "tomorrow", "1주": "1w", "1개월": "1m", "3개월+": "3m_plus"}
    with col2:
        pass

    run_analysis = st.button("전체 보유 종목 다시 읽기", type="primary", use_container_width=True)

    if run_analysis:
        with st.spinner("분석 중..."):
            for i, holding in enumerate(st.session_state.portfolio):
                try:
                    request = UserRequest(
                        symbol=holding['symbol'],
                        company_name=holding['company_name'],
                        action="sell",  # 보유 중인 종목 분석
                        avg_price=holding['avg_price'],
                        current_price=None,
                        period=period_map[analysis_period],
                        concern=None
                    )

                    engine = FinSightDecisionEngine()
                    result = engine.analyze(request)
                    market_current = (result.position_basis or {}).get("current_price")
                    refresh_holding_values(st.session_state.portfolio[i], market_current)
                    all_signals = result.priority_signals + result.supporting_signals + result.reference_signals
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

                    st.session_state.portfolio[i]['analysis'] = {
                        "headline": result.headline_summary,
                        "mood_title": mood.get("title"),
                        "directional_read": mood.get("lead") or directional_read(result),
                        "conflict_count": len(result.conflict_results or []),
                        "data_mode": data_source_label((result.data_quality or {}).get("source")),
                        "data_quality_score": data_status.get("global_quality_score"),
                        "data_quality_status": data_status_label(data_status.get("global_quality_status")),
                        "current_price_source": current_price_source_label((result.position_basis or {}).get("current_price_source")),
                        "priority_signals": [
                            {
                                "id": s.signal_id,
                                "name": signal_name(s.signal_id),
                                "importance": s.importance_score,
                                "quality": s.data_quality_score,
                                "quality_status": data_status_label(s.data_quality_status),
                                "direction": s.direction,
                                "material": signal_material_label(s),
                                "evidence": " / ".join((s.evidence or [])[:2]),
                                "interpretation": s.interpretation,
                            }
                            for s in all_signals[:5]
                        ],
                        "checked": [
                            {"headline": item.headline, "detail": item.detail, "tone": item.tone}
                            for item in checked
                        ],
                        "pattern_summary": pattern_summary,
                        "pattern_cases": pattern_cases,
                        "decision_criteria": decision_criteria_brief(result),
                    }

                except Exception as e:
                    st.warning(f"{holding['symbol']} 분석 실패: {str(e)}")

        st.success("분석 완료")
        st.rerun()

    st.divider()

    # 신호 요약 그리드
    st.subheader("신호 요약")

    # 신호가 분석된 항목들만 표시
    analyzed = [h for h in st.session_state.portfolio if h.get('analysis')]

    if analyzed:
        cols = st.columns(min(3, len(analyzed)))

        for idx, holding in enumerate(analyzed):
            with cols[idx % 3]:
                with st.container(border=True):
                    st.subheader(f"{holding['symbol']}")
                    st.caption(holding['company_name'])

                    analysis = holding['analysis']
                    if analysis.get("mood_title"):
                        st.markdown(f"**{analysis['mood_title']}**")
                    st.markdown(f"{analysis.get('directional_read', analysis['headline'])}")
                    quality = analysis.get("data_quality_score")
                    quality_text = f" · 품질 {float(quality):.0f}점" if quality is not None else ""
                    st.caption(
                        f"충돌 {analysis.get('conflict_count', 0)}건 · 데이터 {analysis.get('data_mode', '데이터 기준 확인 중')}"
                        f"{quality_text} · 현재가 {analysis.get('current_price_source', '현재가 출처 확인 중')}"
                    )

                    if analysis.get('priority_signals'):
                        st.markdown("**신호 성격**")
                        for sig in analysis['priority_signals'][:2]:
                            quality = sig.get("quality")
                            quality_text = f" · 품질 {float(quality):.0f}점" if quality is not None else ""
                            st.caption(f"{sig['name']} · {sig['material']} · 설명력 {sig['importance']:.0f}{quality_text}")

    else:
        st.info("아직 신호 점검 전입니다. '전체 보유 종목 다시 읽기'를 누르면 종목별 판독이 생성됩니다.")

    st.divider()

    # 상세 분석
    st.header("상세 분석")

    if analyzed:
        selected_idx = st.selectbox(
            "종목 선택",
            range(len(st.session_state.portfolio)),
            format_func=lambda i: f"{st.session_state.portfolio[i]['symbol']} - {st.session_state.portfolio[i]['company_name']}"
        )

        holding = st.session_state.portfolio[selected_idx]

        # 포지션 정보
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("현재가", f"₩{int(holding['current_price']):,}")
        with col2:
            st.metric("보유수량", f"{int(holding['quantity'])}")
        with col3:
            st.metric("평가액", f"₩{int(holding['market_value']):,}")
        with col4:
            st.metric("수익률", f"{holding['pnl_pct']:+.2f}%")

        if holding.get('analysis'):
            st.divider()
            analysis = holding['analysis']

            col1, col2 = st.columns(2)
            with col1:
                if analysis.get("mood_title"):
                    st.markdown(f"**{analysis['mood_title']}**")
                st.markdown(f"**현재 판독:** {analysis.get('directional_read', analysis['headline'])}")
            with col2:
                quality = analysis.get("data_quality_score")
                if quality is not None:
                    st.metric("데이터 품질", f"{float(quality):.0f}점", analysis.get("data_quality_status", ""))

            if analysis.get('priority_signals'):
                st.markdown("**주요 신호:**")
                for sig in analysis['priority_signals']:
                    with st.expander(f"{sig['name']} · {sig['material']}"):
                        st.markdown(f"**설명력:** {sig['importance']:.0f}")
                        if sig.get("quality") is not None:
                            st.markdown(f"**데이터 품질:** {float(sig['quality']):.0f}점 · {data_status_label(sig.get('quality_status'))}")
                        st.markdown(f"**근거:** {sig.get('evidence') or '연결된 근거를 확인하는 중입니다.'}")
                        st.markdown(f"**해석:** {sig['interpretation']}")
            if analysis.get("checked"):
                st.markdown("**FinSight가 읽은 결과**")
                for item in analysis["checked"]:
                    st.markdown(f"- **{item['headline']}**: {item['detail']}")
            if analysis.get("pattern_summary"):
                st.markdown("**과거 패턴은 이렇게 읽습니다**")
                st.markdown(analysis["pattern_summary"])
                for case in analysis.get("pattern_cases", []):
                    st.markdown(f"- {case}")

            if analysis.get("decision_criteria"):
                st.markdown("**선택 가능한 판단 기준**")
                st.caption("A/B/C는 순위가 아니라 같은 종목을 다르게 읽는 기준입니다.")
                for criteria in analysis["decision_criteria"]:
                    with st.expander(f"{criteria['label']} · {criteria['title']}"):
                        st.markdown(criteria["description"])
                        if criteria.get("rationale"):
                            st.markdown("**이 기준이 보는 근거**")
                            for item in criteria["rationale"]:
                                st.markdown(f"- {item}")
                        if criteria.get("checked"):
                            st.markdown("**현재 데이터로 읽힌 결과**")
                            for item in criteria["checked"]:
                                st.markdown(f"- **{item['headline']}**: {item['detail']}")
                        if criteria.get("risks"):
                            st.markdown("**놓치기 쉬운 지점**")
                            for item in criteria["risks"]:
                                st.markdown(f"- {item}")

        else:
            st.info("이 종목은 아직 분석되지 않았습니다")

else:
    st.markdown(
        """
        ### 이 화면에서 하는 일
        - 보유 종목을 같은 기준으로 다시 읽어 어느 쪽에 부담이 몰리는지 봅니다.
        - 종목별 손익률과 신호 성격을 함께 놓고, 포트폴리오 안의 취약 구간을 찾습니다.
        - 신호를 악재성 부담, 호재성 완화, 반등 단서로 나눠 보여줍니다.
        - 포트폴리오 비중 조절을 지시하는 화면이 아니라, 현재 보유 종목의 신호 구조를 정리하는 화면입니다.
        """
    )
    if st.button("삼성전자 예시 포트폴리오 불러오기", type="primary", use_container_width=True):
        add_sample_portfolio()
        st.rerun()

# ============= 푸터 =============
st.divider()
st.caption("보유 종목의 손익과 신호 성격을 같은 기준으로 비교합니다.")

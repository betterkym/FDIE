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
    page_title="거래 복기",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("거래 복기")
st.markdown("**왜 내가 사면 떨어지고, 팔면 오를까요?**")
st.markdown(
    "이미 한 거래를 다시 읽어, 진입 이후 어떤 신호가 생각과 다르게 움직였고 지금 어떤 해석으로 남았는지 정리합니다."
)


def add_sample_trade() -> None:
    st.session_state.trades.append({
        "id": len(st.session_state.trades) + 1,
        "symbol": "005930",
        "company_name": "삼성전자",
        "type": "매수",
        "date": "2026-06-24",
        "price": 72000.0,
        "current_price": 70000.0,
        "pnl": -2000.0,
        "pnl_pct": -2.78,
        "concern": "손실 중인데 더 볼까 팔까",
        "analysis": None,
        "added_at": datetime.now().isoformat(),
    })

# ============= 세션 상태 =============
if 'trades' not in st.session_state:
    st.session_state.trades = []
if 'engine' not in st.session_state:
    st.session_state.engine = FinSightDecisionEngine()

# ============= 거래 기록 입력 =============
with st.sidebar:
    st.header("거래 기록 추가")

    company_name = st.selectbox(
        "회사명",
        stock_options(),
        index=stock_options().index("삼성전자"),
        help="회사명만 선택하면 종목 코드는 자동으로 연결됩니다.",
    )
    with st.expander("종목코드 직접 지정", expanded=False):
        st.caption("자동 매칭이 맞지 않을 때만 사용합니다.")
        symbol = st.text_input("종목 코드", max_chars=6)

    col1, col2 = st.columns(2)
    with col1:
        trade_type = st.radio("거래 유형", ["매수", "매도"], horizontal=True)
    with col2:
        trade_date = st.date_input("거래 날짜")

    col1, col2 = st.columns(2)
    with col1:
        trade_price = st.number_input("거래 가격", value=70000.0, step=1000.0)
    with col2:
        current_price = st.number_input("현재가", value=70000.0, step=1000.0)

    pnl = current_price - trade_price
    pnl_pct = (pnl / trade_price) * 100

    col1, col2 = st.columns(2)
    with col1:
        st.metric("손익", f"₩{int(pnl):,}")
    with col2:
        st.metric("손익률", f"{pnl_pct:+.2f}%")

    concern = st.text_area(
        "거래 당시 생각/고민",
        placeholder="거래할 때 어떻게 생각했는지 기술하세요",
        height=100
    )

    if st.button("거래 기록 추가", type="primary", use_container_width=True):
        stock_match = resolve_stock(company_name, symbol)
        if stock_match:
            trade_record = {
                "id": len(st.session_state.trades) + 1,
                "symbol": stock_match.symbol,
                "company_name": stock_match.company_name,
                "type": "매수" if trade_type == "매수" else "매도",
                "date": trade_date.isoformat(),
                "price": trade_price,
                "current_price": current_price,
                "pnl": pnl,
                "pnl_pct": pnl_pct,
                "concern": concern,
                "analysis": None,
                "added_at": datetime.now().isoformat()
            }
            st.session_state.trades.append(trade_record)
            st.success("거래 기록이 추가되었습니다")
            st.rerun()
        else:
            st.error("회사명을 종목코드로 연결하지 못했습니다. 직접 지정에서 6자리 종목코드를 입력해주세요.")

# ============= 메인 콘텐츠 =============
if st.session_state.trades:
    # 거래 목록 탭
    tab1, tab2, tab3 = st.tabs(["거래 목록", "상세 복기", "복기 통계"])

    with tab1:
        st.header("거래 목록")

        # 거래 테이블
        trade_data = []
        for trade in st.session_state.trades:
            trade_data.append({
                "ID": trade['id'],
                "종목": f"{trade['symbol']} ({trade['company_name']})",
                "유형": trade['type'],
                "거래일": trade['date'],
                "거래가": f"₩{int(trade['price']):,}",
                "현재가": f"₩{int(trade['current_price']):,}",
                "손익": f"₩{int(trade['pnl']):,}",
                "손익률": float(trade['pnl_pct'])
            })

        df_trades = pd.DataFrame(trade_data)
        st.dataframe(
            df_trades,
            use_container_width=True,
            hide_index=True,
            column_config={
                "손익률": st.column_config.ProgressColumn(
                    "손익률",
                    min_value=-20.0,
                    max_value=20.0,
                    format="%.1f%%"
                )
            }
        )

    with tab2:
        st.header("거래 복기")

        # 거래 선택
        selected_trade_id = st.selectbox(
            "분석할 거래 선택",
            [f"#{t['id']}: {t['symbol']} ({t['type']}) - {t['date']}" for t in st.session_state.trades],
            key="selected_trade"
        )

        # 선택된 거래 인덱스 찾기
        selected_idx = int(selected_trade_id.split(":")[0].replace("#", "")) - 1
        trade = st.session_state.trades[selected_idx]

        # 거래 정보 표시
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("종목", f"{trade['symbol']}")
        with col2:
            st.metric("거래 유형", trade['type'])
        with col3:
            st.metric("거래 날짜", trade['date'])
        with col4:
            st.metric("수익률", f"{trade['pnl_pct']:+.2f}%")

        # 거래 당시 생각
        st.subheader("거래 당시 생각")
        if trade['concern']:
            st.markdown(f"> {trade['concern']}")
        else:
            st.info("기록된 생각이 없습니다")

        # 신호 분석 실행
        st.divider()
        st.subheader("신호 복기")

        if st.button("신호 복기 실행", type="primary", use_container_width=True):
            with st.spinner("분석 중..."):
                try:
                    request = UserRequest(
                        symbol=trade['symbol'],
                        company_name=trade['company_name'],
                        action="analysis",
                        avg_price=trade['price'],
                        current_price=trade['current_price'],
                        period="1w",  # 기본값
                        concern=trade['concern']
                    )

                    result = st.session_state.engine.analyze(request)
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

                    # 분석 결과 저장
                    st.session_state.trades[selected_idx]['analysis'] = {
                        "headline": result.headline_summary,
                        "mood_title": mood.get("title"),
                        "directional_read": mood.get("lead") or directional_read(result),
                        "mood_lines": mood.get("lines", []),
                        "timestamp": datetime.now().isoformat(),
                        "data_quality_score": data_status.get("global_quality_score"),
                        "data_quality_status": data_status_label(data_status.get("global_quality_status")),
                        "current_price_source": current_price_source_label((result.position_basis or {}).get("current_price_source")),
                        "signals": [
                            {
                                "id": sig.signal_id,
                                "name": signal_name(sig.signal_id),
                                "importance": sig.importance_score,
                                "quality": sig.data_quality_score,
                                "quality_status": sig.data_quality_status,
                                "direction": sig.direction,
                                "material": signal_material_label(sig),
                                "evidence": " / ".join((sig.evidence or [])[:2]),
                                "interpretation": sig.interpretation,
                            }
                            for sig in all_signals[:6]
                        ],
                        "checked": [
                            {
                                "headline": item.headline,
                                "detail": item.detail,
                                "tone": item.tone,
                            }
                            for item in checked
                        ],
                        "position_basis": result.position_basis,
                        "data_limitations": result.data_limitations,
                        "explanation": result.explanation,
                        "pattern_summary": pattern_summary,
                        "pattern_cases": pattern_cases,
                        "decision_criteria": decision_criteria_brief(result),
                    }

                    st.success("복기 완료")
                    st.rerun()

                except Exception as e:
                    st.error(f"분석 실패: {str(e)}")

        # 분석 결과 표시
        if trade.get('analysis'):
            analysis = trade['analysis']
            st.markdown("### 복기 결과")
            if analysis.get("mood_title"):
                st.markdown(f"**{analysis['mood_title']}**")
            st.info(analysis.get("directional_read", analysis['headline']))
            quality = analysis.get("data_quality_score")
            if quality is not None:
                st.caption(
                    f"데이터 품질 {float(quality):.0f}점 · {analysis.get('data_quality_status', '상태 확인 중')} "
                    f"· 현재가 {analysis.get('current_price_source', '현재가 출처 확인 중')}"
                )

            if analysis.get("mood_lines"):
                st.markdown("**복기 관점에서 읽은 현재 흐름**")
                for line in analysis["mood_lines"][:4]:
                    st.markdown(f"- {line}")

            if analysis.get("checked"):
                st.markdown("**FinSight가 읽은 결과**")
                for item in analysis["checked"]:
                    st.markdown(f"- **{item['headline']}**: {item['detail']}")

            # 신호 테이블
            if analysis.get('signals'):
                signal_data = []
                for sig in analysis['signals'][:5]:
                    signal_data.append({
                        "신호": sig["name"],
                        "신호 성격": sig["material"],
                        "설명력": f"{sig['importance']:.0f}",
                        "데이터 품질": "" if sig.get("quality") is None else f"{float(sig['quality']):.0f}",
                        "근거": sig["evidence"],
                        "해석": sig["interpretation"][:90] + "..."
                    })

                df_signals = pd.DataFrame(signal_data)
                st.dataframe(df_signals, use_container_width=True, hide_index=True)

            if analysis.get("pattern_summary"):
                st.markdown("**과거 패턴은 이렇게 읽습니다**")
                st.markdown(analysis["pattern_summary"])
                for case in analysis.get("pattern_cases", []):
                    st.markdown(f"- {case}")

            if analysis.get("decision_criteria"):
                st.markdown("**선택 가능한 판단 기준**")
                st.caption("A/B/C는 순위가 아니라 같은 거래를 다르게 복기하는 기준입니다.")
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

            # 분석 요약
            with st.expander("분석 논리"):
                if analysis.get('explanation'):
                    explanation = analysis['explanation']
                    st.write(explanation.get("core_explanation") or explanation.get("priority_reasoning") or "분석 논리 정보가 제한적입니다.")
                if analysis.get("data_limitations"):
                    st.caption(" / ".join(analysis["data_limitations"][:3]))

    with tab3:
        st.header("복기 통계")

        # 기본 통계
        col1, col2, col3, col4 = st.columns(4)

        total_trades = len(st.session_state.trades)
        total_pnl = sum(t['pnl'] for t in st.session_state.trades)
        avg_pnl_pct = sum(t['pnl_pct'] for t in st.session_state.trades) / total_trades if total_trades > 0 else 0
        profit_trade_ratio = len([t for t in st.session_state.trades if t['pnl'] > 0]) / total_trades * 100 if total_trades > 0 else 0

        with col1:
            st.metric("총 거래 수", total_trades)
        with col2:
            st.metric("총 손익", f"₩{int(total_pnl):,}")
        with col3:
            st.metric("평균 수익률", f"{avg_pnl_pct:+.2f}%")
        with col4:
            st.metric("수익 거래 비중", f"{profit_trade_ratio:.1f}%")

        st.divider()

        # 유형별 분석
        col1, col2 = st.columns(2)

        with col1:
            st.subheader("거래 유형별 분석")
            buy_trades = [t for t in st.session_state.trades if t['type'] == '매수']
            sell_trades = [t for t in st.session_state.trades if t['type'] == '매도']

            if buy_trades:
                buy_pnl = sum(t['pnl'] for t in buy_trades)
                buy_avg = sum(t['pnl_pct'] for t in buy_trades) / len(buy_trades)
                st.metric("매수 거래", len(buy_trades), delta=f"₩{int(buy_pnl):,}")
                st.caption(f"평균: {buy_avg:+.2f}%")

            if sell_trades:
                sell_pnl = sum(t['pnl'] for t in sell_trades)
                sell_avg = sum(t['pnl_pct'] for t in sell_trades) / len(sell_trades)
                st.metric("매도 거래", len(sell_trades), delta=f"₩{int(sell_pnl):,}")
                st.caption(f"평균: {sell_avg:+.2f}%")

        with col2:
            st.subheader("최고/최저 거래")
            if st.session_state.trades:
                best_trade = max(st.session_state.trades, key=lambda x: x['pnl'])
                worst_trade = min(st.session_state.trades, key=lambda x: x['pnl'])

                st.markdown(f"""
                **최고 수익 거래**
                - {best_trade['symbol']} ({best_trade['company_name']})
                - 수익: ₩{int(best_trade['pnl']):,} ({best_trade['pnl_pct']:+.2f}%)

                **최대 손실 거래**
                - {worst_trade['symbol']} ({worst_trade['company_name']})
                - 손실: ₩{int(worst_trade['pnl']):,} ({worst_trade['pnl_pct']:+.2f}%)
                """)

else:
    st.markdown(
        """
        ### 이 화면에서 하는 일
        - 매수가, 현재가, 거래 당시 고민을 넣고 그 거래를 다시 읽습니다.
        - 손익 자체보다 어떤 신호가 포지션을 흔들었는지 분리합니다.
        - 외국인 수급, 가격 위치, 뉴스·공시가 악재성 부담인지 호재성 완화인지 정리합니다.
        - 잘했다/못했다 판정을 내리는 화면이 아니라, 다음 거래에서 반복할 기준과 줄일 실수를 찾는 화면입니다.
        """
    )
    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("삼성전자 예시 거래 불러오기", type="primary", use_container_width=True):
            add_sample_trade()
            st.rerun()
    with col2:
        st.info("왼쪽에서 실제 거래를 직접 입력하면 같은 형식으로 복기할 수 있습니다.")

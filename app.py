import html
import os
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import streamlit as st

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass

from finsight.engines.decision_engine import FinSightDecisionEngine
from finsight.models import DecisionCriteria, ScoredSignal, UserRequest
from finsight.presentation_reading import checked_results as build_checked_results
from finsight.presentation_reading import flow_assessment_brief as build_flow_assessment_brief
from finsight.presentation_reading import market_mood_brief as build_market_mood_brief
from finsight.presentation_reading import official_disclosure_brief as build_official_disclosure_brief
from finsight.presentation_reading import pattern_basis_read as build_pattern_basis_read
from finsight.presentation_reading import pattern_case_lines as build_pattern_case_lines
from finsight.presentation_reading import pattern_case_title as build_pattern_case_title
from finsight.presentation_reading import signal_material_label
from finsight.presentation_reading import signal_reading as build_signal_reading
from finsight.presentation_reading import situation_brief as build_situation_brief
from finsight.report_builder import generate_decision_pdf
from finsight.stock_lookup import resolve_stock, stock_options


st.set_page_config(
    page_title="Financial Decision Interpretation Intelligence",
    layout="wide",
    initial_sidebar_state="expanded",
)


ACTION_LABELS = {
    "sell": "매도 검토",
    "buy": "매수 검토",
    "analysis": "거래 후 분석",
}

PERIOD_LABELS = {
    "tomorrow": "내일",
    "1d": "내일",
    "1w": "1주",
    "1m": "1개월",
    "3m_plus": "3개월 이상",
}

POSITION_LABELS = {
    "strong_profit": "큰 수익 구간",
    "profit": "수익 구간",
    "near_break_even": "손익분기 근처",
    "loss": "손실 구간",
    "large_loss": "큰 손실 구간",
}

RISK_MODE_LABELS = {
    "loss_control": "손실 관리",
    "profit_protection": "수익 보호",
    "entry_timing": "진입 검토",
    "post_trade_learning": "거래 복기",
}

DECISION_GOAL_LABELS = {
    "exit_or_hold": "이탈/보유 기준 확인",
    "hold_or_sell": "수익 보호 기준 확인",
    "entry_confirmation": "진입 조건 확인",
    "learning": "사후 원인 복기",
}

SIGNAL_NAMES = {
    "PRICE_001": "손익 상태",
    "PRICE_002": "52주 가격 위치",
    "PRICE_003": "지지선/저항선",
    "FLOW_001": "외국인 수급",
    "FLOW_002": "기관 수급",
    "FLOW_003": "수급 주체 괴리",
    "TECH_001": "이동평균 정렬",
    "TECH_003": "RSI 구간",
    "DISC_001": "최근 공시",
    "DISC_003": "예정 공시",
    "NEWS_002": "뉴스 반영도",
    "PATT_001": "과거 유사 신호 분포",
}

DIRECTION_LABELS = {
    "bullish": ("개선 쪽", "positive"),
    "bearish": ("하방 부담", "negative"),
    "neutral": ("영향 제한", "neutral"),
    "mixed": ("혼재", "neutral"),
    "potential_bounce": ("반등 단서", "positive"),
    "correction_risk": ("조정 부담", "negative"),
    "event_risk": ("이벤트 부담", "watch"),
    "bullish_attention": ("긍정 재료 주의", "positive"),
    "bearish_attention": ("부정 재료 주의", "negative"),
}


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value))


def inject_css() -> None:
    st.markdown(
        """
        <style>
        :root {
            --fs-ink: #1f2733;
            --fs-muted: #647081;
            --fs-line: #d8dee8;
            --fs-bg: #f5f6f8;
            --fs-panel: #ffffff;
            --fs-teal: #287c7a;
            --fs-amber: #a86500;
            --fs-red: #b23b45;
            --fs-green: #2c7a4b;
            --fs-blue: #3d5a80;
            --fs-navy: #202a37;
            --fs-cream: #fbfaf6;
            /* Data-Safe v1.1: 리스크/참고는 강한 적/주황 대신 중립 회색 */
            --fs-gray: #8a93a0;
        }
        html, body, [data-testid="stAppViewContainer"] {
            background: var(--fs-bg);
        }
        .block-container {
            padding-top: 1.35rem;
            padding-bottom: 4rem;
            max-width: 1240px;
        }
        div[data-testid="stSidebar"] {
            background: #ffffff;
            border-right: 1px solid var(--fs-line);
        }
        div[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
            font-size: 13px;
            line-height: 1.55;
        }
        h1, h2, h3 {
            letter-spacing: 0;
            color: var(--fs-ink);
        }
        h2, h3 {
            margin-top: 1.8rem;
        }
        .fs-topbar {
            background: var(--fs-navy);
            border: 1px solid #303a49;
            border-radius: 8px;
            padding: 26px 28px;
            margin-bottom: 18px;
            color: #ffffff;
            position: relative;
            overflow: hidden;
        }
        .fs-topbar::after {
            content: "";
            position: absolute;
            right: 0;
            top: 0;
            width: 38%;
            height: 100%;
            background:
                linear-gradient(135deg, rgba(40,124,122,.28), rgba(255,255,255,0)),
                repeating-linear-gradient(90deg, rgba(255,255,255,.08), rgba(255,255,255,.08) 1px, transparent 1px, transparent 54px);
            pointer-events: none;
        }
        .fs-topbar-content {
            position: relative;
            z-index: 1;
            max-width: 820px;
        }
        .fs-brand {
            font-size: 14px;
            font-weight: 800;
            color: #8dd3ce;
            text-transform: uppercase;
            letter-spacing: .04em;
        }
        .fs-title {
            font-size: 34px;
            line-height: 1.22;
            font-weight: 800;
            color: #ffffff;
            margin-top: 4px;
        }
        .fs-subtitle {
            color: #d3dae4;
            font-size: 15px;
            margin-top: 8px;
            max-width: 780px;
            line-height: 1.7;
        }
        .fs-user-question {
            color: #ffffff;
            font-size: 18px;
            font-weight: 760;
            margin-top: 14px;
            line-height: 1.45;
        }
        .fs-user-question-note {
            color: #b8c6d8;
            font-size: 14px;
            margin-top: 4px;
            line-height: 1.6;
        }
        .fs-card {
            background: var(--fs-panel);
            border: 1px solid var(--fs-line);
            border-radius: 8px;
            padding: 18px;
            margin-bottom: 14px;
        }
        /* 주요(primary) 강조는 녹색만 사용한다 */
        .fs-card-strong {
            border-left: 4px solid var(--fs-green);
        }
        /* 리스크/경고/참고는 중립 회색 — 행동을 종용하는 적/주황을 쓰지 않는다 */
        .fs-card-warning {
            border-left: 4px solid var(--fs-gray);
        }
        .fs-card-danger {
            border-left: 4px solid var(--fs-gray);
        }
        .fs-card-reference {
            border-left: 4px solid var(--fs-gray);
        }
        .fs-report-cover {
            display: grid;
            grid-template-columns: minmax(0, 1.35fr) minmax(280px, .65fr);
            gap: 18px;
            align-items: stretch;
            margin-bottom: 16px;
        }
        .fs-cover-main {
            background: #ffffff;
            border: 1px solid var(--fs-line);
            border-radius: 8px;
            padding: 24px;
        }
        .fs-cover-side {
            background: var(--fs-cream);
            border: 1px solid #e6dfcc;
            border-radius: 8px;
            padding: 18px;
        }
        .fs-cover-title {
            color: var(--fs-ink);
            font-size: 29px;
            line-height: 1.24;
            font-weight: 840;
            margin-top: 6px;
        }
        .fs-flow-assessment {
            border: 1px solid var(--fs-line);
            border-left: 4px solid var(--fs-teal);
            border-radius: 8px;
            padding: 14px 16px;
            margin: 16px 0 14px;
            background: #fbfcfd;
        }
        .fs-flow-assessment.negative,
        .fs-flow-assessment.mixed,
        .fs-flow-assessment.watch {
            border-left-color: var(--fs-gray);
        }
        .fs-flow-title {
            color: var(--fs-ink);
            font-size: 20px;
            font-weight: 840;
            line-height: 1.35;
            margin-top: 2px;
        }
        .fs-flow-line {
            color: var(--fs-ink);
            font-size: 15px;
            line-height: 1.65;
            margin-top: 7px;
        }
        .fs-flow-why {
            color: var(--fs-muted);
            font-size: 13px;
            line-height: 1.55;
            margin-top: 6px;
        }
        .fs-reading-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px;
            margin: 12px 0 16px;
        }
        .fs-reading-step {
            background: #ffffff;
            border: 1px solid var(--fs-line);
            border-radius: 8px;
            padding: 16px;
            min-height: 150px;
        }
        .fs-section {
            background: #ffffff;
            border: 1px solid var(--fs-line);
            border-radius: 8px;
            padding: 20px;
            margin: 14px 0;
        }
        .fs-executive-grid {
            display: grid;
            grid-template-columns: 1fr;
            gap: 14px;
            margin: 14px 0 16px;
        }
        .fs-brief-panel {
            background: #ffffff;
            border: 1px solid var(--fs-line);
            border-radius: 8px;
            padding: 22px;
        }
        .fs-focus-panel {
            background: #f7fbfa;
            border: 1px solid #cfe3df;
            border-radius: 8px;
            padding: 22px;
        }
        .fs-brief-title {
            color: var(--fs-ink);
            font-size: 24px;
            line-height: 1.32;
            font-weight: 840;
            margin-bottom: 10px;
        }
        .fs-position-tape {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 8px;
            margin-top: 16px;
        }
        .fs-metric {
            border-top: 2px solid #d8dee8;
            padding-top: 10px;
            min-height: 74px;
        }
        .fs-metric-value {
            color: var(--fs-ink);
            font-size: 18px;
            font-weight: 820;
            line-height: 1.25;
            word-break: keep-all;
        }
        .fs-check-row {
            display: grid;
            grid-template-columns: 28px minmax(0, 1fr);
            gap: 10px;
            padding: 10px 0;
            border-bottom: 1px solid #dbe7e4;
        }
        .fs-check-row:last-child {
            border-bottom: 0;
        }
        .fs-check-num {
            width: 26px;
            height: 26px;
            border-radius: 50%;
            background: var(--fs-teal);
            color: #ffffff;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 12px;
            font-weight: 850;
        }
        .fs-check-headline {
            color: var(--fs-ink);
            font-size: 14px;
            font-weight: 820;
            line-height: 1.35;
            margin-bottom: 4px;
        }
        .fs-check-detail {
            color: #343b46;
            font-size: 13px;
            line-height: 1.58;
        }
        .fs-lens-row {
            border: 1px solid #dbe7e4;
            background: #f8fbfa;
            border-radius: 8px;
            padding: 12px 14px;
            margin: 8px 0;
            color: #24313a;
            font-size: 13px;
            line-height: 1.62;
        }
        .fs-source-row {
            color: var(--fs-muted);
            font-size: 12px;
            line-height: 1.55;
            margin: 5px 0;
        }
        .fs-warning-line {
            border-left: 3px solid var(--fs-gray);
            padding-left: 10px;
            margin-top: 12px;
            color: var(--fs-muted);
            font-size: 13px;
            line-height: 1.55;
        }
        .fs-section-head {
            display: flex;
            justify-content: space-between;
            gap: 14px;
            align-items: flex-start;
            border-bottom: 1px solid var(--fs-line);
            padding-bottom: 12px;
            margin-bottom: 14px;
        }
        .fs-section-title {
            color: var(--fs-ink);
            font-size: 20px;
            line-height: 1.3;
            font-weight: 820;
        }
        .fs-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
        }
        .fs-table th {
            text-align: left;
            color: var(--fs-muted);
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: .03em;
            border-bottom: 1px solid var(--fs-line);
            padding: 9px 8px;
        }
        .fs-table td {
            border-bottom: 1px solid #edf0f5;
            padding: 10px 8px;
            vertical-align: top;
            color: #343b46;
            line-height: 1.55;
        }
        .fs-timeline {
            display: grid;
            grid-template-columns: 34px minmax(0, 1fr);
            gap: 10px;
            margin-top: 12px;
        }
        .fs-step-num {
            width: 28px;
            height: 28px;
            border-radius: 50%;
            background: var(--fs-navy);
            color: #ffffff;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 12px;
            font-weight: 800;
        }
        .fs-step-body {
            border-bottom: 1px solid #edf0f5;
            padding-bottom: 12px;
            margin-bottom: 4px;
        }
        .fs-label {
            color: var(--fs-muted);
            font-size: 12px;
            font-weight: 700;
            letter-spacing: .04em;
            text-transform: uppercase;
            margin-bottom: 8px;
        }
        .fs-value {
            color: var(--fs-ink);
            font-size: 18px;
            font-weight: 760;
            line-height: 1.35;
        }
        .fs-body {
            color: #343b46;
            font-size: 14px;
            line-height: 1.62;
            word-break: keep-all;
            overflow-wrap: anywhere;
        }
        .fs-lede {
            color: #2d3541;
            font-size: 15px;
            line-height: 1.78;
            margin-top: 10px;
        }
        .fs-muted {
            color: var(--fs-muted);
            font-size: 13px;
            line-height: 1.6;
        }
        .fs-badge-row {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-top: 12px;
        }
        .fs-badge {
            display: inline-flex;
            align-items: center;
            border: 1px solid var(--fs-line);
            border-radius: 6px;
            padding: 5px 10px;
            color: #394150;
            background: #fbfcfe;
            font-size: 12px;
            font-weight: 700;
            white-space: nowrap;
        }
        .fs-badge.positive {
            color: var(--fs-green);
            border-color: #b8dcc8;
            background: #f4fbf7;
        }
        .fs-badge.negative {
            color: var(--fs-red);
            border-color: #e6bcc2;
            background: #fff7f8;
        }
        .fs-badge.watch {
            color: var(--fs-amber);
            border-color: #e6ceaa;
            background: #fffaf0;
        }
        .fs-badge.neutral {
            color: var(--fs-blue);
            border-color: #c8d3e4;
            background: #f7f9fc;
        }
        .fs-tooltip {
            position: relative;
            display: inline-flex;
        }
        .fs-tooltip-content {
            visibility: hidden;
            opacity: 0;
            position: absolute;
            z-index: 20;
            left: 0;
            top: calc(100% + 8px);
            width: min(360px, 72vw);
            background: #202a37;
            color: #ffffff;
            border: 1px solid #303a49;
            border-radius: 8px;
            padding: 12px 14px;
            font-size: 12px;
            line-height: 1.55;
            font-weight: 500;
            box-shadow: 0 12px 32px rgba(24, 32, 45, .24);
            white-space: normal;
        }
        .fs-tooltip:hover .fs-tooltip-content {
            visibility: visible;
            opacity: 1;
        }
        .fs-tooltip-content b {
            color: #8dd3ce;
        }
        .fs-score {
            font-size: 26px;
            font-weight: 800;
            color: var(--fs-ink);
            line-height: 1;
        }
        .fs-score-caption {
            color: var(--fs-muted);
            font-size: 12px;
            margin-top: 6px;
        }
        .fs-list {
            margin: 8px 0 0 0;
            padding-left: 18px;
            color: #343b46;
            font-size: 14px;
            line-height: 1.55;
            word-break: keep-all;
            overflow-wrap: anywhere;
        }
        .fs-divider {
            height: 1px;
            background: var(--fs-line);
            margin: 18px 0;
        }
        .fs-mini-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 10px;
        }
        .fs-mini-cell {
            border: 1px solid var(--fs-line);
            border-radius: 8px;
            padding: 12px;
            background: #fbfcfe;
        }
        .fs-pill-note {
            border: 1px solid #e8d7ae;
            background: #fffaf0;
            color: #604100;
            border-radius: 8px;
            padding: 12px 14px;
            font-size: 13px;
            line-height: 1.55;
        }
        .stButton > button {
            border-radius: 8px;
            min-height: 42px;
            font-weight: 800;
        }
        .stDownloadButton > button {
            border-radius: 8px;
            min-height: 44px;
            font-weight: 850;
        }
        @media (max-width: 900px) {
            .fs-report-cover,
            .fs-reading-grid,
            .fs-executive-grid,
            .fs-position-tape {
                grid-template-columns: 1fr;
            }
            .fs-section-head {
                display: block;
            }
            .fs-title {
                font-size: 28px;
            }
        }
        /* ---- 결과 탭: 한 화면 과부하 방지용 분할 네비게이션 ---- */
        div[data-testid="stTabs"] {
            margin-top: 6px;
        }
        div[data-testid="stTabs"] [data-baseweb="tab-list"] {
            gap: 6px;
            background: #ffffff;
            border: 1px solid var(--fs-line);
            border-radius: 10px;
            padding: 6px;
            position: sticky;
            top: 0;
            z-index: 20;
        }
        div[data-testid="stTabs"] [data-baseweb="tab"] {
            height: 44px;
            border-radius: 8px;
            padding: 0 18px;
            font-size: 14.5px;
            font-weight: 700;
            color: var(--fs-muted);
            background: transparent;
        }
        div[data-testid="stTabs"] [data-baseweb="tab"]:hover {
            background: var(--fs-bg);
            color: var(--fs-ink);
        }
        div[data-testid="stTabs"] [aria-selected="true"] {
            background: var(--fs-navy) !important;
            color: #ffffff !important;
        }
        div[data-testid="stTabs"] [data-baseweb="tab-highlight"],
        div[data-testid="stTabs"] [data-baseweb="tab-border"] {
            display: none;
        }
        div[data-testid="stTabs"] [data-baseweb="tab-panel"] {
            padding-top: 14px;
        }
        /* ---- A/B/C 검토 기준 비교 매트릭스 ---- */
        .fs-criteria-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 13.5px;
        }
        .fs-criteria-table th,
        .fs-criteria-table td {
            border: 1px solid var(--fs-line);
            padding: 9px 11px;
            vertical-align: top;
            text-align: left;
            /* 한글을 어절 단위로 줄바꿈해 짧게 끊기는 현상을 줄인다 */
            word-break: keep-all;
            overflow-wrap: anywhere;
        }
        .fs-criteria-table thead th {
            background: var(--fs-navy);
            color: #ffffff;
            font-weight: 700;
            font-size: 14px;
            line-height: 1.4;
        }
        .fs-criteria-table thead th.fs-ct-aspect {
            background: transparent;
            border: none;
        }
        .fs-ct-tag {
            display: inline-block;
            background: var(--fs-green);
            color: #ffffff;
            border-radius: 5px;
            padding: 1px 8px;
            margin-right: 7px;
            font-weight: 800;
            font-size: 12px;
            vertical-align: middle;
        }
        .fs-ct-aspect {
            background: var(--fs-cream);
            color: var(--fs-ink);
            font-weight: 700;
            width: 66px;
            white-space: nowrap;
            font-size: 12.5px;
        }
        .fs-ct-desc {
            color: var(--fs-ink);
            line-height: 1.48;
        }
        .fs-ct-list {
            margin: 0;
            padding-left: 15px;
        }
        .fs-ct-list li {
            margin: 2px 0;
            line-height: 1.45;
            color: var(--fs-ink);
        }
        .fs-ct-result {
            border-left: 3px solid var(--fs-teal);
            padding-left: 9px;
            margin: 6px 0;
            color: var(--fs-ink);
            line-height: 1.5;
        }
        .fs-ct-result b {
            color: var(--fs-teal);
            font-weight: 800;
        }
        .fs-criteria-table tbody tr:nth-child(even) td {
            background: #fbfcfd;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def topbar(data_label: str) -> None:
    st.markdown(
        f"""
        <div class="fs-topbar">
            <div class="fs-topbar-content">
                <div class="fs-brand">FinSight</div>
                <div class="fs-title">Financial Decision Interpretation Intelligence</div>
                <div class="fs-subtitle">
                    개인 투자 상황 및 포지션 맞춤형 시그널 브리핑
                </div>
                <div class="fs-user-question">왜 내가 사면 떨어지고, 팔면 오를까요?</div>
                <div class="fs-user-question-note">
                    매수·매도 순간의 감이 아니라, 내 포지션 이후 가격·수급·뉴스가 어떻게 엇갈렸는지 다시 읽습니다.
                </div>
                <div class="fs-badge-row">
                    <span class="fs-badge">데이터: {esc(data_label)}</span>
                    <span class="fs-badge">판단 보조</span>
                    <span class="fs-badge">정보 제공</span>
                    <span class="fs-badge">PDF 리포트</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def label_for(mapping: dict, value: str | None, fallback: str = "미정의") -> str:
    if value is None:
        return fallback
    return mapping.get(value, value)


def signal_name(signal_id: str) -> str:
    return SIGNAL_NAMES.get(signal_id, signal_id)


def source_label(value: object) -> str:
    text = str(value or "").lower()
    if "live_first_hybrid" in text and "fallback" in text:
        return "실시간 우선 + 보완 데이터"
    if "mock" in text and "fallback" in text:
        return "샘플 데이터 + 보완 데이터"
    if "live_first_hybrid" in text:
        return "실시간 우선"
    if "hybrid" in text:
        return "혼합 데이터"
    if "mock" in text:
        return "샘플 데이터"
    if "live" in text:
        return "실시간"
    return str(value or "미정의")


def direction_badge(direction: str) -> str:
    label, tone = DIRECTION_LABELS.get(direction, (direction, "neutral"))
    return f'<span class="fs-badge {tone}">{esc(label)}</span>'


def tooltip_badge(label: str, tooltip: str, tone: str = "") -> str:
    tone_class = f" {tone}" if tone else ""
    return (
        '<span class="fs-tooltip">'
        f'<span class="fs-badge{tone_class}">{esc(label)}</span>'
        f'<span class="fs-tooltip-content">{esc(tooltip)}</span>'
        '</span>'
    )


def compact_text(value: str | None, limit: int = 210) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def fmt_price(value: object) -> str:
    if value is None or value == "":
        return "미입력"
    try:
        return f"{float(value):,.0f}원"
    except (TypeError, ValueError):
        return str(value)


def fmt_pct(value: object) -> str:
    if value is None or value == "":
        return "미정의"
    try:
        return f"{float(value):+.2f}%"
    except (TypeError, ValueError):
        return str(value)


def fmt_days(value: object, empty: str = "미입력") -> str:
    if value is None or value == "":
        return empty
    return f"{value}일"


def timing_quality_label(value: str | None) -> str:
    return {
        "complete": "체결일·시간 입력",
        "date_only": "체결일 기준",
        "price_only": "가격 기준",
        "missing": "입력 부족",
    }.get(value or "", "입력 부족")


def check_rows(items: list[str], limit: int = 3) -> str:
    selected = items[:limit] if items else ["핵심 신호의 최신 데이터부터 다시 확인"]
    return "".join(
        "<div class='fs-check-row'>"
        f"<span class='fs-check-num'>{index}</span>"
        f"<div class='fs-body'>{esc(item)}</div>"
        "</div>"
        for index, item in enumerate(selected, start=1)
    )


def checked_result_rows(result, items: list[str] | None = None, limit: int = 3) -> str:
    checked = build_checked_results(result, items, limit)
    return "".join(
        "<div class='fs-check-row'>"
        f"<span class='fs-check-num'>{index}</span>"
        "<div>"
        f"<div class='fs-check-headline'>{tooltip_badge(item.headline, item.tooltip, item.tone)}</div>"
        f"<div class='fs-check-detail'>{esc(item.detail)}</div>"
        "</div>"
        "</div>"
        for index, item in enumerate(checked, start=1)
    )


def paragraphs_html(items: list[str]) -> str:
    return "".join(f"<p>{esc(item)}</p>" for item in items if item)


def pattern_case_rows(cases: list[dict], limit: int = 3) -> str:
    if not cases:
        return (
            "<div class='fs-muted'>현재 패턴 DB에는 사례 원문이 붙어 있지 않아 "
            "분포와 신호 조합까지만 표시합니다.</div>"
        )
    rows = []
    for case in cases[:limit]:
        detail_html = "".join(
            f"<div class='fs-body'>{esc(line)}</div>"
            for line in build_pattern_case_lines(case)
        )
        rows.append(
            "<div class='fs-card fs-card-reference' style='margin-bottom:10px;'>"
            f"<div class='fs-label'>{esc(build_pattern_case_title(case))}</div>"
            f"{detail_html}"
            "</div>"
        )
    return "".join(rows)


def conflict_type_label(conflict_type: str) -> str:
    return {
        "rsi_oversold_vs_flow_negative": "RSI 반등 신호 대 외국인 매도",
        "negative_news_already_reflected": "부정 뉴스 대 가격 반영",
        "foreign_sell_vs_institution_buy": "외국인 매도 대 기관 매수",
    }.get(conflict_type, conflict_type)


def severity_label(severity: str) -> str:
    return {
        "high": "높음",
        "medium": "중간",
        "low": "낮음",
    }.get(str(severity).lower(), severity)


def conflict_severity_tooltip(conflict) -> str:
    class_label = {
        "real_conflict": "실제 충돌",
        "weak_conflict": "약한 충돌",
        "false_conflict": "시간차 신호",
    }.get(getattr(conflict, "conflict_class", ""), getattr(conflict, "conflict_class", ""))
    adjustment_reasons = [
        str(item.get("reason", ""))
        for item in (getattr(conflict, "adjustments", []) or [])
        if isinstance(item, dict) and item.get("reason")
    ]
    criteria = list(getattr(conflict, "decision_criteria", []) or [])[:2]
    parts = [
        f"강도 근거: {severity_label(getattr(conflict, 'conflict_severity', ''))}",
        f"분류: {class_label}" if class_label else "",
        f"핵심 신호로 둔 이유: {getattr(conflict, 'why_dominant', '')}",
        f"조정 근거: {' / '.join(adjustment_reasons[:2])}" if adjustment_reasons else "",
        f"읽은 항목: {' / '.join(criteria)}" if criteria else "",
    ]
    return " ".join(part for part in parts if part)


def severity_badge(conflict) -> str:
    severity = str(getattr(conflict, "conflict_severity", ""))
    tone = {
        "high": "negative",
        "medium": "watch",
        "low": "neutral",
    }.get(severity.lower(), "neutral")
    tooltip = conflict_severity_tooltip(conflict)
    return (
        '<span class="fs-tooltip">'
        f'<span class="fs-badge {tone}">충돌 강도: {esc(severity_label(severity))}</span>'
        f'<span class="fs-tooltip-content"><b>강도 산정 근거</b><br>{esc(tooltip)}</span>'
        '</span>'
    )


def top_signal_tooltip(signal: ScoredSignal | None, reasoning: str = "") -> str:
    if signal is None:
        return "표시할 중심 신호가 충분하지 않습니다."
    base = (
        f"설명력 {signal.importance_score:.0f}점. "
        f"강도 {signal.strength_score:.0f}, 최신성 {signal.freshness_score:.0f}, "
        f"신뢰도 {signal.reliability_score:.0f}, 기간 적합도 {signal.time_fit_score:.0f}을 함께 봅니다."
    )
    if reasoning:
        return f"{base} {reasoning}"
    return f"{base} {signal.interpretation}"


def data_tooltip(result) -> str:
    status = getattr(result, "data_source_status", {}) or {}
    live = status.get("live_sources_used") or []
    fallback = status.get("fallback_sources_used") or []
    quality = status.get("global_quality_score")
    bits = []
    if quality is not None:
        bits.append(f"품질 점수 {round(float(quality))}점")
    if live:
        bits.append("실시간 반영: " + ", ".join(live[:4]))
    if fallback:
        bits.append("보완 데이터: " + ", ".join(fallback[:4]))
    warnings = status.get("warnings") or []
    if warnings:
        bits.append("주의: " + " / ".join(warnings[:2]))
    return " ".join(bits) or "데이터 품질 정보가 제한적입니다."


def dataset_label(dataset: str) -> str:
    return {
        "price": "가격",
        "flow": "수급",
        "technical": "기술지표",
        "disclosure": "공시",
        "news": "뉴스",
        "pattern": "패턴 DB",
    }.get(dataset, dataset)


def quality_status_label(status: str) -> str:
    return {
        "ok": "정상",
        "stale": "후행",
        "partial": "일부 제한",
        "no_data": "정상 응답·데이터 없음",
        "unavailable": "조회 실패",
        "invalid": "검증 실패",
        "degraded": "품질 저하",
    }.get(status, status)


def quality_score_tooltip(status: dict) -> str:
    quality = status.get("global_quality_score")
    dataset_quality = status.get("dataset_quality") or {}
    lines = []
    if quality is not None:
        lines.append(f"전체 품질 {round(float(quality), 1)}점은 사용 가능한 데이터셋 품질 점수의 평균입니다.")
    lines.append("데이터셋 점수 산식: 완성도 30%, 최신성 25%, 스키마 검증 20%, 교차 검증 10%, 소스 신뢰도 15%.")
    for dataset, item in dataset_quality.items():
        score = item.get("quality_score", 0)
        parts = (
            f"{dataset_label(dataset)} {round(float(score), 1)}점"
            f"({quality_status_label(str(item.get('quality_status', '')))}, {item.get('source', 'source')})"
            f": 완성도 {item.get('completeness_score', 0)}, 최신성 {item.get('freshness_score', 0)}, "
            f"스키마 {item.get('schema_validity_score', 0)}, 교차 {item.get('cross_source_consistency_score', 0)}, "
            f"소스 {item.get('source_reliability_score', 0)}"
        )
        if item.get("data_date"):
            parts += f", 기준일 {item.get('data_date')}"
        if item.get("reason"):
            parts += f", 사유 {item.get('reason')}"
        warnings = item.get("warnings") or []
        if warnings:
            parts += f", 주의 {' / '.join(str(w) for w in warnings[:2])}"
        lines.append(parts)
    warnings = status.get("warnings") or []
    if warnings:
        lines.append("전체 주의: " + " / ".join(str(w) for w in warnings[:3]))
    return " ".join(lines)


def quality_dataset_rows(status: dict) -> str:
    dataset_quality = status.get("dataset_quality") or {}
    if not dataset_quality:
        return "<div class='fs-muted'>데이터셋별 점수 정보가 아직 연결되지 않았습니다.</div>"
    rows = []
    for dataset, item in dataset_quality.items():
        score = round(float(item.get("quality_score", 0)), 1)
        tooltip = quality_score_tooltip({"global_quality_score": score, "dataset_quality": {dataset: item}})
        rows.append(
            "<div class='fs-check-row'>"
            f"<span class='fs-check-num'>{esc(dataset_label(dataset)[:2])}</span>"
            "<div>"
            f"<div class='fs-check-headline'>{tooltip_badge(f'{score:g}점 · {dataset_label(dataset)}', tooltip)}</div>"
            f"<div class='fs-check-detail'>{esc(quality_status_label(str(item.get('quality_status', ''))))} · "
            f"{esc(item.get('source', 'source'))}"
            f"{' · 기준일 ' + esc(item.get('data_date')) if item.get('data_date') else ''}</div>"
            "</div>"
            "</div>"
        )
    return "".join(rows)


def stock_status_brief(result) -> dict[str, object]:
    brief = build_situation_brief(result)
    mood = build_market_mood_brief(result)
    badges = [
        (label, value, "현재 산출된 종합 신호를 같은 기준으로 묶어 계산한 값입니다.")
        for label, value in mood.get("badges", brief["badges"])
    ]
    return {
        "title": mood.get("title") or brief["title"],
        "summary": mood.get("lead") or brief["lead"],
        "lines": mood.get("lines") or brief["lines"],
        "badges": badges,
    }


def render_stock_status_brief(result) -> None:
    brief = stock_status_brief(result)
    badge_html = "".join(
        tooltip_badge(f"{label}: {value}", tooltip)
        for label, value, tooltip in brief["badges"]
    )
    st.markdown(
        f"""
        <div class="fs-section">
            <div class="fs-section-head">
                <div>
                    <div class="fs-label">종목 현황</div>
                    <div class="fs-section-title">{esc(brief["title"])}</div>
                </div>
                <span class="fs-badge">종합 브리핑</span>
            </div>
            <div class="fs-body">{esc(brief["summary"])}</div>
            <div class="fs-body" style="margin-top:10px;">{paragraphs_html(brief.get("lines", []))}</div>
            <div class="fs-badge-row">{badge_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_stock_profile_brief(result) -> None:
    brief = getattr(result, "stock_profile_brief", {}) or {}
    if not brief:
        return

    tags = brief.get("tags") or []
    tag_html = "".join(f"<span class='fs-badge neutral'>{esc(tag)}</span>" for tag in tags)
    trait_items = brief.get("traits") or []
    pattern_items = brief.get("pattern_notes") or []
    gap_items = brief.get("data_gaps") or []
    signal_map = brief.get("signal_map") or []
    trait_html = paragraphs_html(trait_items[:5])
    pattern_html = paragraphs_html(pattern_items[:3])
    gap_html = "".join(f"<div class='fs-warning-line'>{esc(item)}</div>" for item in gap_items[:3])
    signal_map_html = "".join(
        "<div class='fs-check-row'>"
        f"<span class='fs-check-num'>{index}</span>"
        "<div>"
        f"<div class='fs-check-title'>{esc(item.get('layer', '신호'))}</div>"
        f"<div class='fs-check-detail'>{esc(item.get('signals', ''))}</div>"
        f"<div class='fs-muted'>{esc(item.get('reading', ''))}</div>"
        "</div>"
        "</div>"
        for index, item in enumerate(signal_map[:4], start=1)
    )

    st.markdown(
        f"""
        <div class="fs-section">
            <div class="fs-section-head">
                <div>
                    <div class="fs-label">종목 브리핑</div>
                    <div class="fs-section-title">{esc(brief.get("title", "종목을 먼저 이렇게 읽습니다"))}</div>
                </div>
                <span class="fs-badge">데이터 기반 성격 읽기</span>
            </div>
            <div class="fs-body">{esc(brief.get("lead", ""))}</div>
            <div class="fs-badge-row">{tag_html}</div>
            <div class="fs-divider"></div>
            <div class="fs-reading-grid">
                <div class="fs-reading-step">
                    <div class="fs-label">지금 움직이는 축</div>
                    <div class="fs-body">{esc(brief.get("current_driver", ""))}</div>
                </div>
                <div class="fs-reading-step">
                    <div class="fs-label">읽는 포인트</div>
                    <div class="fs-body">{trait_html}</div>
                </div>
                <div class="fs-reading-step">
                    <div class="fs-label">유사 사례에서 보이는 결</div>
                    <div class="fs-body">{pattern_html}</div>
                </div>
            </div>
            <div class="fs-divider"></div>
            <div class="fs-label">신호 맵</div>
            {signal_map_html}
            {gap_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_official_disclosure_brief(result) -> None:
    brief = build_official_disclosure_brief(result)
    if not brief:
        return
    badge_html = "".join(
        tooltip_badge(f"{label}: {value}", tooltip, "neutral")
        for label, value, tooltip in brief["badges"]
    )
    st.markdown(
        f"""
        <div class="fs-section">
            <div class="fs-section-head">
                <div>
                    <div class="fs-label">공식 공시 기준</div>
                    <div class="fs-section-title">{esc(brief["title"])}</div>
                </div>
                <span class="fs-badge">DART/공시 데이터</span>
            </div>
            <div class="fs-body">
                {paragraphs_html(brief["lines"])}
            </div>
            <div class="fs-badge-row">{badge_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_market_detail_brief(result) -> None:
    brief = getattr(result, "market_detail_brief", {}) or {}
    bullets = brief.get("bullets") or []
    lens_items = brief.get("analyst_lens") or []
    source_items = brief.get("source_readiness") or []
    if not bullets and not lens_items:
        return
    lens_html = ""
    if lens_items:
        lens_rows = "".join(f"<div class='fs-lens-row'>{esc(item)}</div>" for item in lens_items[:5])
        lens_html = f"""
            <div class="fs-label">먼저 읽힌 구조</div>
            {lens_rows}
            <div class="fs-divider"></div>
        """
    bullet_html = "".join(
        "<div class='fs-check-row'>"
        f"<span class='fs-check-num'>{index}</span>"
        "<div>"
        f"<div class='fs-check-detail'>{esc(item)}</div>"
        "</div>"
        "</div>"
        for index, item in enumerate(bullets[:8], start=1)
    )
    gaps = brief.get("data_gaps") or []
    gap_html = "".join(f"<div class='fs-warning-line'>{esc(item)}</div>" for item in gaps[:2])
    source_html = ""
    if source_items:
        source_rows = "".join(f"<div class='fs-source-row'>{esc(item)}</div>" for item in source_items[:3])
        source_html = f"""
            <div class="fs-divider"></div>
            <div class="fs-label">데이터 준비 상태</div>
            {source_rows}
        """
    st.markdown(
        f"""
        <div class="fs-section">
            <div class="fs-section-head">
                <div>
                    <div class="fs-label">상황 디테일</div>
                    <div class="fs-section-title">{esc(brief.get("title", "현재 상황 상세"))}</div>
                </div>
                <span class="fs-badge">원천 데이터 재가공</span>
            </div>
            <div class="fs-body">{esc(brief.get("summary", ""))}</div>
            <div class="fs-divider"></div>
            {lens_html}
            {bullet_html}
            {gap_html}
            {source_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def signal_rank_rows(signals: list[ScoredSignal]) -> str:
    rows = []
    for index, signal in enumerate(signals, start=1):
        label, tone = DIRECTION_LABELS.get(signal.direction, (signal.direction, "neutral"))
        reading = build_signal_reading(signal)
        material = signal_material_label(signal)
        rows.append(
            "<tr>"
            f"<td>{index}</td>"
            f"<td><b>{esc(signal_name(signal.signal_id))}</b><br><span class='fs-muted'>{esc(signal.signal_id)}</span></td>"
            f"<td><span class='fs-badge {tone}'>{esc(label)}</span><br><span class='fs-muted'>{esc(material)}</span></td>"
            f"<td><b>{signal.importance_score:.0f}</b><br><span class='fs-muted'>강도 {signal.strength_score:.0f} · 최신성 {signal.freshness_score:.0f}</span></td>"
            f"<td>{esc(compact_text(reading, 420))}</td>"
            "</tr>"
        )
    return "".join(rows)


def list_items(items: list[str], limit: int = 4) -> str:
    selected = items[:limit]
    if not selected:
        selected = ["핵심 신호의 최신 데이터 반영 상태"]
    return "".join(f"<li>{esc(item)}</li>" for item in selected)


def signal_card(signal: ScoredSignal, accent: str = "reference") -> None:
    priority_tip = top_signal_tooltip(signal)
    reading = build_signal_reading(signal)
    st.markdown(
        f"""
        <div class="fs-card fs-card-{accent}">
            <div class="fs-label">{esc(signal.signal_id)} · {esc(signal.category)}</div>
            <div class="fs-value">{esc(signal_name(signal.signal_id))}</div>
            <div class="fs-badge-row">
                {direction_badge(signal.direction)}
                {tooltip_badge(signal_material_label(signal), "이 신호가 현재 해석에서 악재성 부담, 호재성 완화, 반등 단서, 혼재 중 어디에 가까운지 표시합니다.")}
                {tooltip_badge(f"설명력 {signal.importance_score:.0f}", priority_tip)}
                {tooltip_badge(f"강도 {signal.strength_score:.0f}", "신호 자체의 크기입니다. 수급 규모, 가격 위치, 기술 지표 강도 등 해당 신호 원천의 강도를 봅니다.")}
                {tooltip_badge(f"최신성 {signal.freshness_score:.0f}", "최근 데이터일수록 높게 반영됩니다. 후행 데이터나 오래된 뉴스는 낮아질 수 있습니다.")}
            </div>
            <div class="fs-divider"></div>
            <div class="fs-body">{esc(reading)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if signal.evidence:
        with st.expander("근거 데이터", expanded=False):
            for evidence in signal.evidence:
                st.caption(evidence)
    if signal.caveats:
        st.caption(" · ".join(signal.caveats))


def small_stat(label: str, value: str, caption: str | None = None) -> str:
    caption_html = f'<div class="fs-muted">{esc(caption)}</div>' if caption else ""
    return (
        '<div class="fs-mini-cell">'
        f'<div class="fs-label">{esc(label)}</div>'
        f'<div class="fs-value">{esc(value)}</div>'
        f"{caption_html}"
        "</div>"
    )


def position_context_copy(result) -> dict[str, str]:
    basis = getattr(result, "position_basis", None) or {}
    trade_context = getattr(result, "trade_context", None)
    pnl = basis.get("pnl_pct")
    position = label_for(POSITION_LABELS, basis.get("position_state"))
    holding_days = basis.get("holding_calendar_days")
    trading_days = basis.get("holding_trading_days")
    current_source = basis.get("current_price_source")
    source_text = (
        "시장 데이터 기준 현재가"
        if current_source == "market_data"
        else "현재가 미반영"
        if current_source == "missing"
        else "입력 현재가"
    )
    timing_quality = timing_quality_label(getattr(trade_context, "trade_timing_quality", None))

    if pnl is None:
        title = "손익 기준이 아직 비어 있는 포지션"
        body = "진입가나 현재가가 충분하지 않아 손익률을 계산하지 않았습니다. 이 경우 신호 해석은 시장 데이터 중심으로만 읽습니다."
    elif -3 <= float(pnl) <= 3:
        title = "손익분기 근처, 작은 압력에도 흔들리는 구간"
        body = (
            f"현재 손익률은 {fmt_pct(pnl)}입니다. 이 정도 손익에서는 가격이 조금만 밀려도 손실 쪽 심리가 커지고, "
            "반대로 지지선 위에서 버티면 회복 기대가 빠르게 살아납니다. 지금은 외국인 수급 압력, 지지선과의 거리, 새 공시가 어느 쪽으로 힘을 보태는지가 핵심입니다."
        )
    elif float(pnl) < -3:
        title = "손실 구간, 가격 손실과 근거 훼손을 분리할 때"
        body = (
            f"현재 손익률은 {fmt_pct(pnl)}입니다. 여기서는 손실률만 보면 판단이 급해질 수 있습니다. "
            "진입 이후 수급·공시·가격 위치가 실제로 나빠졌는지, 아니면 단기 변동이 포지션을 흔드는지부터 분리해서 읽습니다."
        )
    else:
        title = "수익 구간, 이익을 흔드는 새 신호가 있는지 보는 상태"
        body = (
            f"현재 손익률은 {fmt_pct(pnl)}입니다. 이미 수익이 난 상태에서는 상승 여지보다 "
            "수익을 훼손할 만한 새 수급 이탈, 공시 변화, 가격 이탈이 생겼는지가 먼저 읽힙니다."
        )

    entry_line = (
        f"진입가 {fmt_price(basis.get('entry_price'))}, 현재가 {fmt_price(basis.get('current_price'))}"
        f"({source_text}), 보유 {fmt_days(holding_days)}"
        f"·거래일 {fmt_days(trading_days, '미산정')} 기준입니다."
    )
    if timing_quality != "체결일·시간 입력":
        entry_line += f" 입력 상태는 {timing_quality}입니다."

    return {"title": title, "body": body, "entry_line": entry_line, "position": position}


def since_entry_rows(items: list[str]) -> str:
    labels = {
        "외국인 순매도 지속": (
            "수급 압력 지속",
            "진입 이후 외국인 매도가 이어졌습니다. 손익분기 근처에서는 이 흐름이 반등 기대보다 가격을 눌러두는 압력으로 먼저 작동합니다.",
        ),
        "기관 순매도 지속": (
            "기관 수급 약화",
            "진입 이후 기관도 매도 쪽으로 기울었습니다. 방어 매수가 약해진 상태라면 지지선 이탈 때 가격이 더 쉽게 흔들릴 수 있습니다.",
        ),
        "20일선 하회": (
            "단기 추세선 이탈",
            "현재가가 20일 이동평균 아래에 있는 상태입니다. 가격 회복보다 추세 회복 여부가 더 중요해진 구간입니다.",
        ),
        "RSI 과매도 구간 접근": (
            "반등 단서 발생",
            "RSI가 낮아져 단기 반등 단서는 생겼습니다. 다만 수급이 계속 빠지면 반등은 짧게 끝날 수 있어 거래량 회복이 같이 붙는지가 중요합니다.",
        ),
        "예정 공시 이벤트 확인": (
            "이벤트 재평가 구간",
            "예정 공시가 남아 있습니다. 숫자와 설명이 기대보다 약하면 부담이 이어지고, 이미 반영된 악재라면 가격 반응은 수급 쪽으로 넘어갈 수 있습니다.",
        ),
    }
    if not items:
        return "<div class='fs-muted'>진입 이후 두드러진 변화는 제한적으로 잡혔습니다.</div>"
    rows = []
    for item in items[:4]:
        title, detail = labels.get(item, ("진입 이후 변화", item))
        rows.append(
            "<div class='fs-check-row'>"
            "<span class='fs-check-num'>•</span>"
            "<div>"
            f"<div class='fs-check-headline'>{esc(title)}</div>"
            f"<div class='fs-check-detail'>{esc(detail)}</div>"
            "</div>"
            "</div>"
        )
    return "".join(rows)


def render_context_brief(result) -> None:
    context = result.user_context
    pnl = "미정의" if context.pnl_pct is None else f"{context.pnl_pct:+.2f}%"
    position = label_for(POSITION_LABELS, context.position_state)
    risk_mode = label_for(RISK_MODE_LABELS, context.risk_mode)
    period = label_for(PERIOD_LABELS, context.period)
    action = label_for(ACTION_LABELS, context.action)

    st.markdown(
        f"""
        <div class="fs-card">
            <div class="fs-label">사용자 기준</div>
            <div class="fs-mini-grid">
                {small_stat("분석 의도", action)}
                {small_stat("투자 기간", period)}
                {small_stat("현재 손익률", pnl)}
                {small_stat("상황 분류", position)}
            </div>
            <div class="fs-divider"></div>
            <div class="fs-body"><b>핵심 질문</b><br>{esc(context.primary_question)}</div>
            <div class="fs-badge-row">
                <span class="fs-badge">상황 모드: {esc(risk_mode)}</span>
                <span class="fs-badge">목표: {esc(label_for(DECISION_GOAL_LABELS, context.decision_goal))}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_first_check(result) -> None:
    all_signals = result.priority_signals + result.supporting_signals + result.reference_signals
    top_signal = max(all_signals, key=lambda signal: signal.importance_score, default=None)
    priority_reasoning = result.explanation.get("priority_reasoning", "")
    core_explanation = result.explanation.get("core_explanation", "")

    if top_signal is None:
        st.info("현재 표시할 신호가 없습니다.")
        return

    st.markdown(
        f"""
        <div class="fs-card fs-card-strong">
            <div class="fs-label">먼저 읽을 신호</div>
            <div class="fs-value">{esc(signal_name(top_signal.signal_id))}</div>
            <div class="fs-badge-row">
                {direction_badge(top_signal.direction)}
                {tooltip_badge(f"설명력 {top_signal.importance_score:.0f}", top_signal_tooltip(top_signal, priority_reasoning))}
                <span class="fs-badge">신호 ID {esc(top_signal.signal_id)}</span>
            </div>
            <div class="fs-divider"></div>
            <div class="fs-body">{esc(priority_reasoning or top_signal.interpretation)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 사실 → 의미 → 지금 확인을 전체 폭 세로 흐름으로 보여준다.
    # (3등분 컬럼은 긴 문장이 좁은 폭에서 과도하게 줄바뀜되어 스크롤만 늘어남)
    conflict_text = (
        result.conflict_results[0].user_explanation
        if result.conflict_results
        else top_signal.interpretation
    )
    first_criteria = result.decision_criteria[0] if result.decision_criteria else None
    condition_items = (
        first_criteria.confirmation_conditions[:2]
        if first_criteria
        else result.user_context.priority_focus[:2]
    )
    st.markdown(
        f"""
        <div class="fs-card">
            <div class="fs-label">근거</div>
            <div class="fs-body">{esc(core_explanation or result.headline_summary)}</div>
            <div class="fs-divider"></div>
            <div class="fs-label">의미</div>
            <div class="fs-body">{esc(conflict_text)}</div>
            <div class="fs-divider"></div>
            <div class="fs-label">FinSight가 읽은 결과</div>
            {checked_result_rows(result, condition_items, 2)}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_report_cover(result, request: UserRequest, data_source_hint: str) -> None:
    data_quality = result.data_quality or {}
    source = data_quality.get("source", data_source_hint)
    source_text = source_label(source)
    completeness = data_quality.get("completeness")
    completeness_text = "미측정" if completeness is None else f"{float(completeness) * 100:.0f}%"
    context = result.user_context
    all_signals = result.priority_signals + result.supporting_signals + result.reference_signals
    top_signal = max(all_signals, key=lambda signal: signal.importance_score, default=None)
    top_name = signal_name(top_signal.signal_id) if top_signal else "핵심 신호"
    top_tip = top_signal_tooltip(top_signal, result.explanation.get("priority_reasoning", ""))
    assessment = build_flow_assessment_brief(result)
    mood = build_market_mood_brief(result)
    cover_lede = mood.get("lead") or result.headline_summary
    pnl = "미정의" if context.pnl_pct is None else f"{context.pnl_pct:+.2f}%"
    pattern_count = result.pattern_result.sample_count if result.pattern_result else 0
    confidence = result.explanation.get("explanation_confidence", {})
    next_check_count = len(build_checked_results(result, limit=3))

    st.markdown(
        f"""
        <div class="fs-report-cover">
            <div class="fs-cover-main">
            <div class="fs-label">Financial Decision Interpretation Intelligence</div>
                <div class="fs-cover-title">{esc(request.company_name or request.symbol)} · {esc(request.symbol)}</div>
                <div class="fs-flow-assessment {esc(assessment.get("tone", "neutral"))}">
                    <div class="fs-label">{esc(assessment.get("label", "종합평가"))}</div>
                    <div class="fs-flow-title">{esc(assessment.get("title", "현재 흐름 판독"))}</div>
                    <div class="fs-flow-line">{esc(assessment.get("one_line", ""))}</div>
                    <div class="fs-flow-why">{esc(assessment.get("why", ""))}</div>
                </div>
                <div class="fs-lede">{esc(compact_text(cover_lede, 520))}</div>
                <div class="fs-badge-row">
                    {tooltip_badge(f"핵심 신호: {top_name}", top_tip, "watch")}
                    {tooltip_badge(f"기간: {label_for(PERIOD_LABELS, context.period)}", "사용자가 선택한 투자 기간입니다. 기간에 따라 수급, 기술 신호, 공시의 가중치가 달라집니다.")}
                    {tooltip_badge(f"손익률: {pnl}", "평균 취득가와 현재가 기준 손익률입니다. 사용자의 리스크 모드와 질문 분류에 반영됩니다.")}
                    {tooltip_badge(f"데이터: {source_text}", data_tooltip(result))}
                </div>
            </div>
            <div class="fs-cover-side">
                <div class="fs-label">브리핑 지표</div>
                <div class="fs-mini-grid">
                    {small_stat("데이터 완성도", completeness_text)}
                    {small_stat("충돌 신호", f"{len(result.conflict_results)}건")}
                    {small_stat("유사 사례", f"{pattern_count}건")}
                    {small_stat("읽힌 결과", f"{next_check_count}개")}
                </div>
                <div class="fs-divider"></div>
                <div class="fs-muted">
                    종합 신호, 엇갈림, 과거 분포, A/B/C 기준을 한 문서 흐름으로 정리했습니다.
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_position_and_summary(result) -> None:
    summary = getattr(result, "summary_30s", None) or {}
    basis = getattr(result, "position_basis", None) or {}
    trade_context = getattr(result, "trade_context", None)
    pnl_text = fmt_pct(basis.get("pnl_pct"))
    first_check_id = summary.get("first_check")
    first_check = signal_name(first_check_id) if first_check_id else "핵심 신호"
    mood = build_market_mood_brief(result)
    first_check_detail = mood.get("signal_story") or build_situation_brief(result).get("lead") or summary.get("first_check_name") or result.headline_summary
    holding_text = fmt_days(basis.get("holding_calendar_days"))
    trading_days_text = fmt_days(basis.get("holding_trading_days"), "미산정")
    criteria_text = " / ".join(summary.get("criteria", [])) or "A/B/C"
    timing_quality = timing_quality_label(getattr(trade_context, "trade_timing_quality", None))
    warning_texts = basis.get("warnings", []) or getattr(trade_context, "warnings", []) or []
    warning_html = "".join(f"<div class='fs-warning-line'>{esc(item)}</div>" for item in warning_texts[:2])
    position_copy = position_context_copy(result)
    since_entry_html = since_entry_rows(getattr(result, "since_entry_changes", []) or [])

    st.markdown(
        f"""
        <div class="fs-executive-grid">
            <div class="fs-brief-panel">
                <div class="fs-label">30초 요약</div>
                <div class="fs-brief-title">핵심 신호: {esc(first_check)}</div>
                <div class="fs-body">{esc(compact_text(first_check_detail, 330))}</div>
                <div class="fs-position-tape">
                    <div class="fs-metric">
                        <div class="fs-label">손익률</div>
                        <div class="fs-metric-value">{esc(pnl_text)}</div>
                    </div>
                    <div class="fs-metric">
                        <div class="fs-label">보유기간</div>
                        <div class="fs-metric-value">{esc(holding_text)}</div>
                    </div>
                    <div class="fs-metric">
                        <div class="fs-label">거래일 기준</div>
                        <div class="fs-metric-value">{esc(trading_days_text)}</div>
                    </div>
                    <div class="fs-metric">
                        <div class="fs-label">충돌 신호</div>
                        <div class="fs-metric-value">{esc(summary.get("conflict_count", 0))}건</div>
                    </div>
                </div>
                <div class="fs-badge-row">
                    <span class="fs-badge">기준 {esc(criteria_text)}</span>
                    <span class="fs-badge">맥락 {esc(timing_quality)}</span>
                    <span class="fs-badge">정보 제공</span>
                </div>
            </div>
            <div class="fs-focus-panel">
                <div class="fs-label">내 포지션 기준</div>
                <div class="fs-section-title">{esc(position_copy["title"])}</div>
                <div class="fs-body" style="margin-top:8px;">
                    {esc(position_copy["body"])}
                    <br>{esc(position_copy["entry_line"])}
                    <br>현재 질문: {esc(basis.get("primary_question", "미입력"))}
                </div>
                <div class="fs-divider"></div>
                <div class="fs-label">FinSight가 읽은 결과</div>
                {checked_result_rows(result, getattr(result, "next_checks", []) or None, 3)}
                <div class="fs-label" style="margin-top:14px;">진입 이후 변화</div>
                {since_entry_html}
                {warning_html}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_reading_flow(result) -> None:
    context = result.user_context
    all_signals = result.priority_signals + result.supporting_signals + result.reference_signals
    top_signal = max(all_signals, key=lambda signal: signal.importance_score, default=None)
    first_name = signal_name(top_signal.signal_id) if top_signal else "핵심 신호"
    conflict_summary = (
        result.conflict_results[0].user_explanation
        if result.conflict_results
        else "핵심 신호끼리 큰 엇갈림은 제한적입니다. 새 공시나 급격한 가격 반응이 나오면 읽는 순서는 다시 계산됩니다."
    )
    first_criteria = result.decision_criteria[0] if result.decision_criteria else None
    criteria_items = (
        first_criteria.confirmation_conditions[:2]
        if first_criteria
        else context.priority_focus[:3]
    )
    criteria_text = " / ".join(
        f"{item.headline}: {compact_text(item.detail, 84)}"
        for item in build_checked_results(result, criteria_items, 2)
    )

    st.markdown(
        f"""
        <div class="fs-reading-grid">
            <div class="fs-reading-step">
                <div class="fs-label">1 · 현재 질문</div>
                <div class="fs-value">{esc(label_for(RISK_MODE_LABELS, context.risk_mode))}</div>
                <div class="fs-body" style="margin-top:8px;">{esc(context.primary_question)}</div>
            </div>
            <div class="fs-reading-step">
                <div class="fs-label">2 · 핵심 신호</div>
                <div class="fs-value">{esc(first_name)}</div>
                <div class="fs-body" style="margin-top:8px;">{esc(compact_text(result.explanation.get("priority_reasoning", ""), 190))}</div>
            </div>
            <div class="fs-reading-step">
                <div class="fs-label">3 · 읽힌 결과</div>
                <div class="fs-value">지금 읽힌 결</div>
                <div class="fs-body" style="margin-top:8px;">{esc(criteria_text)}</div>
            </div>
        </div>
        <div class="fs-section">
            <div class="fs-section-head">
                <div>
                    <div class="fs-label">해석 메모</div>
                    <div class="fs-section-title">엇갈린 신호</div>
                </div>
                <span class="fs-badge">해석 기준</span>
            </div>
            <div class="fs-body">{esc(compact_text(conflict_summary, 520))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_signal_sections(result) -> None:
    st.subheader("지금 결과를 움직이는 신호")
    all_signals = sorted(
        result.priority_signals + result.supporting_signals + result.reference_signals,
        key=lambda item: item.importance_score,
        reverse=True,
    )
    if all_signals:
        st.markdown(
            f"""
            <div class="fs-section">
                <div class="fs-section-head">
                    <div>
                        <div class="fs-label">신호 목록</div>
                        <div class="fs-section-title">지금 결과를 움직이는 신호</div>
                    </div>
                    <span class="fs-badge">설명력 순</span>
                </div>
                <table class="fs-table">
                    <thead>
                        <tr>
                            <th>#</th>
                            <th>신호</th>
                            <th>방향</th>
                            <th>점수</th>
                            <th>해석</th>
                        </tr>
                    </thead>
                    <tbody>{signal_rank_rows(all_signals[:8])}</tbody>
                </table>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if result.priority_signals:
        st.markdown('<div class="fs-label">핵심 신호</div>', unsafe_allow_html=True)
        for signal in sorted(result.priority_signals, key=lambda item: item.importance_score, reverse=True):
            signal_card(signal, "strong")

    if result.supporting_signals:
        st.markdown('<div class="fs-label">함께 볼 신호</div>', unsafe_allow_html=True)
        # 전체 폭 세로 배치 — 해석 문장이 좁은 칸에서 줄바뀜되지 않게 한다.
        for signal in sorted(result.supporting_signals, key=lambda item: item.importance_score, reverse=True):
            signal_card(signal, "warning")

    if result.reference_signals:
        with st.expander("참고 신호", expanded=False):
            for signal in sorted(result.reference_signals, key=lambda item: item.importance_score, reverse=True):
                signal_card(signal, "reference")


def render_conflicts(result) -> None:
    if not result.conflict_results:
        return

    st.subheader("엇갈린 신호")
    for conflict in result.conflict_results:
        dominant_tip = getattr(conflict, "why_dominant", "") or "현재 해석에서 먼저 읽을 신호입니다. 정답 표시가 아니라 가격을 더 크게 설명하는 축을 뜻합니다."
        dominant = (
            tooltip_badge(f"핵심 신호: {signal_name(conflict.dominant_signal)}", dominant_tip, "watch")
            if conflict.dominant_signal
            else tooltip_badge("엇갈림 구조", "두 신호가 서로 다른 시점이나 방향을 가리킵니다. 어느 쪽을 정답으로 두지 않고 현재 데이터에서 갈리는 지점을 표시합니다.", "neutral")
        )
        criteria_html = checked_result_rows(result, conflict.decision_criteria, 3)
        severity_html = severity_badge(conflict)
        st.markdown(
            f"""
            <div class="fs-card fs-card-warning">
                <div class="fs-label">{esc(conflict_type_label(conflict.conflict_type))}</div>
                <div class="fs-value">{esc(' · '.join(conflict.signals_involved))}</div>
                <div class="fs-badge-row">
                    {dominant}
                    {severity_html}
                </div>
                <div class="fs-divider"></div>
                <div class="fs-body">{esc(conflict.user_explanation)}</div>
                <div class="fs-muted" style="margin-top:10px;">
                    핵심 신호는 현재 가격과 포지션 압박을 더 크게 설명하는 축입니다.
                </div>
                <div class="fs-label" style="margin-top:12px;">현재 읽힌 결과</div>
                {criteria_html}
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_pattern(result) -> None:
    pattern = result.pattern_result
    if pattern is None:
        return

    outcomes = pattern.outcomes or {}
    up = outcomes.get("up_ratio", 0)
    down = outcomes.get("down_ratio", 0)
    flat = outcomes.get("flat_ratio", 100 - up - down)
    avg_return = outcomes.get("avg_return", 0)
    volatility = outcomes.get("volatility", 0)

    st.subheader("과거 유사 신호 분포")
    st.markdown(
        f"""
        <div class="fs-card fs-card-reference">
            <div class="fs-label">과거 분포</div>
            <div class="fs-value">{pattern.sample_count}건의 유사 신호 조합</div>
            <div class="fs-badge-row">
                <span class="fs-badge">상승 {esc(up)}%</span>
                <span class="fs-badge">하락 {esc(down)}%</span>
                <span class="fs-badge">횡보 {esc(flat)}%</span>
                <span class="fs-badge">평균 {avg_return:+.2f}%</span>
                <span class="fs-badge">변동성 {volatility:.1f}%</span>
            </div>
            <div class="fs-divider"></div>
            <div class="fs-body">{esc(pattern.interpretation)}</div>
            <div class="fs-body" style="margin-top:10px;">{esc(build_pattern_basis_read(pattern))}</div>
            <div class="fs-pill-note" style="margin-top:12px;">
                과거 유사 사례는 판단을 보조하는 참고 분포입니다. 확정값으로 읽지 않습니다.
            </div>
        </div>
        <div class="fs-section">
            <div class="fs-section-head">
                <div>
                    <div class="fs-label">대표 사례</div>
                    <div class="fs-section-title">비슷한 표본에서 반복된 이슈</div>
                </div>
                <span class="fs-badge">패턴 DB</span>
            </div>
            {pattern_case_rows(getattr(pattern, "representative_cases", []) or [])}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_decision_criteria(result) -> None:
    if not result.decision_criteria:
        return

    crits = result.decision_criteria[:3]
    st.subheader("검토 기준 A/B/C")
    st.markdown(
        """
        <div class="fs-muted" style="margin-bottom:12px;">
            A/B/C는 서로 다른 확인 기준입니다. 순위가 아니라 보는 각도가 다른 것입니다.
        </div>
        """,
        unsafe_allow_html=True,
    )

    def cell_list(items):
        body = "".join(f"<li>{esc(i)}</li>" for i in items)
        return f"<ul class='fs-ct-list'>{body}</ul>"

    def criteria_result_cell(criteria: DecisionCriteria):
        checked = build_checked_results(result, criteria.confirmation_conditions, 3)
        if not checked:
            return "<div class='fs-muted'>현재 연결된 신호가 부족해 이 기준의 판독 결과를 만들지 못했습니다.</div>"
        rows = []
        for item in checked:
            rows.append(
                "<div class='fs-ct-result'>"
                f"<b>{esc(item.headline)}</b><br>"
                f"{esc(compact_text(item.detail, 220))}"
                "</div>"
            )
        return "".join(rows)

    head = "".join(
        f"<th><span class='fs-ct-tag'>{esc(c.label)}</span>{esc(c.title)}</th>"
        for c in crits
    )
    aspects = [
        ("성격", [f"<div class='fs-ct-desc'>{esc(c.description)}</div>" for c in crits]),
        ("근거", [cell_list(c.rationale) for c in crits]),
        ("확인 조건", [cell_list(c.confirmation_conditions) for c in crits]),
        ("현재 판독 결과", [criteria_result_cell(c) for c in crits]),
        ("유의점", [cell_list(c.risks) for c in crits]),
    ]
    body = ""
    for aspect, cells in aspects:
        tds = "".join(f"<td>{cell}</td>" for cell in cells)
        body += f"<tr><th class='fs-ct-aspect'>{esc(aspect)}</th>{tds}</tr>"

    st.markdown(
        f"""
        <div class="fs-card" style="overflow-x:auto;">
            <table class="fs-criteria-table">
                <thead><tr><th class="fs-ct-aspect"></th>{head}</tr></thead>
                <tbody>{body}</tbody>
            </table>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_logic_and_limits(result) -> None:
    st.subheader("데이터 기준 및 한계")
    confidence = result.explanation.get("explanation_confidence", {})
    limitations = result.data_limitations or result.explanation.get("data_limitations", [])
    limitation_items = "".join(f"<li>{esc(item)}</li>" for item in limitations)
    # 신뢰도(짧음)는 칩으로, 한계 문장(긺)은 전체 폭 — 좁은 칸 줄바뀜 제거
    st.markdown(
        f"""
        <div class="fs-card">
            <div class="fs-badge-row">
                <span class="fs-badge">설명 신뢰도: {esc(confidence.get('level', '미정'))}</span>
                <span class="fs-badge">{esc(confidence.get('score', 0))}점</span>
                <span class="fs-badge">{esc(confidence.get('reason', ''))}</span>
            </div>
            <div class="fs-divider"></div>
            <div class="fs-label">데이터 한계</div>
            <ul class="fs-list">{limitation_items}</ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("분석 논리 상세", expanded=False):
        st.markdown(result.explanation.get("core_explanation", ""))
        st.markdown(result.explanation.get("decision_criteria_linkage", ""))


def render_legal_caveat(result) -> None:
    st.markdown(
        f"""
        <div class="fs-card fs-card-danger">
            <div class="fs-label">법적 고지</div>
            <div class="fs-body">{esc(result.legal_caveat)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_pdf_download(result, request: UserRequest) -> None:
    st.subheader("최종 리포트")
    st.markdown(
        """
        <div class="fs-section">
            <div class="fs-section-head">
                <div>
                    <div class="fs-label">최종 문서</div>
                    <div class="fs-section-title">Financial Decision Interpretation Intelligence PDF</div>
                </div>
                <span class="fs-badge">문서 생성</span>
            </div>
            <div class="fs-body">
                사용자 맥락, 핵심 신호, 엇갈리는 신호, 유사 사례 분포, 검토 기준 A/B/C를
                하나의 문서 흐름으로 정리합니다.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    try:
        from datetime import datetime as _dt
        pdf_bytes = generate_decision_pdf(result, request)
        _date = (request.analysis_datetime or _dt.now().isoformat())[:10]
        st.download_button(
            "PDF 브리핑 저장",
            data=pdf_bytes,
            file_name=f"finsight_position_summary_{request.symbol}_{_date}.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )
    except Exception as exc:
        st.warning(f"PDF 리포트 생성 준비 중 문제가 생겼습니다: {exc}")


def render_data_source_panel(result) -> None:
    status = result.data_source_status or {}
    live = status.get("live_sources_used") or []
    fallback = status.get("fallback_sources_used") or []
    source = str(status.get("source", ""))
    source_text = source_label(source)
    global_quality = round(float(status.get("global_quality_score", 0)), 1)
    quality_tip = quality_score_tooltip(status)

    live_html = "".join(f"<li>{esc(s)}</li>" for s in live) or "<li class='fs-muted'>없음</li>"
    fallback_html = "".join(f"<li>{esc(s)}</li>" for s in fallback) or "<li class='fs-muted'>없음</li>"

    real_fail = [f for f in fallback if "조회 실패" in f]
    if not live:
        note = "현재 화면은 샘플 데이터 기준입니다."
    elif real_fail:
        note = "일부 데이터는 API 조회 실패로 보완 데이터를 사용했습니다."
    elif fallback:
        note = "가격·수급·공시·뉴스는 실시간 데이터이며, 과거 패턴 분포만 참고용 DB를 사용했습니다."
    else:
        note = "실시간 데이터를 정상 반영했습니다."

    st.markdown(
        f"""
        <div class="fs-section">
            <div class="fs-section-head">
                <div class="fs-section-title">데이터 소스 상태</div>
                {tooltip_badge(f"품질 {global_quality:g}점", quality_tip)}
            </div>
            <div class="fs-reading-grid">
                <div class="fs-reading-step">
                    <div class="fs-label">실시간 반영</div>
                    <ul class="fs-list">{live_html}</ul>
                </div>
                <div class="fs-reading-step">
                    <div class="fs-label">보완 데이터</div>
                    <ul class="fs-list">{fallback_html}</ul>
                </div>
                <div class="fs-reading-step">
                    <div class="fs-label">상태</div>
                    <div class="fs-body">{esc(source_text)} · {esc(note)}</div>
                </div>
            </div>
            <div class="fs-divider"></div>
            <div class="fs-label">점수 산정 근거</div>
            {quality_dataset_rows(status)}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_result(result, request: UserRequest, data_source_hint: str) -> None:
    # 커버(헤드라인)는 항상 위에 고정 — 어떤 탭을 봐도 맥락이 유지된다.
    render_report_cover(result, request, data_source_hint)

    # 한 화면에 모두 쏟지 않고 5개 흐름으로 분리해 난잡함을 줄인다.
    tab_summary, tab_signals, tab_pattern, tab_company, tab_data = st.tabs([
        "30초 요약",
        "신호 상세",
        "과거 패턴",
        "종목·공시",
        "데이터·저장",
    ])

    with tab_summary:
        render_position_and_summary(result)
        # 좌우 분할 대신 전체 폭 세로 배치 — 긴 문장이 한 줄을 다 쓰게 한다.
        render_first_check(result)
        render_context_brief(result)
        render_decision_criteria(result)

    with tab_signals:
        render_reading_flow(result)
        render_signal_sections(result)
        render_conflicts(result)
        render_stock_status_brief(result)
        render_market_detail_brief(result)

    with tab_pattern:
        render_pattern(result)

    with tab_company:
        render_stock_profile_brief(result)
        render_official_disclosure_brief(result)

    with tab_data:
        render_data_source_panel(result)
        render_logic_and_limits(result)
        render_pdf_download(result, request)
        render_legal_caveat(result)


@st.cache_data
def check_environment() -> dict[str, str]:
    return {
        "DART_API_KEY": "설정됨" if os.getenv("DART_API_KEY") else "없음",
        "NAVER_CLIENT_ID": "설정됨" if os.getenv("NAVER_CLIENT_ID") else "없음",
        "NAVER_CLIENT_SECRET": "설정됨" if os.getenv("NAVER_CLIENT_SECRET") else "없음",
        "ECOS_API_KEY": "설정됨" if os.getenv("ECOS_API_KEY") else "없음",
        "FRED_API_KEY": "설정됨" if os.getenv("FRED_API_KEY") else "없음",
        "KIS_APP_KEY": "설정됨" if os.getenv("KIS_APP_KEY") else "없음",
        "KIS_APP_SECRET": "설정됨" if os.getenv("KIS_APP_SECRET") else "없음",
    }


def analyze(request: UserRequest):
    engine = FinSightDecisionEngine()
    return engine.analyze(request)


inject_css()

with st.sidebar:
    st.markdown("### 분석 설정")
    st.caption("데이터는 실시간 원천을 먼저 시도하고, 실패한 원천은 샘플 보완 데이터로 표시합니다.")

    with st.expander("API 상태", expanded=False):
        for key, status in check_environment().items():
            st.caption(f"{key}: {status}")

    st.divider()
    st.caption("리포트 기준은 본문에서 설정합니다.")


topbar("실시간 우선 + 보완 데이터")

input_expanded = "last_result" not in st.session_state
with st.expander("분석 입력", expanded=input_expanded):
    st.markdown(
        """
        <div class="fs-section" style="margin-top:0;">
            <div class="fs-section-head">
                <div>
                    <div class="fs-label">리포트 기준</div>
                    <div class="fs-section-title">종목 · 포지션 · 기간</div>
                </div>
                <span class="fs-badge">종목코드 자동 연결</span>
            </div>
            <div class="fs-muted">
                회사명으로 종목을 찾고, 보유가와 현재가를 기준으로 신호 리포트를 구성합니다.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    company_query = st.selectbox(
        "회사명",
        stock_options(),
        index=stock_options().index("삼성전자"),
        help="회사명만 선택하면 종목 코드는 자동으로 연결됩니다.",
    )
    manual_symbol = None
    with st.expander("종목코드 직접 지정", expanded=False):
        st.caption("자동 매칭이 맞지 않을 때만 사용합니다.")
        manual_symbol = st.text_input("종목 코드", value="", max_chars=6)

    intent_col, period_col = st.columns([1.2, 1], gap="large")
    with intent_col:
        action = st.radio(
            "분석 의도",
            ["매도 검토", "매수 검토", "거래 후 분석"],
            horizontal=True,
        )
    with period_col:
        period = st.radio(
            "투자 기간",
            ["내일", "1주", "1개월", "3개월+"],
            index=1,
            horizontal=True,
        )

    action_map = {"매도 검토": "sell", "매수 검토": "buy", "거래 후 분석": "analysis"}
    action_code = action_map[action]
    period_map = {"내일": "tomorrow", "1주": "1w", "1개월": "1m", "3개월+": "3m_plus"}
    period_code = period_map[period]

    price_col, context_col = st.columns([1, 1.25], gap="large")
    with price_col:
        if action_code == "sell":
            avg_price = st.number_input("평균 취득가", value=72000.0, step=1000.0)
            current_price_manual = st.checkbox("현재가 직접 입력", value=False)
            current_price = (
                st.number_input("현재가", value=70000.0, step=1000.0)
                if current_price_manual
                else None
            )
            if not current_price_manual:
                st.caption("현재가는 데이터 소스에서 가져온 값을 사용합니다.")
        else:
            avg_price = None
            current_price_manual = st.checkbox("현재가 직접 입력", value=False)
            current_price = (
                st.number_input("현재가", value=70000.0, step=1000.0)
                if current_price_manual
                else None
            )
            if not current_price_manual:
                st.caption("현재가는 데이터 소스에서 가져온 값을 사용합니다.")

    with context_col:
        entry_date_value = None
        entry_time_value = None
        quantity = None
        if action_code == "sell":
            st.markdown("##### 내 포지션 정보")
            entry_date_enabled = st.checkbox("매수일 반영", value=True)
            if entry_date_enabled:
                entry_date_value = st.date_input("매수일", value=date.today() - timedelta(days=7))
                entry_time_enabled = st.checkbox("매수시간 반영", value=False)
                if entry_time_enabled:
                    entry_time_value = st.time_input("매수시간")
            quantity_enabled = st.checkbox("수량 반영", value=False)
            if quantity_enabled:
                quantity = st.number_input("보유 수량", min_value=0.0, value=0.0, step=1.0)
        concern = st.text_area(
            "현재 고민",
            value="손실 중인데 더 볼까 팔까",
            height=92,
        )

    analyze_button = st.button("리포트 생성", type="primary", use_container_width=True)

if analyze_button:
    stock_match = resolve_stock(company_query, manual_symbol)
    if not stock_match:
        st.error("회사명을 종목코드로 연결하지 못했습니다. 직접 지정에서 6자리 종목코드를 입력해주세요.")
        st.stop()

    request = UserRequest(
        symbol=stock_match.symbol,
        company_name=stock_match.company_name,
        action=action_code,
        avg_price=avg_price,
        current_price=current_price,
        period=period_code,
        concern=concern if concern else None,
        entry_price=avg_price,
        entry_date=entry_date_value.isoformat() if entry_date_value else None,
        entry_time=entry_time_value.strftime("%H:%M") if entry_time_value else None,
        quantity=quantity if quantity else None,
    )

    try:
        with st.spinner("브리핑을 구성하고 있습니다"):
            st.session_state["last_request"] = request
            st.session_state["last_result"] = analyze(request)
    except Exception as exc:
        st.error(f"분석을 완료하지 못했습니다: {exc}")
        with st.expander("확인 정보", expanded=False):
            st.caption(f"종목: {stock_match.symbol} ({stock_match.company_name})")
            st.caption(f"분석 의도: {action_code}")


if "last_result" in st.session_state and "last_request" in st.session_state:
    render_result(
        st.session_state["last_result"],
        st.session_state["last_request"],
        "실시간 우선 + 보완 데이터",
    )
else:
    st.markdown(
        """
            <div class="fs-card">
            <div class="fs-label">준비 상태</div>
            <div class="fs-value">회사와 포지션을 입력하면 현재 데이터 흐름으로 브리핑을 구성합니다.</div>
            <div class="fs-body" style="margin-top:8px;">
                실시간 원천을 먼저 시도하고, 연결되지 않은 원천은 보완 데이터와 한계로 표시합니다.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.caption("FinSight Decision Intelligence Engine v1.0 · 투자 권유를 포함하지 않는 의사결정 지원 서비스")

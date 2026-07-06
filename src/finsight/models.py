from pydantic import BaseModel, Field, model_validator
from typing import Optional, List, Dict, Any


class UserRequest(BaseModel):
    symbol: str
    company_name: Optional[str] = None
    action: str
    avg_price: Optional[float] = None
    current_price: Optional[float] = None
    period: str
    concern: Optional[str] = None
    trade_date: Optional[str] = None

    # --- v1.2: Trade Context (모두 선택, avg_price 하위호환 유지) ---
    entry_price: Optional[float] = None
    entry_date: Optional[str] = None
    entry_time: Optional[str] = None
    entry_datetime: Optional[str] = None
    quantity: Optional[float] = None
    position_size: Optional[float] = None
    exit_price: Optional[float] = None
    exit_date: Optional[str] = None
    exit_time: Optional[str] = None
    analysis_datetime: Optional[str] = None
    timezone: str = "Asia/Seoul"

    @model_validator(mode="after")
    def fill_trade_context_defaults(self):
        if self.entry_price is None and self.avg_price is not None:
            self.entry_price = self.avg_price
        return self


class TradeContext(BaseModel):
    """사용자의 실제 포지션 맥락. avg_price 만 있어도 동작한다."""
    entry_price: Optional[float] = None
    current_price: Optional[float] = None
    entry_date: Optional[str] = None
    entry_time: Optional[str] = None
    entry_datetime: Optional[str] = None
    analysis_datetime: Optional[str] = None
    holding_calendar_days: Optional[int] = None
    holding_trading_days: Optional[int] = None
    pnl_pct: Optional[float] = None
    pnl_amount: Optional[float] = None
    position_state: str = "unknown"
    # complete | date_only | price_only | missing
    trade_timing_quality: str = "missing"
    # intraday | 1_3d | 4_10d | 11_30d | 30d_plus | unknown
    time_since_entry_label: str = "unknown"
    entry_time_assumption: Optional[str] = None
    since_entry_summary: Dict[str, Any] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)


# =========================================================
# Data-Safe v1.1: Ingestion & Validation Layer models
# =========================================================

class SourceResponse(BaseModel):
    """단일 데이터 소스(KIS/DART/KRX/News...)의 1회 조회 결과 원본 래퍼.

    failed/no_data 구분이 핵심이다. 실패한 응답을 절대 중립 신호로 변환하지 않기 위해
    is_success / quality_status / error 를 명확히 분리한다.
    """
    source_name: str
    dataset_name: str
    is_success: bool = False
    raw_data: Optional[Dict[str, Any]] = None
    fetched_at: Optional[str] = None
    data_date: Optional[str] = None
    data_date_range: Optional[Dict[str, str]] = None
    # ok | stale | partial | no_data | unavailable | invalid
    quality_status: str = "unavailable"
    missing_fields: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    error: Optional[str] = None


class DataQuality(BaseModel):
    """데이터셋 단위 품질 점수.

    is_available=False 이면 신호를 생성하지 않거나 '확인 불가'로 처리한다.
    quality_status 의 no_data(정상 응답·데이터 없음)와 unavailable(조회 실패)은
    완전히 다른 의미다.
    """
    source: str
    dataset: str
    is_available: bool = False
    # ok | stale | partial | no_data | unavailable | invalid
    quality_status: str = "unavailable"
    quality_score: float = 0.0
    completeness_score: float = 0.0
    freshness_score: float = 0.0
    schema_validity_score: float = 0.0
    cross_source_consistency_score: float = 0.0
    source_reliability_score: float = 0.0
    data_date: Optional[str] = None
    fetched_at: Optional[str] = None
    missing_fields: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    error: Optional[str] = None


class CompanyMapping(BaseModel):
    """사용자 입력 회사명/종목코드를 각 소스의 식별자로 정규화한 결과."""
    user_input: str
    canonical_name: Optional[str] = None
    market: Optional[str] = None  # KOSPI | KOSDAQ | unknown
    kis_ticker: Optional[str] = None
    krx_ticker: Optional[str] = None
    dart_corp_code: Optional[str] = None
    aliases: List[str] = Field(default_factory=list)
    # resolved | ambiguous | unresolved
    mapping_status: str = "unresolved"
    mapping_confidence: float = 0.0
    warnings: List[str] = Field(default_factory=list)


class CalendarContext(BaseModel):
    """분석 시점의 거래일/세션 맥락. 후행 데이터 해석의 기준이 된다."""
    analysis_datetime: str
    analysis_date: str
    # pre_market | regular | post_market | closed
    market_session: str = "closed"
    is_trading_day: bool = False
    current_trading_day: Optional[str] = None
    last_completed_trading_day: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)


class UserContext(BaseModel):
    action: str
    period: str
    position_state: Optional[str] = None
    pnl_pct: Optional[float] = None
    risk_mode: str
    decision_goal: str
    primary_question: str
    priority_focus: List[str]
    holding_calendar_days: Optional[int] = None
    holding_trading_days: Optional[int] = None
    warnings: List[str] = Field(default_factory=list)


class RawDataBundle(BaseModel):
    # --- Legacy v1.0 dataset payloads (Mock Mode가 그대로 사용) ---
    price_data: Dict[str, Any]
    flow_data: Dict[str, Any]
    technical_data: Dict[str, Any]
    disclosure_data: Dict[str, Any]
    news_data: Dict[str, Any]
    pattern_data: Optional[Dict[str, Any]] = None
    data_quality: Dict[str, Any]

    # --- Data-Safe v1.1: ingestion context ---
    company_mapping: Optional[CompanyMapping] = None
    calendar_context: Optional[CalendarContext] = None

    # --- Data-Safe v1.1: raw source responses (provider skeletons가 채움) ---
    price_response: Optional[SourceResponse] = None
    daily_price_response: Optional[SourceResponse] = None
    flow_response: Optional[SourceResponse] = None
    disclosure_response: Optional[SourceResponse] = None
    news_response: Optional[SourceResponse] = None
    krx_reference_response: Optional[SourceResponse] = None
    pattern_response: Optional[SourceResponse] = None

    # --- Data-Safe v1.1: per-dataset quality (keyed by dataset name) ---
    dataset_quality: Dict[str, DataQuality] = Field(default_factory=dict)
    global_quality_score: float = 100.0
    global_quality_status: str = "ok"
    global_warnings: List[str] = Field(default_factory=list)


class NormalizedSignal(BaseModel):
    signal_id: str
    category: str
    name: str
    direction: str
    raw_value: Dict[str, Any]
    evidence: List[str]
    base_interpretation: str
    caveats: List[str]
    time_horizon: str
    lag_days: Optional[int] = None

    # --- Data-Safe v1.1: quality propagation (None == legacy/available) ---
    data_quality_score: Optional[float] = None
    data_quality_status: Optional[str] = None
    data_date_lag_days: Optional[int] = None
    is_data_confirmed: bool = True


class ScoredSignal(BaseModel):
    signal_id: str
    category: str
    direction: str
    direction_score: float
    strength_score: float
    freshness_score: float
    reliability_score: float
    time_fit_score: float
    context_score: float
    importance_score: float
    pressure_score: float
    output_priority: str
    evidence: List[str]
    interpretation: str
    caveats: List[str]
    data_quality_score: Optional[float] = None
    data_quality_status: Optional[str] = None
    data_date_lag_days: Optional[int] = None
    is_data_confirmed: bool = True


class ConflictResult(BaseModel):
    conflict_id: str
    conflict_type: str
    signals_involved: List[str]
    dominant_signal: Optional[str] = None
    secondary_signal: Optional[str] = None
    conflict_severity: str
    adjustments: List[Dict[str, Any]]
    why_dominant: str
    user_explanation: str
    decision_criteria: List[str]
    # v1.2: real_conflict | weak_conflict | false_conflict
    conflict_class: str = "real_conflict"


class PatternResult(BaseModel):
    sample_count: int
    match_method: str
    avg_similarity: float
    pattern_reliability: float
    outcome_window_focus: str
    outcomes: Dict[str, Any]
    interpretation: str
    caveats: List[str]
    representative_cases: List[Dict[str, Any]] = Field(default_factory=list)


class DecisionCriteria(BaseModel):
    label: str
    title: str
    description: str
    rationale: List[str]
    confirmation_conditions: List[str]
    risks: List[str]
    pattern_reference: Optional[str] = None


class AnalysisResult(BaseModel):
    headline_summary: str
    user_context: UserContext
    priority_signals: List[ScoredSignal]
    supporting_signals: List[ScoredSignal]
    reference_signals: List[ScoredSignal]
    conflict_results: List[ConflictResult]
    pattern_result: Optional[PatternResult] = None
    signal_interpretations: List[Dict[str, Any]]
    decision_criteria: List[DecisionCriteria]
    explanation: Dict[str, Any]
    legal_caveat: str
    data_limitations: List[str]
    data_quality: Dict[str, Any] = Field(default_factory=dict)

    # --- v1.2 final product structure ---
    trade_context: Optional[TradeContext] = None
    position_basis: Dict[str, Any] = Field(default_factory=dict)   # 내 포지션 기준
    summary_30s: Dict[str, Any] = Field(default_factory=dict)      # 30초 요약 (Layer 1)
    next_checks: List[str] = Field(default_factory=list)           # 다음에 볼 것 (max 3)
    since_entry_changes: List[str] = Field(default_factory=list)   # 매수 이후 새 변화
    data_source_status: Dict[str, Any] = Field(default_factory=dict)  # 데이터 소스 패널
    market_detail_brief: Dict[str, Any] = Field(default_factory=dict)  # 날짜·주체·금액·이벤트 디테일
    stock_profile_brief: Dict[str, Any] = Field(default_factory=dict)  # 종목 성격·핵심 이슈 브리핑

"""FinSight 프로젝트 전역 상수"""

# ============= 신호 범주 =============
SIGNAL_CATEGORIES = ["price", "flow", "technical", "disclosure", "news", "pattern"]

# ============= 방향성 =============
DIRECTION_BULLISH = "bullish"
DIRECTION_BEARISH = "bearish"
DIRECTION_NEUTRAL = "neutral"
DIRECTION_MIXED = "mixed"

# ============= 포지션 상태 =============
POSITION_STRONG_PROFIT = "strong_profit"
POSITION_PROFIT = "profit"
POSITION_NEAR_BREAK_EVEN = "near_break_even"
POSITION_LOSS = "loss"
POSITION_LARGE_LOSS = "large_loss"

POSITION_STATES = [
    POSITION_STRONG_PROFIT,
    POSITION_PROFIT,
    POSITION_NEAR_BREAK_EVEN,
    POSITION_LOSS,
    POSITION_LARGE_LOSS
]

# ============= 리스크 모드 =============
RISK_MODE_LOSS_CONTROL = "loss_control"
RISK_MODE_PROFIT_PROTECTION = "profit_protection"
RISK_MODE_ENTRY_TIMING = "entry_timing"
RISK_MODE_POST_TRADE_LEARNING = "post_trade_learning"
RISK_MODE_UNCERTAIN = "uncertain"

# ============= 투자 기간 =============
PERIOD_TOMORROW = "tomorrow"
PERIOD_1WEEK = "1w"
PERIOD_1MONTH = "1m"
PERIOD_3MONTH_PLUS = "3m_plus"

PERIODS = [PERIOD_TOMORROW, PERIOD_1WEEK, PERIOD_1MONTH, PERIOD_3MONTH_PLUS]

# ============= 행동 타입 =============
ACTION_BUY = "buy"
ACTION_SELL = "sell"
ACTION_ANALYSIS = "analysis"

ACTIONS = [ACTION_BUY, ACTION_SELL, ACTION_ANALYSIS]

# ============= 신호 점수 범위 =============
SCORE_MIN = 0
SCORE_MAX = 100
DIRECTION_SCORE_MIN = -1
DIRECTION_SCORE_MAX = 1

# ============= 신호 강도 범위 =============
STRENGTH_VERY_WEAK = (0, 20)      # 매우 약함
STRENGTH_WEAK = (21, 40)          # 약함
STRENGTH_NORMAL = (41, 60)        # 보통
STRENGTH_STRONG = (61, 80)        # 강함
STRENGTH_VERY_STRONG = (81, 100)  # 매우 강함

# ============= 신호 신선도 범위 =============
FRESHNESS_TODAY = 100             # 당일
FRESHNESS_1_2_DAYS = 80           # 1-2거래일 전
FRESHNESS_3_5_DAYS = 60           # 3-5거래일 전
FRESHNESS_6_10_DAYS = 40          # 6-10거래일 전
FRESHNESS_11_20_DAYS = 20         # 11-20거래일 전
FRESHNESS_20PLUS_DAYS = 10        # 20거래일 이상

# ============= 신뢰도 기본값 =============
RELIABILITY_DISCLOSURE = 90       # 공시
RELIABILITY_PRICE = 85            # 가격
RELIABILITY_VOLUME = 80           # 거래량
RELIABILITY_FLOW = 75             # 수급
RELIABILITY_TECHNICAL = 60        # 기술적 지표
RELIABILITY_NEWS = 45             # 뉴스 제목 감성
RELIABILITY_PATTERN_LOW = 30      # 패턴 (샘플 30개 미만)
RELIABILITY_PATTERN_MEDIUM = 50   # 패턴 (샘플 30-99개)
RELIABILITY_PATTERN_HIGH = 70     # 패턴 (샘플 100-299개)
RELIABILITY_PATTERN_VERY_HIGH = 80  # 패턴 (샘플 300개 이상)

# ============= 가격 범위 위치 =============
PRICE_RANGE_LOWER = (0.0, 0.25)
PRICE_RANGE_LOWER_MID = (0.25, 0.50)
PRICE_RANGE_UPPER_MID = (0.50, 0.75)
PRICE_RANGE_UPPER = (0.75, 1.0)

# ============= 의사결정 우선순위 =============
PRIORITY_PRIMARY = "primary"      # 80-100점
PRIORITY_SECONDARY = "secondary"  # 60-79점
PRIORITY_REFERENCE = "reference"  # 40-59점
PRIORITY_BACKGROUND = "background"  # 0-39점

PRIORITY_THRESHOLDS = {
    PRIORITY_PRIMARY: (80, 100),
    PRIORITY_SECONDARY: (60, 79),
    PRIORITY_REFERENCE: (40, 59),
    PRIORITY_BACKGROUND: (0, 39)
}

# ============= 투자기간별 가중치 =============
WEIGHTS_TOMORROW_1W = {
    "strength": 0.20,
    "freshness": 0.25,
    "reliability": 0.15,
    "time_fit": 0.25,
    "context": 0.15
}

WEIGHTS_1M = {
    "strength": 0.25,
    "freshness": 0.15,
    "reliability": 0.25,
    "time_fit": 0.20,
    "context": 0.15
}

WEIGHTS_3M_PLUS = {
    "strength": 0.20,
    "freshness": 0.10,
    "reliability": 0.30,
    "time_fit": 0.15,
    "context": 0.25
}

# ============= 규정 준수 금지 표현 =============
FORBIDDEN_PHRASES = {
    "지금 사세요": "현재 신호를 확인할 수 있습니다",
    "지금 파세요": "현재 신호를 확인할 수 있습니다",
    "매수하세요": "매수를 검토할 수 있습니다",
    "매도하세요": "매도를 검토할 수 있습니다",
    "이것이 정답입니다": "이러한 기준을 고려할 수 있습니다",
    "현명한 판단입니다": "검토할 수 있는 선택지입니다",
    "수익 가능성이 높습니다": "유사 과거 사례를 확인할 수 있습니다",
    "성공률": "유사 사례 비율",
    "추천": "정보 제공",
    "보장": "가능성"
}

# ============= API 관련 상수 =============
API_TIMEOUT = 5  # 초
API_RETRY_COUNT = 2
API_RETRY_DELAY = 1  # 초

# ============= 데이터 품질 =============
DATA_QUALITY_MIN = 0.0
DATA_QUALITY_MAX = 1.0

# ============= 시간 관련 =============
TRADING_DAYS_IN_YEAR = 252
TRADING_DAYS_IN_MONTH = 21

# ============= 패턴 분석 =============
PATTERN_SAMPLE_MIN_VERY_LOW = 30
PATTERN_SAMPLE_MIN_LOW = 100
PATTERN_SAMPLE_MIN_MID = 300

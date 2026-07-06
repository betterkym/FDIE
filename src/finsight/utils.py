"""FinSight 공용 유틸리티 함수"""

from typing import Any, Dict, List, Tuple
from finsight.constants import (
    FORBIDDEN_PHRASES,
    PRIORITY_THRESHOLDS,
    DIRECTION_BULLISH,
    DIRECTION_BEARISH,
    DIRECTION_NEUTRAL,
)


def clean_text(text: str) -> str:
    """텍스트 정제 및 정규화"""
    if not text:
        return ""
    return text.strip()


def remove_html_tags(text: str) -> str:
    """HTML 태그 제거"""
    import re
    return re.sub(r'<[^>]+>', '', text)


def sanitize_output(text: str) -> str:
    """규정 준수를 위한 출력 정제"""
    sanitized = text
    for forbidden, replacement in FORBIDDEN_PHRASES.items():
        sanitized = sanitized.replace(forbidden, replacement)
    return sanitized


def get_priority_level(score: float) -> str:
    """점수에 따른 우선순위 레벨 판정"""
    for level, (min_score, max_score) in PRIORITY_THRESHOLDS.items():
        if min_score <= score <= max_score:
            return level
    return "background"


def calculate_pnl_percentage(avg_price: float, current_price: float) -> float:
    """손익률 계산"""
    if avg_price <= 0:
        return 0.0
    return ((current_price - avg_price) / avg_price) * 100


def determine_direction_from_score(score: float) -> str:
    """점수로부터 방향성 판정"""
    if score > 0.1:
        return DIRECTION_BULLISH
    elif score < -0.1:
        return DIRECTION_BEARISH
    return DIRECTION_NEUTRAL


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """안전한 나눗셈"""
    if denominator == 0:
        return default
    return numerator / denominator


def clamp_score(value: float, min_val: float = 0.0, max_val: float = 100.0) -> float:
    """점수를 범위 내로 제한"""
    return max(min_val, min(max_val, value))


def merge_dicts(*dicts: Dict[str, Any]) -> Dict[str, Any]:
    """여러 딕셔너리 병합"""
    result = {}
    for d in dicts:
        if d:
            result.update(d)
    return result


def filter_by_threshold(
    items: List[Dict[str, Any]],
    key: str,
    threshold: float,
    comparison: str = "gte"
) -> List[Dict[str, Any]]:
    """임계값 기준으로 항목 필터링"""
    filtered = []
    for item in items:
        value = item.get(key, 0)
        if comparison == "gte" and value >= threshold:
            filtered.append(item)
        elif comparison == "gt" and value > threshold:
            filtered.append(item)
        elif comparison == "lte" and value <= threshold:
            filtered.append(item)
        elif comparison == "lt" and value < threshold:
            filtered.append(item)
        elif comparison == "eq" and value == threshold:
            filtered.append(item)
    return filtered


def sort_by_importance(items: List[Dict[str, Any]], reverse: bool = True) -> List[Dict[str, Any]]:
    """중요도순으로 정렬"""
    return sorted(items, key=lambda x: x.get("importance_score", 0), reverse=reverse)


def calculate_average_score(scores: List[float]) -> float:
    """평균 점수 계산"""
    if not scores:
        return 0.0
    return sum(scores) / len(scores)


def normalize_to_100(values: List[float]) -> List[float]:
    """값을 0-100으로 정규화"""
    if not values:
        return []

    min_val = min(values)
    max_val = max(values)

    if max_val - min_val == 0:
        return [50.0] * len(values)

    return [((v - min_val) / (max_val - min_val)) * 100 for v in values]


def get_days_ago(date_str: str) -> int:
    """날짜 문자열로부터 며칠 전인지 계산"""
    from datetime import datetime
    try:
        date = datetime.strptime(date_str, "%Y-%m-%d")
        days_ago = (datetime.now() - date).days
        return max(0, days_ago)
    except (ValueError, TypeError):
        return 999


def format_percentage(value: float, decimals: int = 2) -> str:
    """백분율 형식화"""
    return f"{value:+.{decimals}f}%"


def format_currency(value: float, currency: str = "원") -> str:
    """통화 형식화"""
    return f"{int(value):,}{currency}"


def is_valid_stock_code(code: str) -> bool:
    """주식 코드 유효성 검증"""
    return len(code) == 6 and code.isdigit()


def is_valid_period(period: str) -> bool:
    """투자 기간 유효성 검증"""
    valid_periods = ["tomorrow", "1w", "1m", "3m_plus"]
    return period in valid_periods


def is_valid_action(action: str) -> bool:
    """행동 타입 유효성 검증"""
    valid_actions = ["buy", "sell", "analysis"]
    return action in valid_actions


def batch_process(items: List[Any], batch_size: int) -> List[List[Any]]:
    """항목들을 배치 단위로 나누기"""
    batches = []
    for i in range(0, len(items), batch_size):
        batches.append(items[i:i + batch_size])
    return batches


def retry_on_error(func, max_retries: int = 3, delay: float = 1.0) -> Any:
    """에러 발생 시 재시도"""
    import time
    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            time.sleep(delay)


def extract_keywords(text: str, keywords: List[str]) -> List[str]:
    """텍스트에서 키워드 추출"""
    found = []
    text_lower = text.lower()
    for keyword in keywords:
        if keyword.lower() in text_lower:
            found.append(keyword)
    return found


def group_by(items: List[Dict[str, Any]], key: str) -> Dict[str, List[Dict[str, Any]]]:
    """항목들을 특정 키로 그룹화"""
    groups = {}
    for item in items:
        group_key = item.get(key)
        if group_key not in groups:
            groups[group_key] = []
        groups[group_key].append(item)
    return groups


def flatten(nested_list: List[List[Any]]) -> List[Any]:
    """중첩된 리스트 평탄화"""
    result = []
    for item in nested_list:
        if isinstance(item, list):
            result.extend(flatten(item))
        else:
            result.append(item)
    return result

from datetime import date, datetime

from finsight.models import UserRequest, UserContext
from finsight.market_calendar import count_trading_days


class ContextEngine:
    def build_context(self, request: UserRequest) -> UserContext:
        pnl_pct = None
        position_state = None
        warnings: list[str] = []
        holding_calendar_days, holding_trading_days = self._holding_days(request)

        # 손익은 행동 종류와 무관한 사실이다. 진입가·현재가가 있으면 항상 계산한다.
        # (매수 검토라도 추가매수/기보유 상황이면 손익 맥락이 의미가 있다)
        entry_price = request.entry_price or request.avg_price
        if entry_price and request.current_price and entry_price > 0:
            pnl_pct = ((request.current_price - entry_price) / entry_price) * 100

            if pnl_pct >= 7:
                position_state = "strong_profit"
            elif 3 <= pnl_pct < 7:
                position_state = "profit"
            elif -3 < pnl_pct < 3:
                position_state = "near_break_even"
            elif -7 < pnl_pct <= -3:
                position_state = "loss"
            else:
                position_state = "large_loss"

        risk_mode, decision_goal, primary_question = self._determine_mode(request.concern, request.action)

        priority_focus = self._determine_priority_focus(
            pnl_pct, position_state, request.period, risk_mode
        )

        if request.entry_date and not request.entry_time:
            warnings.append("진입 시간은 입력되지 않아 보유 기간은 날짜 기준으로만 계산했습니다.")
        if not request.entry_date:
            warnings.append("진입일이 없어 보유 기간 기준 해석은 제한됩니다.")

        return UserContext(
            action=request.action,
            period=request.period,
            position_state=position_state,
            pnl_pct=pnl_pct,
            risk_mode=risk_mode,
            decision_goal=decision_goal,
            primary_question=primary_question,
            priority_focus=priority_focus,
            holding_calendar_days=holding_calendar_days,
            holding_trading_days=holding_trading_days,
            warnings=warnings,
        )

    def _holding_days(self, request: UserRequest) -> tuple[int | None, int | None]:
        if not request.entry_date:
            return None, None
        try:
            entry = datetime.fromisoformat(request.entry_date).date()
        except ValueError:
            return None, None

        if request.analysis_datetime:
            try:
                analysis_day = datetime.fromisoformat(request.analysis_datetime).date()
            except ValueError:
                analysis_day = date.today()
        else:
            analysis_day = date.today()

        calendar_days = max(0, (analysis_day - entry).days)
        # 주말 + KRX 휴장일을 반영한 정확한 거래일 수 (진입일 제외, 분석일 포함)
        trading_days = count_trading_days(entry, analysis_day)
        return calendar_days, trading_days

    def _determine_mode(self, concern: str, action: str) -> tuple[str, str, str]:
        if concern is None:
            concern = ""

        concern_lower = concern.lower()

        if any(w in concern_lower for w in ["손실", "물림", "버틸까", "팔까"]):
            return (
                "loss_control",
                "exit_or_hold",
                "손실을 줄일지, 반등을 기다릴지?"
            )
        elif any(w in concern_lower for w in ["수익", "익절", "더 갈까"]):
            return (
                "profit_protection",
                "hold_or_sell",
                "현재 수익을 확정할지, 더 기다릴지?"
            )
        elif any(w in concern_lower for w in ["진입", "살까", "들어가도"]):
            return (
                "entry_timing",
                "entry_confirmation",
                "이 시점에 진입해도 되는가?"
            )
        elif any(w in concern_lower for w in ["왜", "급락", "급등"]):
            return (
                "post_trade_learning",
                "learning",
                "현재 상황이 왜 발생했는가?"
            )
        else:
            if action == "sell":
                return (
                    "loss_control",
                    "exit_or_hold",
                    "현재 상황을 어떻게 판단할 것인가?"
                )
            else:
                return (
                    "entry_timing",
                    "entry_confirmation",
                    "현재 상황을 어떻게 판단할 것인가?"
                )

    def _determine_priority_focus(
        self, pnl_pct: float | None, position_state: str | None,
        period: str, risk_mode: str
    ) -> list[str]:
        focus = []

        if risk_mode == "loss_control":
            focus = [
                "외국인 수급",
                "지지선/저항선",
                "거래량 변화",
                "RSI 과매도"
            ]
            if position_state in ["loss", "large_loss"]:
                focus.append("예정 공시")

        elif risk_mode == "profit_protection":
            focus = [
                "기관 수급",
                "저항선 돌파",
                "거래량 증가",
                "뉴스 긍정"
            ]

        elif risk_mode == "entry_timing":
            focus = [
                "지지선 재확인",
                "외국인 전향",
                "기술적 반등",
                "공시 영향"
            ]

        elif risk_mode == "post_trade_learning":
            focus = [
                "주요 뉴스",
                "공시 내용",
                "수급 방향",
                "기술적 신호"
            ]

        return focus

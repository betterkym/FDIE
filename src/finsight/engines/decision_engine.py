import os

from finsight.models import UserRequest, AnalysisResult, TradeContext
from finsight.data_providers.hybrid_provider import HybridDataProvider
from finsight.ingestion.ingestion_layer import DataIngestionLayer
from finsight.engines.context_engine import ContextEngine
from finsight.engines.normalization_engine import NormalizationEngine
from finsight.engines.scoring_engine import ScoringEngine
from finsight.engines.conflict_engine import ConflictEngine
from finsight.engines.pattern_engine import PatternEngine
from finsight.engines.interpretation_engine import InterpretationEngine
from finsight.engines.explanation_engine import ExplanationEngine
from finsight.engines.compliance_guard import ComplianceGuard
from finsight.engines.stock_profile_engine import StockProfileEngine


class FinSightDecisionEngine:
    def __init__(self, *_, **__):
        # v1.1+: KIS 우선 → 네이버/OpenDART → 샘플 보완 데이터 흐름
        self.ingestion_layer = DataIngestionLayer()
        self.data_provider = HybridDataProvider()
        self.context_engine = ContextEngine()
        self.normalization_engine = NormalizationEngine()
        self.scoring_engine = ScoringEngine()
        self.conflict_engine = ConflictEngine()
        self.pattern_engine = PatternEngine()
        self.interpretation_engine = InterpretationEngine()
        self.explanation_engine = ExplanationEngine()
        self.stock_profile_engine = StockProfileEngine()
        self.compliance_guard = ComplianceGuard()

    def analyze(self, request: UserRequest) -> AnalysisResult:
        # Step 1: Data-Safe ingestion (mapping + calendar + validation + quality)
        raw_data = self.ingestion_layer.ingest(request)
        effective_request = self._with_market_current_price(request, raw_data)

        # Step 2: Build user context
        user_context = self.context_engine.build_context(effective_request)

        # Step 3: Normalize signals
        normalized_signals = self.normalization_engine.normalize_signals(raw_data, user_context)

        # Step 4: Score signals
        scored_signals = self.scoring_engine.score_signals(normalized_signals, user_context)

        # Step 5: Apply context adjustment (already done in scoring)

        # Step 6: Resolve conflicts
        conflicts = self.conflict_engine.detect_conflicts(scored_signals, user_context, raw_data)

        # Step 7: Match historical patterns
        pattern_result = self.pattern_engine.match_patterns(raw_data, user_context, scored_signals)

        # Step 8: Generate interpretations
        headline_summary, signal_interpretations, decision_criteria = (
            self.interpretation_engine.generate_interpretation(
                scored_signals, conflicts, pattern_result, user_context
            )
        )

        # Step 9: Generate explanation
        explanation = self.explanation_engine.generate_explanation(
            scored_signals, conflicts, pattern_result, user_context, raw_data
        )

        # Step 10: Categorize signals by priority (max 1 primary, max 3 supporting;
        # 초과분은 한 단계씩 강등해 첫 화면 과부하를 막는다)
        ranked = sorted(scored_signals, key=lambda s: s.importance_score, reverse=True)
        primary_pool = [s for s in ranked if s.output_priority == "primary"]
        secondary_pool = [s for s in ranked if s.output_priority == "secondary"]
        reference_pool = [s for s in ranked if s.output_priority in ["reference", "background"]]

        priority_signals = primary_pool[:1]
        # 강등된 primary 는 supporting 앞쪽에 배치
        secondary_pool = primary_pool[1:] + secondary_pool
        supporting_signals = secondary_pool[:3]
        reference_signals = secondary_pool[3:] + reference_pool

        # Step 10b: Build data limitations (failed/stale sources -> 확인 불가, never neutral)
        upstream = list(getattr(self.normalization_engine, "data_limitations", []))
        upstream += list(raw_data.global_warnings or [])
        data_limitations = self.interpretation_engine.build_data_limitations(raw_data, upstream)
        if user_context.warnings:
            data_limitations += user_context.warnings

        trade_context = self._build_trade_context(effective_request, user_context)
        all_signals = sorted(scored_signals, key=lambda s: s.importance_score, reverse=True)
        first_signal = all_signals[0] if all_signals else None
        next_checks = self._build_next_checks(decision_criteria, user_context)
        position_basis = self._build_position_basis(effective_request, user_context, trade_context, request)
        summary_30s = self._build_30s_summary(
            effective_request, user_context, first_signal, conflicts, decision_criteria
        )
        data_source_status = self._build_data_source_status(raw_data)

        # Step 11: Build analysis result
        analysis_result = AnalysisResult(
            headline_summary=headline_summary,
            user_context=user_context,
            priority_signals=priority_signals,
            supporting_signals=supporting_signals,
            reference_signals=reference_signals,
            conflict_results=conflicts,
            pattern_result=pattern_result,
            signal_interpretations=signal_interpretations,
            decision_criteria=decision_criteria,
            explanation=explanation,
            legal_caveat="",
            data_limitations=data_limitations,
            data_quality=raw_data.data_quality,
            trade_context=trade_context,
            position_basis=position_basis,
            summary_30s=summary_30s,
            next_checks=next_checks,
            since_entry_changes=self._build_since_entry_changes(effective_request, user_context, raw_data),
            data_source_status=data_source_status,
            market_detail_brief=self._build_market_detail_brief(
                raw_data,
                user_context,
                effective_request,
                scored_signals=scored_signals,
                conflicts=conflicts,
                pattern_result=pattern_result,
            ),
            stock_profile_brief=self.stock_profile_engine.build_profile_brief(effective_request, raw_data, pattern_result),
        )

        # Step 12: Apply compliance guard
        analysis_result = self.compliance_guard.guard_result(analysis_result)

        return analysis_result

    def _with_market_current_price(self, request: UserRequest, raw_data) -> UserRequest:
        market_price = (raw_data.price_data or {}).get("current_price")
        entry_price = request.entry_price or request.avg_price
        if request.current_price is None and market_price is not None:
            if self._market_price_looks_implausible(entry_price, market_price):
                warning = "시장 현재가가 입력 평균가와 크게 달라 손익률 계산에는 자동 반영하지 않았습니다."
                raw_data.global_warnings.append(warning)
                raw_data.price_data = {
                    **(raw_data.price_data or {}),
                    "position_price_sanity_status": "implausible_vs_entry_price",
                }
                price_quality = (raw_data.dataset_quality or {}).get("price")
                if price_quality is not None:
                    price_quality.quality_status = "partial"
                    price_quality.quality_score = min(price_quality.quality_score, 55.0)
                    price_quality.warnings.append(warning)
                raw_data.global_quality_status = "partial"
                raw_data.global_quality_score = min(raw_data.global_quality_score, 70.0)
                return request
            return request.model_copy(update={"current_price": market_price})
        return request

    def _market_price_looks_implausible(self, entry_price, market_price) -> bool:
        if entry_price in (None, 0) or market_price in (None, 0):
            return False
        try:
            ratio = abs(float(market_price)) / abs(float(entry_price))
        except (TypeError, ValueError, ZeroDivisionError):
            return False
        return ratio >= 3.0 or ratio <= 0.33

    def _build_trade_context(self, request: UserRequest, user_context) -> TradeContext:
        entry_price = request.entry_price or request.avg_price
        pnl_amount = None
        if entry_price is not None and request.current_price is not None:
            unit_pnl = request.current_price - entry_price
            pnl_amount = unit_pnl * request.quantity if request.quantity else unit_pnl

        timing_quality = "missing"
        if request.entry_date and request.entry_time:
            timing_quality = "complete"
        elif request.entry_date:
            timing_quality = "date_only"
        elif entry_price:
            timing_quality = "price_only"

        time_label = "unknown"
        days = user_context.holding_calendar_days
        if days is not None:
            if days == 0:
                time_label = "intraday"
            elif days <= 3:
                time_label = "1_3d"
            elif days <= 10:
                time_label = "4_10d"
            elif days <= 30:
                time_label = "11_30d"
            else:
                time_label = "30d_plus"

        # 입력 누락 경고 (에러가 아니라 한계 메시지로 처리)
        warnings = list(user_context.warnings or [])
        if not request.entry_date:
            warnings.append("매수일이 입력되지 않아 보유기간 기준 해석은 제한됩니다.")
        elif not request.entry_time:
            warnings.append("정확한 매수시간이 입력되지 않아 해당 날짜 기준으로 분석했습니다.")

        return TradeContext(
            entry_price=entry_price,
            current_price=request.current_price,
            entry_date=request.entry_date,
            entry_time=request.entry_time,
            entry_datetime=request.entry_datetime,
            analysis_datetime=request.analysis_datetime,
            holding_calendar_days=user_context.holding_calendar_days,
            holding_trading_days=user_context.holding_trading_days,
            pnl_pct=user_context.pnl_pct,
            pnl_amount=pnl_amount,
            position_state=user_context.position_state or "unknown",
            trade_timing_quality=timing_quality,
            time_since_entry_label=time_label,
            entry_time_assumption="날짜 기준" if request.entry_date and not request.entry_time else None,
            since_entry_summary={
                "label": "내 포지션 기준",
                "holding_calendar_days": user_context.holding_calendar_days,
                "holding_trading_days": user_context.holding_trading_days,
            },
            warnings=warnings,
        )

    def _build_position_basis(
        self,
        request: UserRequest,
        user_context,
        trade_context: TradeContext,
        original_request: UserRequest | None = None,
    ) -> dict:
        original_current = original_request.current_price if original_request is not None else request.current_price
        return {
            "title": "내 포지션 기준",
            "entry_price": trade_context.entry_price,
            "current_price": request.current_price,
            "current_price_source": (
                "market_data"
                if original_current is None and request.current_price is not None
                else "missing"
                if request.current_price is None
                else "user_input"
            ),
            "pnl_pct": user_context.pnl_pct,
            "position_state": user_context.position_state,
            "holding_calendar_days": user_context.holding_calendar_days,
            "holding_trading_days": user_context.holding_trading_days,
            "primary_question": user_context.primary_question,
            "warnings": user_context.warnings,
        }

    def _build_30s_summary(self, request, user_context, first_signal, conflicts, criteria) -> dict:
        return {
            "title": "30초 요약",
            "position": user_context.position_state,
            "pnl_pct": user_context.pnl_pct,
            "first_check": first_signal.signal_id if first_signal else None,
            "first_check_name": first_signal.interpretation if first_signal else "확인할 핵심 신호가 부족합니다.",
            "conflict_count": len(conflicts or []),
            "criteria": [c.label for c in (criteria or [])[:3]],
        }

    def _build_next_checks(self, decision_criteria, user_context) -> list[str]:
        checks: list[str] = []
        for criteria in decision_criteria or []:
            for item in criteria.confirmation_conditions:
                if item not in checks:
                    checks.append(item)
                if len(checks) >= 3:
                    return checks
        return list(user_context.priority_focus[:3])

    def _direction_label(self, direction: str | None) -> str:
        return {"sell": "순매도", "buy": "순매수", "neutral": "중립"}.get(direction or "", direction or "미정의")

    def _format_krw_amount(self, amount: float | int | None) -> str:
        if amount is None:
            return "금액 미정의"
        value = abs(float(amount))
        sign = "-" if float(amount) < 0 else ""
        if value >= 1_000_000_000_000:
            return f"{sign}{value / 1_000_000_000_000:.2f}조원"
        if value >= 100_000_000:
            return f"{sign}{value / 100_000_000:.0f}억원"
        return f"{sign}{value:,.0f}원"

    def _flow_detail_sentence(self, label: str, direction: str | None, days: int | None, amount: float | int | None) -> str:
        direction_label = self._direction_label(direction)
        day_text = f"{days}거래일 연속 " if days else ""
        amount_text = self._format_krw_amount(amount)
        if direction == "sell":
            read = "가격 반등을 눌러둘 수 있는 압력입니다."
        elif direction == "buy":
            read = "가격을 받치는 완충 신호로 볼 수 있습니다."
        else:
            read = "방향성이 뚜렷하지 않아 가격 반응 쪽 설명력이 더 커집니다."
        return f"{label}: {day_text}{direction_label}, 누적 {amount_text}. {read}"

    def _to_float(self, value) -> float | None:
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def _gap_pct(self, gap: float, current: float | None) -> float | None:
        if not current:
            return None
        try:
            return abs(gap) / abs(current) * 100
        except ZeroDivisionError:
            return None

    def _build_market_detail_brief(
        self,
        raw_data,
        user_context,
        request=None,
        scored_signals=None,
        conflicts=None,
        pattern_result=None,
    ) -> dict:
        flow = raw_data.flow_data or {}
        price = raw_data.price_data or {}
        tech = raw_data.technical_data or {}
        disclosure = raw_data.disclosure_data or {}
        news = raw_data.news_data or {}
        analysis_date = None
        if raw_data.calendar_context is not None:
            analysis_date = raw_data.calendar_context.analysis_date
        flow_date = flow.get("data_date") or analysis_date or "분석일 기준"
        price_date = price.get("data_date") or analysis_date or "분석일 기준"

        bullets = [
            self._flow_detail_sentence(
                "외국인",
                flow.get("foreign_direction"),
                flow.get("foreign_streak_days"),
                flow.get("foreign_cumulative_amount_krw"),
            ),
            self._flow_detail_sentence(
                "기관",
                flow.get("institution_direction"),
                flow.get("institution_streak_days"),
                flow.get("institution_cumulative_amount_krw"),
            ),
            self._flow_detail_sentence(
                "개인",
                flow.get("retail_direction"),
                None,
                flow.get("retail_cumulative_amount_krw"),
            ),
        ]

        support = price.get("recent_support")
        resistance = price.get("recent_resistance")
        current = price.get("current_price")
        price_sanity_limited = price.get("position_price_sanity_status") == "implausible_vs_entry_price"
        if price_sanity_limited:
            bullets.append(
                "가격 위치: 시장 현재가가 입력 평균가와 크게 어긋나 손익률 계산에는 반영하지 않았습니다. "
                "가격·지지선·저항선 수치는 데이터 점검 항목으로만 둡니다."
            )
        elif current and support and resistance:
            support_gap = current - support
            resistance_gap = resistance - current
            if support_gap <= resistance_gap:
                price_read = f"가격은 지지선 {support:,.0f}원에 더 가깝습니다. 지지선까지 거리는 {support_gap:,.0f}원입니다."
            else:
                price_read = f"가격은 저항선 {resistance:,.0f}원에 더 가깝습니다. 저항선까지 거리는 {resistance_gap:,.0f}원입니다."
            bullets.append(f"가격 위치({price_date}): 현재가 {current:,.0f}원. {price_read}")

        if price_sanity_limited:
            bullets.append("추세 위치: 가격 원천이 포지션 기준과 맞지 않아 이동평균 해석도 보조 정보로만 표시합니다.")
        elif tech.get("ma20") and current:
            if current < tech["ma20"]:
                bullets.append(f"추세 위치: 현재가는 20일선 {tech['ma20']:,.0f}원 아래입니다. 반등 단서보다 추세 회복 여부가 앞에 놓이는 위치입니다.")
            else:
                bullets.append(f"추세 위치: 현재가는 20일선 {tech['ma20']:,.0f}원 위입니다. 단기 추세 훼손은 제한적입니다.")
        if tech.get("rsi") is not None:
            bullets.append(f"RSI: {tech['rsi']}입니다. 낮을수록 단기 반등 단서가 생기지만 수급 압력을 단독으로 뒤집지는 못합니다.")

        disclosures = disclosure.get("recent_material_disclosures") or []
        for item in disclosures[:2]:
            bullets.append(
                f"공시({item.get('date', '일자 미정')}): {item.get('title', '공시')} - {item.get('description', '내용 제한')}. "
                "뉴스보다 공식성이 높은 확인 자료입니다."
            )
        upcoming = disclosure.get("upcoming_event") or {}
        if upcoming:
            bullets.append(
                f"예정 공시({upcoming.get('date', '일자 미정')}): {upcoming.get('title', '공시 예정')}. "
                "해당 일정 이후 실적·사업 설명이 다시 가격에 반영될 수 있는 기준점입니다."
            )

        if news:
            main_news = news.get("main_news_title") or "주요 뉴스 제목 제한"
            days_ago = news.get("main_news_days_ago")
            reacted = news.get("price_reacted_after_news")
            reaction = "가격 반응이 이미 관찰됨" if reacted else "가격 반응이 뚜렷하게 확인되지 않음"
            company = getattr(request, "company_name", None) or getattr(request, "symbol", None)
            profile = self.stock_profile_engine._known_company_profile(getattr(request, "symbol", None), company)
            if self.stock_profile_engine.news_title_is_relevant(main_news, company, profile):
                bullets.append(
                    f"뉴스: '{main_news}'({days_ago}일 전), 긍정 {news.get('positive_count', 0)}건·부정 {news.get('negative_count', 0)}건. "
                    f"{reaction}. 뉴스가 새 악재인지 선반영 재료인지 구분하는 근거입니다."
                )
            else:
                bullets.append(
                    f"뉴스: 검색 결과에 종목과 직접 연결성이 약한 제목이 섞였습니다. "
                    f"긍정 {news.get('positive_count', 0)}건·부정 {news.get('negative_count', 0)}건 수치는 참고로만 두고, 현재 해석은 공시·수급·가격 위치에 더 무게를 둡니다."
                )

        institution_breakdown = flow.get("institution_breakdown") or flow.get("institution_detail")
        data_gaps = []
        if not institution_breakdown:
            data_gaps.append("기관 세부 주체(투신·사모·연기금 등)는 현재 원천 응답에 없어 기관 합산으로만 해석했습니다.")

        analyst_lens = self._build_analyst_lens(raw_data, user_context, request, pattern_result)
        source_readiness = self._build_source_readiness(raw_data, flow)

        title = "수급·가격·공시·뉴스를 같은 시간축으로 엮은 현재 상황"
        summary = (
            f"{flow_date} 수급 기준으로 외국인과 기관의 방향을 먼저 보고, "
            "가격 위치와 공시 일정을 함께 묶어 현재 신호가 새 변화인지 이미 반영된 재료인지 구분합니다."
        )
        return {
            "title": title,
            "summary": summary,
            "as_of": {"flow": flow_date, "price": price_date},
            "analyst_lens": analyst_lens,
            "source_readiness": source_readiness,
            "bullets": bullets[:10],
            "data_gaps": data_gaps,
        }

    def _build_analyst_lens(self, raw_data, user_context, request=None, pattern_result=None) -> list[str]:
        flow = raw_data.flow_data or {}
        price = raw_data.price_data or {}
        tech = raw_data.technical_data or {}
        disclosure = raw_data.disclosure_data or {}
        news = raw_data.news_data or {}
        lens: list[str] = []

        foreign_amount = self._to_float(flow.get("foreign_cumulative_amount_krw"))
        institution_amount = self._to_float(flow.get("institution_cumulative_amount_krw"))
        retail_amount = self._to_float(flow.get("retail_cumulative_amount_krw"))
        foreign_dir = flow.get("foreign_direction")
        institution_dir = flow.get("institution_direction")

        if foreign_dir == "sell" and institution_dir == "buy" and foreign_amount is not None and institution_amount is not None:
            if abs(foreign_amount) >= abs(institution_amount) * 1.5:
                lens.append(
                    "수급 주도성: 기관 매수가 붙었지만 외국인 매도 금액이 더 큽니다. "
                    "지금 가격을 설명하는 힘은 방어보다 물량 부담 쪽에 더 가깝습니다."
                )
            elif abs(institution_amount) > abs(foreign_amount):
                lens.append(
                    "수급 주도성: 외국인 매도보다 기관 매수 금액이 큽니다. "
                    "가격이 바로 밀리지 않는다면 기관 쪽 방어력이 실제로 작동하는지 보는 구간입니다."
                )
            else:
                lens.append(
                    "수급 주도성: 외국인 매도와 기관 매수가 비슷한 크기로 맞섭니다. "
                    "방향보다 다음 거래일의 지속성과 거래량이 더 중요한 상태입니다."
                )
        elif foreign_dir == "sell" and foreign_amount is not None:
            lens.append(
                f"수급 주도성: 외국인 쪽에서 {self._format_krw_amount(foreign_amount)} 규모의 매도 압력이 확인됩니다. "
                "단기 가격 설명은 수급 이탈 여부에서 먼저 시작됩니다."
            )

        if foreign_dir == "sell" and retail_amount is not None and retail_amount > 0:
            lens.append(
                "수급 흡수 구조: 개인 매수가 외국인 물량을 받아내는 모양입니다. "
                "이 구조에서는 가격이 버티는지보다 외국인 매도 강도가 줄어드는지가 더 선명한 단서입니다."
            )

        current = self._to_float(price.get("current_price"))
        support = self._to_float(price.get("recent_support"))
        resistance = self._to_float(price.get("recent_resistance"))
        if current and support and resistance:
            support_gap = current - support
            resistance_gap = resistance - current
            if support_gap >= 0 and support_gap <= resistance_gap:
                pct = self._gap_pct(support_gap, current)
                pct_text = f", 약 {pct:.1f}%" if pct is not None else ""
                lens.append(
                    f"가격 압력 위치: 현재가는 지지선까지 {support_gap:,.0f}원{pct_text} 남아 있습니다. "
                    "반등보다 지지선 재확인이 먼저 읽히는 위치입니다."
                )
            elif resistance_gap >= 0:
                pct = self._gap_pct(resistance_gap, current)
                pct_text = f", 약 {pct:.1f}%" if pct is not None else ""
                lens.append(
                    f"가격 압력 위치: 현재가는 저항선까지 {resistance_gap:,.0f}원{pct_text} 남아 있습니다. "
                    "추세 회복을 말하려면 저항선 접근과 거래량 동반이 같이 보여야 합니다."
                )

        rsi = self._to_float(tech.get("rsi"))
        if rsi is not None and rsi <= 35 and foreign_dir == "sell":
            lens.append(
                f"반등 단서 품질: RSI {rsi:.0f}는 낮은 편이라 기술적 되돌림 단서는 있습니다. "
                "다만 외국인 매도가 이어져, 이 단서는 중심 판단이 아니라 수급 둔화 여부와 함께 읽어야 합니다."
            )

        negative_count = int(news.get("negative_count") or 0)
        positive_count = int(news.get("positive_count") or 0)
        if negative_count > positive_count and news.get("price_reacted_after_news"):
            lens.append(
                f"뉴스 반영도: 부정 뉴스 {negative_count}건이 긍정 뉴스 {positive_count}건보다 많고 가격 반응도 이미 확인됐습니다. "
                "새 악재 하나보다, 반응 이후에도 매도세가 남아 있는지가 현재 해석의 핵심입니다."
            )

        upcoming = disclosure.get("upcoming_event") or {}
        recent = disclosure.get("recent_material_disclosures") or []
        if upcoming:
            recent_text = ""
            if recent:
                first = recent[0]
                recent_text = f"{first.get('date', '최근')} {first.get('title', '공시')} 이후 "
            lens.append(
                f"이벤트 재평가: {recent_text}{upcoming.get('date', '일자 미정')} {upcoming.get('title', '예정 공시')} 일정이 남아 있습니다. "
                "시장은 이미 나온 악재보다 다음 공시에서 확인될 숫자와 설명을 다시 가격에 반영할 수 있습니다."
            )

        cases = getattr(pattern_result, "representative_cases", []) if pattern_result is not None else []
        if cases:
            case = cases[0]
            issue = case.get("issue") or case.get("situation") or case.get("label")
            if issue:
                lens.append(
                    f"과거 사례 맥락: 유사 표본의 대표 이슈는 '{issue}'였습니다. "
                    "현재 해석도 단일 신호보다 실적 이슈, 외국인 수급, 지지선 반응을 함께 묶어 보는 쪽이 맞습니다."
                )

        return lens[:6]

    def _build_source_readiness(self, raw_data, flow) -> list[str]:
        readiness: list[str] = []
        quality = raw_data.data_quality or {}
        live_sources = quality.get("live_sources_used") or []
        fallback_sources = quality.get("fallback_sources_used") or []
        if live_sources:
            readiness.append(f"실시간 연결: {', '.join(live_sources[:4])} 원천이 이번 브리핑에 반영됐습니다.")
        if fallback_sources:
            readiness.append(f"보완 데이터: {', '.join(fallback_sources[:4])}로 빠진 원천을 메웠습니다.")
        if not flow.get("institution_breakdown") and not flow.get("institution_detail"):
            readiness.append("기관 세부 주체: 투신·사모·연기금 분리는 아직 미연결이라 기관 합산까지만 읽었습니다.")
        if not flow.get("short_balance") and not flow.get("short_selling_value") and not flow.get("stock_lending_balance"):
            readiness.append("공매도·대차잔고: 현재 원천 응답에는 없어 압박 여부를 실제 신호로 쓰지 않았습니다.")
        return readiness[:4]

    def _build_since_entry_changes(self, request, user_context, raw_data) -> list[str]:
        """매수 이후 새로 확인된 변화를 실제 시장 데이터에서 도출한다.

        진입일이 없으면 보유기간 기준 해석이 불가하므로 한계만 안내한다.
        """
        if not request.entry_date:
            return ["진입일이 입력되지 않아 매수 이후 변화는 보유기간 기준으로 해석하지 않았습니다."]

        changes: list[str] = []
        flow = raw_data.flow_data or {}
        if flow.get("foreign_direction") == "sell" and flow.get("foreign_streak_days", 0) >= 2:
            changes.append("외국인 순매도 지속")
        if flow.get("institution_direction") == "sell" and flow.get("institution_streak_days", 0) >= 2:
            changes.append("기관 순매도 지속")

        tech = raw_data.technical_data or {}
        price = (raw_data.price_data or {}).get("current_price")
        if tech.get("ma20") and price and price < tech["ma20"]:
            changes.append("20일선 하회")
        rsi = tech.get("rsi")
        if rsi is not None and rsi <= 35:
            changes.append("RSI 과매도 구간 접근")

        disc = raw_data.disclosure_data or {}
        if disc.get("upcoming_event"):
            changes.append("예정 공시 이벤트 확인")

        if not changes:
            changes.append("진입 이후 새로 확인된 두드러진 신호 변화는 없습니다.")
        return changes[:4]

    def _build_data_source_status(self, raw_data) -> dict:
        dataset_quality = {}
        for name, quality in (raw_data.dataset_quality or {}).items():
            dataset_quality[name] = {
                "source": quality.source,
                "dataset": quality.dataset,
                "is_available": quality.is_available,
                "quality_status": quality.quality_status,
                "quality_score": quality.quality_score,
                "completeness_score": quality.completeness_score,
                "freshness_score": quality.freshness_score,
                "schema_validity_score": quality.schema_validity_score,
                "cross_source_consistency_score": quality.cross_source_consistency_score,
                "source_reliability_score": quality.source_reliability_score,
                "data_date": quality.data_date,
                "warnings": quality.warnings,
            }
            if quality.error:
                dataset_quality[name]["reason"] = quality.error
        return {
            "source": raw_data.data_quality.get("source") if raw_data.data_quality else None,
            "global_quality_score": raw_data.global_quality_score,
            "global_quality_status": raw_data.global_quality_status,
            "dataset_quality": dataset_quality,
            "live_sources_used": raw_data.data_quality.get("live_sources_used", []) if raw_data.data_quality else [],
            "fallback_sources_used": raw_data.data_quality.get("fallback_sources_used", []) if raw_data.data_quality else [],
            "warnings": raw_data.global_warnings,
        }

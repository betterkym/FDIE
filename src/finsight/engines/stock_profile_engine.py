class StockProfileEngine:
    """Builds a stock-level reading brief from already-connected data.

    This engine does not create buy/sell calls. It explains what kind of
    stock is being read, which current issue is visible in the data, and
    which high-value data is still missing.
    """

    def build_profile_brief(self, request, raw_data, pattern_result) -> dict:
        company = request.company_name or request.symbol
        profile = self._known_company_profile(request.symbol, company)
        flow = raw_data.flow_data or {}
        price = raw_data.price_data or {}
        tech = raw_data.technical_data or {}
        disclosure = raw_data.disclosure_data or {}
        news = raw_data.news_data or {}

        traits: list[str] = []
        for key in ("business", "style"):
            if profile.get(key):
                traits.append(profile[key])

        dominant_flow = self._dominant_flow(flow)
        if dominant_flow and dominant_flow[1] > 0:
            label, amount, direction = dominant_flow
            signed_amount = -amount if direction == "sell" else amount
            traits.append(
                f"이번 데이터에서는 {label} 수급 금액이 가장 크게 잡혔습니다"
                f"({self._direction_label(direction)}, 누적 {self._format_krw_amount(signed_amount)})."
            )

        traits.extend(self._price_traits(price, tech))
        pattern_notes = self._pattern_notes(pattern_result)

        gaps = self._data_gaps(profile, flow)
        return {
            "title": f"{company}를 먼저 이렇게 읽습니다",
            "lead": f"{company}는 {profile.get('short') or '현재 연결된 시장 데이터로 성격을 읽어야 하는 종목'}입니다.",
            "current_driver": self._current_driver(news, disclosure, flow, company, profile),
            "traits": traits[:5],
            "pattern_notes": pattern_notes[:3],
            "tags": profile.get("tags", [])[:4],
            "data_gaps": gaps[:4],
            "signal_map": self._signal_map(),
        }

    def _dominant_flow(self, flow: dict) -> tuple[str, float, str | None] | None:
        candidates = [
            ("외국인", abs(float(flow.get("foreign_cumulative_amount_krw") or 0)), flow.get("foreign_direction")),
            ("기관", abs(float(flow.get("institution_cumulative_amount_krw") or 0)), flow.get("institution_direction")),
            ("개인", abs(float(flow.get("retail_cumulative_amount_krw") or 0)), flow.get("retail_direction")),
        ]
        return max(candidates, key=lambda item: item[1]) if candidates else None

    def _current_driver(self, news: dict, disclosure: dict, flow: dict, company: str, profile: dict) -> str:
        issue_parts: list[str] = []
        weak_news_note = ""
        main_news = news.get("main_news_title")
        if main_news:
            if self.news_title_is_relevant(main_news, company, profile):
                days_ago = news.get("main_news_days_ago")
                reacted = news.get("price_reacted_after_news")
                reaction = "가격 반응이 이미 한 차례 확인된" if reacted else "가격 반응이 아직 뚜렷하지 않은"
                days = f"({days_ago}일 전)" if days_ago is not None else ""
                issue_parts.append(f"{reaction} '{main_news}' 뉴스{days}")
            else:
                weak_news_note = "뉴스 검색 결과에는 종목과 직접 연결성이 약한 제목이 섞여 있어, 이번 브리핑에서는 뉴스보다 공시·수급을 더 앞에 둡니다."

        recent_disclosures = disclosure.get("recent_material_disclosures") or []
        if recent_disclosures:
            latest = recent_disclosures[0]
            issue_parts.append(
                f"{latest.get('date', '최근')} {latest.get('title', '공시')}"
                f"({latest.get('description', '내용 제한')})"
            )

        upcoming = disclosure.get("upcoming_event") or {}
        if upcoming:
            issue_parts.append(f"{upcoming.get('date', '일자 미정')} {upcoming.get('title', '예정 공시')}")

        flow_read = self._flow_driver(flow)
        if flow_read:
            issue_parts.append(flow_read)

        if issue_parts and weak_news_note:
            return f"{weak_news_note} 지금 가격을 더 잘 설명하는 쪽은 {', '.join(issue_parts[:3])}입니다."
        if issue_parts:
            return f"최근 주가를 움직이는 핵심 축은 {', '.join(issue_parts[:3])}입니다."
        if weak_news_note:
            return f"{weak_news_note} 현재는 공시·수급·가격 위치가 더 설명력이 큽니다."
        if not issue_parts:
            return "최근 주가를 움직인 핵심 이슈는 현재 연결된 뉴스·공시 데이터만으로는 특정하기 어렵습니다."
        return f"최근 주가를 움직이는 핵심 축은 {', '.join(issue_parts[:3])}입니다."

    def news_title_is_relevant(self, title: str | None, company: str | None, profile: dict | None = None) -> bool:
        text = self._compact_key(title)
        if not text:
            return False

        tokens = set()
        company_text = company or ""
        if company_text:
            tokens.add(self._compact_key(company_text))
            if company_text.endswith("전자"):
                tokens.add(self._compact_key(company_text[:-2]))
        for tag in (profile or {}).get("tags", []) or []:
            for part in str(tag).replace("/", " ").split():
                if len(part) >= 2:
                    tokens.add(self._compact_key(part))
        for token in (profile or {}).get("news_keywords", []) or []:
            tokens.add(self._compact_key(token))

        return any(token and token in text for token in tokens)

    def _compact_key(self, value: str | None) -> str:
        return "".join(str(value or "").lower().split())

    def _flow_driver(self, flow: dict) -> str:
        foreign_direction = flow.get("foreign_direction")
        foreign_days = flow.get("foreign_streak_days")
        foreign_amount = flow.get("foreign_cumulative_amount_krw")
        if foreign_direction == "sell" and foreign_amount:
            day_text = f"{foreign_days}거래일 연속 " if foreign_days else ""
            amount = -abs(float(foreign_amount))
            return f"외국인 {day_text}순매도({self._format_krw_amount(amount)})"
        if foreign_direction == "buy" and foreign_amount:
            day_text = f"{foreign_days}거래일 연속 " if foreign_days else ""
            amount = abs(float(foreign_amount))
            return f"외국인 {day_text}순매수({self._format_krw_amount(amount)})"
        return ""

    def _price_traits(self, price: dict, tech: dict) -> list[str]:
        traits: list[str] = []
        current = price.get("current_price")
        support = price.get("recent_support")
        resistance = price.get("recent_resistance")
        if price.get("position_price_sanity_status") == "implausible_vs_entry_price":
            traits.append("시장 현재가가 입력 평균가와 크게 어긋나, 가격 위치는 손익 판단보다 데이터 점검 항목으로 먼저 둡니다.")
            return traits
        if current and support and resistance and resistance > support:
            location = (float(current) - float(support)) / (float(resistance) - float(support))
            if location <= 0.35:
                traits.append("현재 가격은 최근 박스권 하단에 가까워, 지지선 유지 여부가 해석의 출발점입니다.")
            elif location >= 0.65:
                traits.append("현재 가격은 최근 박스권 상단에 가까워, 저항선 돌파보다 가격 부담 해소 여부가 먼저 읽힙니다.")
            else:
                traits.append("현재 가격은 최근 지지선과 저항선 사이 중간 구간에 있어, 수급 변화가 방향을 가르는 위치입니다.")

        if tech.get("rsi") is not None:
            rsi = float(tech["rsi"])
            if rsi <= 35:
                traits.append("RSI는 낮은 구간이라 단기 반등 단서는 있지만, 수급이 계속 눌리면 반등의 신뢰도는 제한됩니다.")
            elif rsi >= 70:
                traits.append("RSI는 높은 구간이라 추세가 강해도 단기 과열 부담을 함께 봐야 합니다.")
        return traits

    def _pattern_notes(self, pattern_result) -> list[str]:
        if pattern_result is None:
            return []
        outcomes = pattern_result.outcomes or {}
        notes: list[str] = []
        volatility = outcomes.get("volatility")
        if volatility is not None:
            if float(volatility) >= 7:
                notes.append(f"유사 사례의 변동성은 {float(volatility):.1f}%로 큰 편입니다. 뉴스·공시 전후의 흔들림을 넓게 잡아야 하는 표본입니다.")
            elif float(volatility) >= 4:
                notes.append(f"유사 사례의 변동성은 {float(volatility):.1f}%로 중간 이상입니다. 한두 거래일 움직임보다 수급 지속성이 더 중요합니다.")
            else:
                notes.append(f"유사 사례의 변동성은 {float(volatility):.1f}%로 제한적입니다. 급등락보다 누적 신호의 방향성이 더 중요합니다.")

        up_ratio = outcomes.get("up_ratio")
        down_ratio = outcomes.get("down_ratio")
        if up_ratio is not None and down_ratio is not None:
            notes.append(
                f"유사 사례 분포는 상승 {up_ratio}%, 하락 {down_ratio}%입니다. "
                "예측값이 아니라 현재 신호 조합이 과거에 어떤 폭으로 흔들렸는지 보는 참고선입니다."
            )

        cases = getattr(pattern_result, "representative_cases", []) or []
        if cases:
            first_case = cases[0]
            notes.append(
                f"가장 가까운 사례 유형은 '{first_case.get('label', '유형 미정')}'입니다. "
                f"{first_case.get('issue', '이슈 설명 제한')}"
            )
        return notes

    def _data_gaps(self, profile: dict, flow: dict) -> list[str]:
        gaps = []
        if not profile.get("business"):
            gaps.append("회사 사업 개요 원천이 연결되지 않아 종목명과 시장 데이터 중심으로 브리핑했습니다.")
        if not flow.get("institution_breakdown") and not flow.get("institution_detail"):
            gaps.append("기관 세부 주체별 매매는 현재 원천 데이터에 없어 기관 합산으로만 읽었습니다.")
        gaps.append("공매도 거래, 공매도 순보유잔고, 대차잔고는 아직 원천 데이터가 연결되지 않아 본문 신호에는 넣지 않았습니다.")
        gaps.append("장중 시간대별 강세, 프리/애프터 변동성, 호가 두께는 현재 수집 데이터에 없어 단정하지 않았습니다.")
        return gaps

    def _signal_map(self) -> list[dict]:
        return [
            {
                "layer": "현재 반영",
                "signals": "가격 위치, 투자자별 합산 수급, RSI/이동평균, 뉴스 반응, DART 공시, 유사 사례",
                "reading": "지금 리포트 본문에서 실제 해석에 사용한 신호입니다.",
            },
            {
                "layer": "연결 후보",
                "signals": "공매도 거래대금, 공매도 순보유잔고, 대차잔고 증감, 대차 상환 압력",
                "reading": "하락 베팅이 누적되는지, 되돌림 압력이 생기는지 읽는 축입니다. 원천 데이터 연결 전에는 판단에 넣지 않습니다.",
            },
            {
                "layer": "연결 후보",
                "signals": "프로그램매매, ETF 리밸런싱, 외국인 보유율 변화, 기관 세부 주체별 매매",
                "reading": "일시적 기계 매매인지, 특정 주체의 포지션 변화인지 구분하는 축입니다.",
            },
            {
                "layer": "연결 후보",
                "signals": "장중 시간대별 체결 강도, 호가 잔량, 시초·오후장 상대 강도",
                "reading": "하루 안에서 어느 시간대에 매수·매도 압력이 커지는지 보는 축입니다.",
            },
        ]

    def _known_company_profile(self, symbol: str | None, company: str | None) -> dict:
        profiles = {
            "005930": {
                "short": "반도체, 스마트폰, 디스플레이, 가전이 함께 움직이는 대형 제조주",
                "business": "사업 구조상 메모리 반도체 사이클과 글로벌 IT 수요, 환율, 외국인 수급의 영향을 크게 받습니다.",
                "style": "시가총액과 거래대금이 큰 종목이라 단일 뉴스보다 실적 방향, 업황, 외국인 수급이 같이 맞을 때 해석력이 높아집니다.",
                "tags": ["반도체 사이클", "대형주", "외국인 수급 민감", "실적 확인형"],
                "news_keywords": ["삼성전자", "삼성", "반도체", "메모리", "HBM", "D램", "낸드", "갤럭시", "파운드리"],
            },
            "000660": {
                "short": "메모리 반도체 업황과 AI 서버 수요에 민감한 대형 반도체주",
                "business": "DRAM·NAND 가격, AI 서버 투자, 글로벌 반도체 재고 사이클이 주가 설명력의 큰 축입니다.",
                "style": "업황 기대가 먼저 반영되는 경우가 많아 실적 발표 전후의 기대치 차이가 중요합니다.",
                "tags": ["메모리 반도체", "AI 수요", "업황 민감", "외국인 수급"],
                "news_keywords": ["SK하이닉스", "하이닉스", "반도체", "메모리", "HBM", "D램", "낸드", "AI"],
            },
            "035420": {
                "short": "검색, 커머스, 콘텐츠, 클라우드를 함께 가진 인터넷 플랫폼주",
                "business": "광고 경기, 커머스 성장률, AI·클라우드 투자 비용, 규제 이슈가 함께 작동합니다.",
                "style": "실적보다 성장률 둔화나 비용 통제에 대한 시장 해석이 주가를 크게 흔들 수 있습니다.",
                "tags": ["플랫폼", "광고 경기", "규제 민감", "성장률 확인형"],
                "news_keywords": ["NAVER", "네이버", "검색", "커머스", "웹툰", "클라우드", "AI"],
            },
            "035720": {
                "short": "메신저, 콘텐츠, 커머스, 금융 플랫폼 이슈가 함께 반영되는 플랫폼주",
                "business": "광고·콘텐츠 매출, 비용 구조, 계열사 이슈, 규제 리스크가 가격 해석의 주요 축입니다.",
                "style": "뉴스와 규제 이슈의 영향이 커서 가격 반응이 빠르게 나타난 뒤 수급으로 재확인되는 경우가 많습니다.",
                "tags": ["플랫폼", "규제 민감", "뉴스 민감", "비용 구조"],
                "news_keywords": ["카카오", "톡비즈", "모빌리티", "페이", "엔터", "플랫폼", "규제"],
            },
        }
        if symbol in profiles:
            return profiles[symbol]
        if company in {"NAVER", "네이버"}:
            return profiles["035420"]
        return {"short": "", "business": "", "style": "", "tags": []}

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

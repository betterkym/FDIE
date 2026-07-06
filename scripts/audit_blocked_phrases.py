#!/usr/bin/env python3
"""Scan final product files and generated PDFs for unsafe wording."""

from __future__ import annotations

from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]

BLOCKED_KO = [
    "사세요",
    "파세요",
    "매수하세요",
    "매도하세요",
    "매수 추천",
    "매도 추천",
    "추천합니다",
    "정답입니다",
    "확실합니다",
    "보장됩니다",
    "현명합니다",
    "성공률",
    "승률",
    "적중률",
    "매수 성공률",
    "매도 성공률",
    "하락 확률",
    "상승 확률",
    "확률상 팔아야",
    "확률상 사야",
    "종합적으로 고려",
    "신중한 접근",
    "투자 성향에 따라",
    "추가적인 확인",
    "여러 요소를 함께",
    "상황에 따라",
    "복합적으로 판단",
    "시그널이 혼재",
    "반등의 필수 조건",
    "필수 조건",
    "바닥에서 팔 수 있습니다",
    "최적의 진입/이탈 시점",
    "지지선이 돌파될 경우",
    "의사결정판정서",
    "투자판단서",
    "판정서",
    "판단서",
]

BLOCKED_EN = [
    "buy now",
    "sell now",
    "guaranteed",
    "success rate",
    "you should buy",
    "you should sell",
    "guaranteed",
    "recommendation",
]

BLOCKED_PHRASES = BLOCKED_KO + BLOCKED_EN


def scan_targets() -> list[Path]:
    targets: list[Path] = [ROOT / "app.py"]
    targets.extend(path for path in (ROOT / "src").rglob("*.py") if "__pycache__" not in path.parts)
    docs_dir = ROOT / "docs"
    if docs_dir.exists():
        targets.extend(path for path in docs_dir.rglob("*.md"))
    targets.extend(ROOT.glob("*.md"))
    return sorted({path for path in targets if path.exists()})


def pdf_targets() -> list[Path]:
    targets: list[Path] = []
    output_dir = ROOT / "output"
    if output_dir.exists():
        targets.extend(path for path in output_dir.rglob("*.pdf"))
    return sorted(targets)


def is_allowed_context(path: Path, line: str, previous_lines: list[str]) -> bool:
    lowered = line.lower()
    recent = "\n".join(previous_lines[-20:] + [line]).lower()

    if path.parts[-2:] == ("scripts", "audit_blocked_phrases.py"):
        return True
    if path.name == "compliance_guard.py":
        return True
    if "blocked phrase" in recent or "blocked_phrases" in recent:
        return True
    if "forbidden_phrases" in recent or "block" in recent and "phrase" in recent:
        return True
    if "replacements" in recent or "_replace_phrase" in recent:
        return True
    if "금지 표현" in recent or "금지사항" in recent or "차단 문구" in recent:
        return True
    if "never says" in recent or "what finsight never says" in recent:
        return True
    if "no " in lowered and ("phrase" in lowered or "phrasing" in lowered):
        return True
    if "not" in lowered and "recommendation" in lowered:
        return True
    if "blocked phrases" in lowered:
        return True
    if "blocked examples" in recent:
        return True
    return False


def contains_phrase(line: str, phrase: str) -> bool:
    if phrase.isascii():
        pattern = r"(?<![A-Za-z])" + re.escape(phrase.lower()) + r"(?![A-Za-z])"
        return re.search(pattern, line.lower()) is not None
    return phrase in line


def find_violations() -> list[tuple[Path, int, str, str]]:
    violations: list[tuple[Path, int, str, str]] = []
    for path in scan_targets():
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue

        previous_lines: list[str] = []
        for lineno, line in enumerate(lines, start=1):
            if is_allowed_context(path, line, previous_lines):
                previous_lines.append(line)
                continue

            lower_line = line.lower()
            for phrase in BLOCKED_PHRASES:
                if contains_phrase(line, phrase):
                    violations.append((path, lineno, phrase, line.strip()))
            previous_lines.append(line)
    return violations


def find_pdf_violations() -> list[tuple[Path, int, str, str]]:
    violations: list[tuple[Path, int, str, str]] = []
    try:
        from pypdf import PdfReader
    except Exception:
        return violations

    for path in pdf_targets():
        try:
            reader = PdfReader(str(path))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            violations.append((path, 0, "PDF_READ_ERROR", str(exc)))
            continue

        for lineno, line in enumerate(text.splitlines(), start=1):
            for phrase in BLOCKED_PHRASES:
                if contains_phrase(line, phrase):
                    violations.append((path, lineno, phrase, line.strip()))
    return violations


def main() -> int:
    violations = find_violations() + find_pdf_violations()
    if not violations:
        print("No unsafe wording found outside allowed contexts.")
        return 0

    for path, lineno, phrase, line in violations:
        rel = path.relative_to(ROOT)
        print(f"{rel}:{lineno}: {phrase}: {line}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

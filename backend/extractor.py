"""Kira-style structured legal field extraction across segmented contract clauses."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class ExtractedSpan:
    """Represents a single structured legal value extracted from a clause."""

    clause_index: int
    field_name: str
    extracted_value: str
    normalized_number: Optional[float]
    source_snippet: str
    confidence: float


_WORD_NUMBERS: Dict[str, int] = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "ten": 10,
    "fifteen": 15,
    "thirty": 30,
    "forty-five": 45,
    "sixty": 60,
    "ninety": 90,
}


def _parse_number(token: str) -> Optional[float]:
    cleaned = token.strip().lower()
    if cleaned in _WORD_NUMBERS:
        return float(_WORD_NUMBERS[cleaned])
    try:
        return float(cleaned)
    except ValueError:
        return None


def _snippet(text: str, start: int, end: int, pad: int = 45) -> str:
    lo = max(0, start - pad)
    hi = min(len(text), end + pad)
    chunk = text[lo:hi].replace("\n", " ").strip()
    return ("..." if lo > 0 else "") + chunk + ("..." if hi < len(text) else "")


def extract_fields_from_clauses(clauses: List[object]) -> List[ExtractedSpan]:
    """Extract structured legal fields (Governing Law, Caps, Notice Days, Survival, etc.)."""
    results: List[ExtractedSpan] = []
    seen_fields: set[str] = set()

    for clause in clauses:
        idx = int(getattr(clause, "clause_index"))
        text = str(getattr(clause, "text"))

        # 1. Governing Law
        gov_match = re.search(
            r"laws\s+of\s+(?:the\s+)?(State\s+of\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?|Commonwealth\s+of\s+[A-Z][a-z]+|[A-Z][a-z]+\s+law)",
            text,
        )
        if not gov_match:
            gov_match = re.search(r"governed\s+by\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+law", text)
        if gov_match and "Governing Law" not in seen_fields:
            seen_fields.add("Governing Law")
            results.append(
                ExtractedSpan(
                    clause_index=idx,
                    field_name="Governing Law",
                    extracted_value=gov_match.group(1).strip(),
                    normalized_number=None,
                    source_snippet=_snippet(text, gov_match.start(), gov_match.end()),
                    confidence=0.95,
                )
            )

        # 2. Liability Cap
        if "Liability Cap" not in seen_fields:
            if re.search(r"\b(unlimited|uncapped|no\s+ceiling|without\s+monetary\s+cap)\b", text, re.I):
                m = re.search(r"\b(unlimited(?:\s+and\s+uncapped)?|uncapped|no\s+ceiling|without\s+monetary\s+cap)\b", text, re.I)
                seen_fields.add("Liability Cap")
                val = "Uncapped / Unlimited"
                dollar_m = re.search(r"(\$[0-9,]+(?:\.\d+)?|\([\$0-9,]+\)|one\s+hundred\s+dollars)", text, re.I)
                if dollar_m:
                    val = f"Asymmetric ({dollar_m.group(1)} Vendor / Uncapped Customer)"
                results.append(
                    ExtractedSpan(
                        clause_index=idx,
                        field_name="Liability Cap",
                        extracted_value=val,
                        normalized_number=0.0,
                        source_snippet=_snippet(text, m.start(), m.end()),
                        confidence=0.93,
                    )
                )
            elif re.search(r"(?:aggregate|cumulative)\s+liability.*?(?:twelve\s*\(?12\)?\s*months|fees\s+paid)", text, re.I):
                m = re.search(r"(?:twelve\s*\(?12\)?\s*months|total\s+fees\s+paid[^.;]*)", text, re.I)
                seen_fields.add("Liability Cap")
                results.append(
                    ExtractedSpan(
                        clause_index=idx,
                        field_name="Liability Cap",
                        extracted_value="12-Month Fees Cap (Mutual)",
                        normalized_number=12.0,
                        source_snippet=_snippet(text, m.start(), m.end()) if m else text[:120],
                        confidence=0.92,
                    )
                )

        # 3. Renewal Term & Renewal Notice Window
        if "Renewal Term" not in seen_fields and re.search(r"\b(auto.?renew|automatically\s+renew)\b", text, re.I):
            term_m = re.search(
                r"(?:successive|subsequent|additional)\s+(?:(\d+)|(?:three|two|one)\s*\((\d+)\))\s*(year|month)",
                text,
                re.I,
            )
            term_val = "Automatic Renewal"
            term_num = None
            if term_m:
                num_str = term_m.group(1) or term_m.group(2)
                unit = term_m.group(3).lower()
                if num_str:
                    n = float(num_str)
                    term_num = n * 12.0 if "year" in unit else n
                    term_val = f"{int(n)}-{unit} auto-renewal"
            seen_fields.add("Renewal Term")
            results.append(
                ExtractedSpan(
                    clause_index=idx,
                    field_name="Renewal Term",
                    extracted_value=term_val,
                    normalized_number=term_num,
                    source_snippet=text[:140].replace("\n", " "),
                    confidence=0.92,
                )
            )

        if "Renewal Notice Window" not in seen_fields and re.search(r"\brenew|non-renewal|opt-out\b", text, re.I):
            notice_m = re.search(
                r"(?:at\s+least|prior\s+to|before|between\s+\d+\s+and)\s*(\d+|ninety|sixty|forty-five|thirty)\s*(?:\(\d+\))?\s*days",
                text,
                re.I,
            )
            if not notice_m:
                notice_m = re.search(r"(\d+)\s*(?:\)\s*)?days\s+prior\s+to\s+(?:the\s+end|renewal|expiration)", text, re.I)
            if notice_m:
                days = _parse_number(notice_m.group(1))
                seen_fields.add("Renewal Notice Window")
                results.append(
                    ExtractedSpan(
                        clause_index=idx,
                        field_name="Renewal Notice Window",
                        extracted_value=f"{int(days)} days prior notice" if days else notice_m.group(0),
                        normalized_number=days,
                        source_snippet=_snippet(text, notice_m.start(), notice_m.end()),
                        confidence=0.91,
                    )
                )

        # 4. Confidentiality Survival Period
        if "Confidentiality Survival" not in seen_fields and re.search(r"\bsurvive|confidentiality\s+obligations\b", text, re.I):
            surv_m = re.search(
                r"period\s+of\s+(?:[a-z]+\s*\((\d+)\)|(\d+|three|five|seven))\s*(years?|months?)",
                text,
                re.I,
            )
            if not surv_m:
                surv_m = re.search(r"survive\s+for\s+(\d+|three|five|seven)\s*(years?|months?)", text, re.I)
            if surv_m:
                raw_n = surv_m.group(1) or surv_m.group(2)
                num = _parse_number(raw_n)
                unit = surv_m.group(3).lower()
                seen_fields.add("Confidentiality Survival")
                results.append(
                    ExtractedSpan(
                        clause_index=idx,
                        field_name="Confidentiality Survival",
                        extracted_value=f"{int(num)} {unit}" if num else surv_m.group(0),
                        normalized_number=num,
                        source_snippet=_snippet(text, surv_m.start(), surv_m.end()),
                        confidence=0.91,
                    )
                )

        # 5. Payment Terms
        if "Payment Terms" not in seen_fields and re.search(r"\b(invoice|payment|fees)\b", text, re.I):
            pay_m = re.search(
                r"within\s+(?:[a-z]+\s*\((\d+)\)|(\d+|fifteen|thirty|forty-five|sixty))\s*days\s+of\s+(?:invoice|receipt)",
                text,
                re.I,
            )
            if pay_m:
                raw_n = pay_m.group(1) or pay_m.group(2)
                days = _parse_number(raw_n)
                seen_fields.add("Payment Terms")
                results.append(
                    ExtractedSpan(
                        clause_index=idx,
                        field_name="Payment Terms",
                        extracted_value=f"Net {int(days)}" if days else pay_m.group(0),
                        normalized_number=days,
                        source_snippet=_snippet(text, pay_m.start(), pay_m.end()),
                        confidence=0.90,
                    )
                )

        # 6. Data & AI Training Rights
        if "Data & AI Training Rights" not in seen_fields:
            if re.search(r"\b(train\s+artificial\s+intelligence|machine\s+learning\s+models|perpetual[^.]{0,50}license|derived\s+insights)\b", text, re.I):
                m = re.search(r"(perpetual[^.;]{0,80}|train\s+artificial\s+intelligence[^.;]{0,60})", text, re.I)
                seen_fields.add("Data & AI Training Rights")
                results.append(
                    ExtractedSpan(
                        clause_index=idx,
                        field_name="Data & AI Training Rights",
                        extracted_value="Perpetual / AI Training Permitted",
                        normalized_number=None,
                        source_snippet=_snippet(text, m.start(), m.end()) if m else text[:120],
                        confidence=0.93,
                    )
                )
            elif re.search(r"\b(telemetry|benchmarking|caching)\b", text, re.I):
                m = re.search(r"(telemetry|benchmarking|caching)", text, re.I)
                seen_fields.add("Data & AI Training Rights")
                results.append(
                    ExtractedSpan(
                        clause_index=idx,
                        field_name="Data & AI Training Rights",
                        extracted_value="Ambiguous Telemetry / Benchmarking",
                        normalized_number=None,
                        source_snippet=_snippet(text, m.start(), m.end()),
                        confidence=0.74,
                    )
                )

        # 7. Indemnification Posture
        if "Indemnification Posture" not in seen_fields and re.search(r"\bindemnif", text, re.I):
            if re.search(r"\b(zero\s+indemnification|no\s+obligation\s+to\s+indemnify|disclaims\s+any\s+duty\s+to\s+indemnify|unilaterally\s+indemnify)\b", text, re.I):
                val = "One-Sided (Customer Indemnifies Only)"
                conf = 0.93
            elif re.search(r"\bmutual\b", text, re.I):
                val = "Mutual Indemnification"
                conf = 0.90
            else:
                val = "Asymmetric / Needs Verification"
                conf = 0.76
            seen_fields.add("Indemnification Posture")
            results.append(
                ExtractedSpan(
                    clause_index=idx,
                    field_name="Indemnification Posture",
                    extracted_value=val,
                    normalized_number=None,
                    source_snippet=text[:130].replace("\n", " "),
                    confidence=conf,
                )
            )

    return results

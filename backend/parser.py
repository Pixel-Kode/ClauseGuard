"""Contract text extraction (PDF, DOCX, TXT) and legal clause segmentation."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import List

from docx import Document
from pypdf import PdfReader


@dataclass
class ParsedClause:
    """Structured representation of a segmented contract clause."""

    clause_index: int
    heading: str
    text: str


# Matches common legal clause headers such as:
# "1. Confidentiality", "2.3 Limitation of Liability.", "Section 4 - Indemnification",
# "ARTICLE III: TERM AND TERMINATION", "(a) License Grant"
CLAUSE_HEADER_RE = re.compile(
    r"^(?:"
    r"(?:SECTION|ARTICLE|CLAUSE)\s+(?:[IVXLCDM]+|\d+(?:\.\d+)*)"
    r"|(?:\d+(?:\.\d+){0,2}\.?)"
    r"|\([a-zA-Z0-9]{1,3}\)"
    r")\s+([A-Z][^\n]{2,90})",
    re.IGNORECASE,
)

ALL_CAPS_HEADER_RE = re.compile(r"^[A-Z][A-Z0-9\s,&/\-]{3,65}$")


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    """Extract clean plain text from an uploaded PDF, DOCX, or text file."""
    lower = (filename or "").lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        pages = []
        for page in reader.pages:
            extracted = page.extract_text() or ""
            if extracted.strip():
                pages.append(extracted.strip())
        text = "\n\n".join(pages)
        if not text.strip():
            raise ValueError("Could not extract readable text from the PDF file.")
        return normalize_whitespace(text)

    if lower.endswith(".docx"):
        doc = Document(io.BytesIO(content))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        # Also inspect tables if the contract uses two-column clauses
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    paragraphs.append(row_text)
        text = "\n\n".join(paragraphs)
        if not text.strip():
            raise ValueError("The uploaded DOCX file appears to be empty.")
        return normalize_whitespace(text)

    if lower.endswith(".txt") or lower.endswith(".md") or not lower:
        decoded = content.decode("utf-8", errors="replace")
        return normalize_whitespace(decoded)

    raise ValueError(f"Unsupported file format for '{filename}'. Please upload a PDF, DOCX, or TXT file.")


def normalize_whitespace(text: str) -> str:
    """Normalize line endings and excessive spacing while keeping paragraph breaks."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_heading(block: str) -> str:
    """Extract a concise heading from the first line of a clause block if present."""
    first_line = block.split("\n", 1)[0].strip()
    match = CLAUSE_HEADER_RE.match(first_line)
    if match:
        candidate = first_line[:95].rstrip(".:;- ")
        return candidate
    if ALL_CAPS_HEADER_RE.match(first_line) and len(first_line) <= 70:
        return first_line.title()
    # Fallback: check for "Title: body" or "1. Title. Body"
    short_title = re.match(r"^(?:\d+(?:\.\d+)*\.?\s+)?([A-Z][A-Za-z0-9\s,&/\-]{3,55})[.:]\s+", first_line)
    if short_title:
        return short_title.group(1).strip()
    return ""


def split_into_clauses(raw_text: str) -> List[ParsedClause]:
    """Split a contract into ordered, meaningful clauses.

    Handles numbered sections ("1.", "1.1", "Section 2"), titled paragraphs,
    and plain double-newline separated paragraphs. Short header-only lines are
    merged into their following body paragraph.
    """
    cleaned = normalize_whitespace(raw_text)
    if not cleaned:
        return []

    # First split on blank lines
    raw_blocks = [b.strip() for b in re.split(r"\n\s*\n", cleaned) if b.strip()]

    # Further split any single large block that contains inline numbered sections
    expanded_blocks: List[str] = []
    section_line_re = re.compile(
        r"(?m)^(?=(?:SECTION|ARTICLE|CLAUSE)\s+(?:[IVXLCDM]+|\d+(?:\.\d+)*)\b|\d+(?:\.\d+){0,2}\.\s+[A-Z])"
    )
    for block in raw_blocks:
        parts = [p.strip() for p in section_line_re.split(block) if p.strip()]
        expanded_blocks.extend(parts)

    # Merge standalone short headings (e.g., "1. DEFINITIONS") with the next paragraph
    merged_blocks: List[str] = []
    pending_heading: str | None = None
    for block in expanded_blocks:
        words = block.split()
        is_standalone_heading = (
            len(words) <= 8
            and "\n" not in block
            and (ALL_CAPS_HEADER_RE.match(block) or bool(CLAUSE_HEADER_RE.match(block)))
            and not block.endswith(".")
        )
        if is_standalone_heading:
            pending_heading = f"{pending_heading}\n{block}" if pending_heading else block
            continue
        if pending_heading:
            block = f"{pending_heading}\n{block}"
            pending_heading = None
        merged_blocks.append(block)

    if pending_heading:
        if merged_blocks:
            merged_blocks[-1] = f"{merged_blocks[-1]}\n{pending_heading}"
        else:
            merged_blocks.append(pending_heading)

    # Filter out pure document titles / signature lines only if very tiny (<25 chars) and merge or skip
    clauses: List[ParsedClause] = []
    for block in merged_blocks:
        if len(block) < 25 and clauses:
            # Append tiny trailing fragments like signature lines to previous or skip pure dividers
            if re.fullmatch(r"[-_=*#\s]+", block):
                continue
        heading = _extract_heading(block) or f"Clause {len(clauses) + 1}"
        clauses.append(
            ParsedClause(
                clause_index=len(clauses),
                heading=heading,
                text=block,
            )
        )

    return clauses

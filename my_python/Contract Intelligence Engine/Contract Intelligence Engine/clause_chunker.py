"""STEP 7 - Clause-aware chunking + clause-type tagging.

Contracts are split on their own numbering (1. / 1.1 / Section 5.2 / Article 3),
NOT on fixed-size windows, so every chunk is a real clause that can be cited.
"""
import re
from dataclasses import dataclass
from config import CHUNK_MAX_CHARS

# ---------- clause type dictionary (regex stems) ----------
CLAUSE_TYPES = {
    "termination": [r"\bterminat", r"\bexpir", r"\bcancel"],
    "indemnification": [r"\bindemn", r"hold harmless"],
    "limitation_of_liability": [r"\bliabilit", r"\bliable\b", r"consequential", r"aggregate"],
    "payment": [r"\bpayment", r"\binvoice", r"\bfees?\b", r"late charge", r"\binterest\b"],
    "confidentiality": [r"\bconfidential", r"non-disclosure", r"proprietary information"],
    "governing_law": [r"governing law", r"\bjurisdiction", r"\bvenue\b", r"\barbitrat", r"dispute"],
    "intellectual_property": [r"intellectual property", r"\bcopyright", r"\bpatent", r"\btrademark", r"\blicen[sc]"],
    "warranty": [r"\bwarrant", r"\brepresent(s|ation)"],
    "data_protection": [r"personal data", r"data protection", r"\bgdpr\b", r"\bprivacy\b", r"security breach"],
    "force_majeure": [r"force majeure", r"act of god"],
    "assignment": [r"\bassign", r"subcontract", r"novation"],
    "term_and_renewal": [r"\brenew", r"initial term", r"effective date"],
    "definitions": [r"\bdefinitions?\b", r"\bshall mean\b", r"\bmeans\b"],
}
_COMPILED = {t: [re.compile(p, re.I) for p in pats] for t, pats in CLAUSE_TYPES.items()}


def classify(heading: str, text: str) -> str:
    best, best_score = "general", 0
    for ctype, pats in _COMPILED.items():
        score = 0
        for p in pats:
            if heading and p.search(heading):
                score += 3
            score += min(len(p.findall(text)), 2)
        if score > best_score:
            best, best_score = ctype, score
    return best if best_score >= 2 else "general"


def types_in_text(text: str):
    """Clause types mentioned in a user question (used as a retrieval hint)."""
    return [t for t, pats in _COMPILED.items() if any(p.search(text) for p in pats)]


# ---------- data model ----------
@dataclass
class Clause:
    clause_no: str
    section_title: str
    heading: str
    text: str
    page_no: int
    clause_type: str

    @property
    def embed_text(self) -> str:
        return f"{self.section_title}. {self.heading}.\n{self.text}"


# ---------- clause boundary detection ----------
_START = re.compile(
    r"^\s*(?:ARTICLE|Article|SECTION|Section|CLAUSE|Clause)?\s*"
    r"(\d{1,2}(?:\.\d{1,2})*[\.\)]?)\s+(?=[A-Z(\"\u201c])(.+)$"
)
_PREFIX = re.compile(r"^\s*(ARTICLE|Article|SECTION|Section|CLAUSE|Clause)\s+\d")


def _match_start(line: str):
    m = _START.match(line)
    if not m:
        return None
    num, rest = m.group(1), m.group(2)
    # plain "30 Days" must not count as a clause number
    if not (_PREFIX.match(line) or "." in num or num.endswith(")")):
        return None
    return num.rstrip(".)"), rest


def _title_of(rest: str) -> str:
    rest = rest.strip()
    if len(rest) <= 80 and not rest.endswith((".", ";")):
        return rest.rstrip(":")
    m = re.match(r"^([^.:\u2014-]{3,60})[.:\u2014]\s", rest)   # "Governing Law. This Agreement..."
    return m.group(1).strip() if m else ""


def _split_long(text: str):
    if len(text) <= CHUNK_MAX_CHARS:
        return [text]
    sentences = re.split(r"(?<=[\.;:])\s+", text)
    parts, buf, prev = [], "", ""
    for s in sentences:
        if buf and len(buf) + len(s) + 1 > CHUNK_MAX_CHARS:
            parts.append(buf.strip())
            buf = (prev + " " + s).strip()      # 1-sentence overlap keeps context
        else:
            buf = (buf + " " + s).strip()
        prev = s
    if buf.strip():
        parts.append(buf.strip())
    return parts


def _fallback(pages):
    out = []
    for page_no, text in pages:
        if not text.strip():
            continue
        for i, part in enumerate(_split_long(text.strip()), 1):
            out.append(Clause(f"p{page_no}-{i}", "", f"Page {page_no} excerpt", part, page_no, classify("", part)))
    return out


def chunk_pages(pages):
    """pages: list[(page_no, text)] -> list[Clause]"""
    lines = [(p, ln.strip()) for p, t in pages for ln in t.splitlines() if ln.strip()]
    if not lines:
        return []

    blocks = []
    cur = {"no": "Preamble", "page": lines[0][0], "rest": "", "lines": [], "depth": 0}
    for page, line in lines:
        s = _match_start(line)
        if s and s[0].count(".") + 1 <= 2:           # only levels 1 and 1.1 start new clauses
            if cur["lines"]:
                blocks.append(cur)
            no, rest = s
            cur = {"no": no, "page": page, "rest": rest, "lines": [line], "depth": no.count(".") + 1}
        else:
            cur["lines"].append(line)
    if cur["lines"]:
        blocks.append(cur)

    if sum(1 for b in blocks if b["depth"] > 0) < 2:   # unnumbered contract
        return _fallback(pages)

    clauses, section = [], ""
    for b in blocks:
        text = "\n".join(b["lines"])
        if b["depth"] == 1:
            section = _title_of(b["rest"])
            if len(b["lines"]) == 1 and len(text) < 90:
                continue                               # header-only line, kept as section_title
        heading = _title_of(b["rest"]) if b["rest"] else "Preamble"
        for i, part in enumerate(_split_long(text)):
            h = heading if i == 0 else f"{heading} (cont.)"
            clauses.append(Clause(b["no"], section, h, part, b["page"], classify(f"{section} {heading}", part)))
    return clauses

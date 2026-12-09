"""Answer 'info' questions ONLY from the manager's document. Lexical keyword match (no embeddings).
Confidence bin = how much of the question is covered by ONE source section."""
from __future__ import annotations
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "data" / "docs"
STOP = set("a an the is are was were be do does did you your we our i my me to in of for on at it its and or with any please hi hello thanks thank "
           "what how much many can could would will there have has get bring allowed allow policy rule rules guest guests stay".split())
SYN = {"dog": "pet", "dogs": "pet", "cat": "pet", "cats": "pet", "pets": "pet", "puppy": "pet", "vehicle": "parking", "car": "parking",
       "cars": "parking", "park": "parking", "quiet": "quiet", "noise": "quiet", "loud": "quiet", "smoke": "smoking", "smoking": "smoking"}


def _words(text: str) -> set:
    out = set()
    for w in re.findall(r"[a-z]+", text.lower()):
        w = SYN.get(w, w[:-1] if w.endswith("s") and len(w) > 3 else w)
        if w not in STOP and len(w) > 2:
            out.add(w)
    return out


def sections(tenant) -> dict:
    text = tenant.pack.get("text") or ""
    if not text:
        p = DOCS / f"{tenant.pack.get('doc', '')}.md"
        text = p.read_text() if p.exists() else ""
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^(§\d+\.\d+)\s+(.*)$", text, re.M)}


def lookup(tenant, question: str) -> dict:
    """-> {bin: HIGH|MEDIUM|LOW, coverage, section, quote, missing, why}"""
    q = _words(question) - _words(tenant.name)          # brand words ("Palm Cottage") are noise
    best = {"section": "", "quote": "", "coverage": 0.0, "missing": sorted(q)}
    for sec, line in sections(tenant).items():
        cov = len(q & _words(line)) / len(q) if q else 0.0
        if cov > best["coverage"]:
            best = {"section": sec, "quote": line, "coverage": cov, "missing": sorted(q - _words(line))}
    c = best["coverage"]
    bin_ = "HIGH" if c >= 1.0 else "MEDIUM" if c >= 0.5 else "LOW"
    why = {"HIGH": "every key term in the question is covered by one document section",
           "MEDIUM": f"related section found, but the document does not mention: {', '.join(best['missing'])}",
           "LOW": "NOT IN SOURCE: nothing in the manager's document answers this - do not answer from memory"}[bin_]
    return {**best, "bin": bin_, "why": why}

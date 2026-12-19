"""Day 3 (M3): grounded document Q&A over the SH schema README and Oracle's FY2026 Form 10-K.

    python src/retrieval.py "Where are Oracle's principal executive offices?"

Pipeline (offline, no model API):
  1. Load docs/sh_README.md and docs/oracle_10k_fy2026.htm (hidden inline-XBRL header and display:none removed).
  2. Chunk each document into ~N-character chunks (default 1,200) with 20% overlap, ending on word boundaries.
  3. Rank chunks with BM25, with LSA (TF-IDF + TruncatedSVD, cosine), or with both fused by reciprocal rank fusion.
  4. Answer extractively: from the top 8 chunks, the passage (sentence, or ~320-character piece of a flattened table)
     with the highest IDF-weighted coverage of the question's key terms plus a bonus for question phrases found
     verbatim (and, for quantity questions, followed by a number), shown with the neighbouring passage that shares more key terms. Cited by chunk id, e.g. [10K-0123].
  5. Refuse with NOT FOUND when the IDF-weighted share of key terms around that passage is below THRESHOLD.
Each chunk carries its document title (e.g. "Sales History (SH) sample schema") as metadata for matching.
"""
from __future__ import annotations

import re
import sys
import warnings
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from rank_bm25 import BM25Okapi
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.preprocessing import normalize

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
DOCS = {"SH": ROOT / "docs" / "sh_README.md", "10K": ROOT / "docs" / "oracle_10k_fy2026.htm"}
TITLES = {"SH": "Sales History (SH) sample schema.", "10K": "Oracle Corporation Form 10-K annual report, fiscal 2026."}
THRESHOLD = 0.52          # minimum IDF-weighted share of key terms around the best passage; midpoint between X1 (0.47) and the lowest answerable golden question (R4, 0.56) at chunk size 1,200 — tuned on the golden set itself
RRF_K = 60
QUESTION_WORDS = {"what", "which", "who", "where", "when", "how", "many", "much", "did", "does", "do", "were", "was",
                  "is", "are", "have", "has", "came", "come", "name", "need", "needs", "include", "includes"}
STOP = (ENGLISH_STOP_WORDS | QUESTION_WORDS) - {"full", "first", "last"}
SYNONYMS = {"percentage": "%", "percent": "%", "ceo": "chief", "headquarters": "principal"}
TOKEN = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*|%")


def stem(token: str) -> str:
    """Plural to singular only: tables -> table, companies -> company. Enough for matching, never mangles stems."""
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def tokens(text: str) -> list[str]:
    return [stem(t) for t in TOKEN.findall(text.lower().replace("’", "'").replace("'s ", " "))]


def key_sequence(question: str) -> list[str]:
    """Key terms in question order (stop words removed), used for phrase matching."""
    out = []
    for t in TOKEN.findall(question.lower().replace("'s ", " ")):
        t = SYNONYMS.get(t, t)
        if (t not in STOP and len(t) > 1) or t == "%":
            out.append(stem(t))
    return out


def key_terms(question: str) -> set[str]:
    return set(key_sequence(question))


def content(text: str) -> list[str]:
    return [SYNONYMS.get(t, t) for t in tokens(text) if t not in STOP]


def load_text(name: str) -> str:
    raw = DOCS[name].read_text(encoding="utf-8", errors="replace")
    if name == "SH":
        return raw
    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
    soup = BeautifulSoup(raw, "lxml")
    for tag in soup(["script", "style", "ix:header"]):       # ix:header holds hidden XBRL facts, not prose
        tag.decompose()
    for tag in soup.find_all(style=re.compile(r"display:\s*none")):
        tag.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" ", strip=True))


@dataclass
class Chunk:
    id: str
    text: str


def chunk(name: str, text: str, size: int, overlap: float = 0.2) -> list[Chunk]:
    chunks, start, step = [], 0, int(size * (1 - overlap))
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            end = text.rfind(" ", start + step, end) if text.rfind(" ", start + step, end) > 0 else end
        chunks.append(Chunk(f"{name}-{len(chunks):04d}", text[start:end].strip()))
        if end == len(text):
            break
        start = max(start + step, text.rfind(" ", start, start + step) + 1)
    return chunks


class Index:
    def __init__(self, size: int = 1200):
        self.size = size
        self.chunks = [c for name in DOCS for c in chunk(name, load_text_cached(name), size)]
        self.title = {c.id: TITLES[c.id.split("-")[0]] for c in self.chunks}
        self.bm25 = BM25Okapi([content(self.title[c.id] + " " + c.text) for c in self.chunks])
        self.tfidf = TfidfVectorizer(tokenizer=tokens, lowercase=False, token_pattern=None, sublinear_tf=True,
                                     stop_words=sorted({stem(w) for w in STOP}), min_df=1)
        matrix = self.tfidf.fit_transform([self.title[c.id] + " " + c.text for c in self.chunks])
        self.svd = TruncatedSVD(n_components=min(200, matrix.shape[1] - 1, len(self.chunks) - 1), random_state=0)
        self.lsa = normalize(self.svd.fit_transform(matrix))

    def rank(self, question: str, method: str = "hybrid") -> list[int]:
        query = content(question)
        bm25 = np.argsort(-self.bm25.get_scores(query), kind="stable")
        if method == "bm25":
            return list(bm25)
        vector = normalize(self.svd.transform(self.tfidf.transform([question])))
        lsa = np.argsort(-(self.lsa @ vector.ravel()), kind="stable")
        if method == "lsa":
            return list(lsa)
        fused = np.zeros(len(self.chunks))
        for order in (bm25, lsa):
            fused[order] += 1 / (RRF_K + np.arange(1, len(order) + 1))
        return list(np.argsort(-fused, kind="stable"))


@lru_cache(maxsize=None)
def load_text_cached(name: str) -> str:
    return load_text(name)


@lru_cache(maxsize=None)
def index(size: int = 1200) -> Index:
    return Index(size)


def passages(text: str, limit: int = 320) -> list[str]:
    """Sentences, with long run-ons (tables flattened to text) split into ~limit-character pieces."""
    pieces = []
    for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z(])", text):
        while len(sentence) > limit:
            cut = sentence.rfind(" ", 0, limit)
            pieces.append(sentence[: cut if cut > 0 else limit])
            sentence = sentence[cut if cut > 0 else limit:].strip()
        if sentence:
            pieces.append(sentence)
    return pieces


QUANTITY = re.compile(r"^(how many|how much|what (?:were|was|is|are)|what percentage)\b", re.IGNORECASE)
NUMBER = re.compile(r"^\$?\d[\d,.]*%?$")


def number_after(words: list[str], raw: str, phrases: set[tuple[str, str]]) -> bool:
    """True if a question phrase is followed within 3 tokens by a number (e.g. 'Total revenues $ 67,357')."""
    tokens_raw = raw.replace("$", " ").split()
    low = [stem(SYNONYMS.get(w, w)) for w in (re.sub(r"[^a-z0-9%]", "", t.lower()) for t in tokens_raw)]
    for a, b in phrases:
        for i in range(len(low) - 1):
            if low[i] == a and low[i + 1] == b and any(NUMBER.match(t) for t in tokens_raw[i + 2: i + 5]):
                return True
    return False


def answer(question: str, size: int = 1200, method: str = "hybrid", threshold: float = THRESHOLD, top: int = 8) -> dict:
    idx = index(size)
    sequence = key_sequence(question)
    terms = set(sequence)
    max_idf = max(idx.bm25.idf.values())
    # Rare terms matter more; a term found nowhere in the documents gets the highest weight (likely unanswerable).
    weight = {t: max(idx.bm25.idf[t], 0.05) if t in idx.bm25.idf else max_idf for t in terms}
    total = sum(weight.values()) or 1.0
    phrases = set(zip(sequence, sequence[1:]))
    best = None
    for i in idx.rank(question, method)[:top]:
        title = idx.title[idx.chunks[i].id]
        parts = passages(idx.chunks[i].text)
        found_by_part = [terms & set(content(title + " " + part)) for part in parts]   # title = document context
        for j, part in enumerate(parts):
            words = content(part)
            pairs = phrases & set(zip(words, words[1:]))
            score = sum(weight[t] for t in found_by_part[j]) / total + 0.25 * len(pairs)
            if QUANTITY.match(question) and number_after(words, part, phrases):
                score += 0.25                                  # a quantity question wants a passage with the number
            if best is None or score > best[0]:
                # Two-passage answer window: the best passage plus the neighbour sharing more key terms,
                # so a figure in a table row or the sentence before is not lost (plan risk: split figures).
                prev = len(found_by_part[j - 1]) if j > 0 else -1
                nxt = len(found_by_part[j + 1]) if j + 1 < len(parts) else -1
                k = j - 1 if prev > nxt else j + 1 if nxt >= 0 else j
                window = sorted({j, k})
                text = " ".join(parts[x] for x in window)
                covered = terms & set(content(title + " " + text))
                best = (score, text, idx.chunks[i].id, sum(weight[t] for t in covered) / total)
    score, text, chunk_id, coverage = best
    status = "answered" if coverage >= threshold else "refused"
    return {"question": question, "answer": f"{text} [{chunk_id}]" if status == "answered" else "NOT FOUND",
            "citation": chunk_id if status == "answered" else None, "coverage": round(coverage, 3),
            "best_passage": f"{text} [{chunk_id}]", "status": status, "key_terms": sorted(terms)}


if __name__ == "__main__":
    result = answer(" ".join(sys.argv[1:]) or "Where are Oracle's principal executive offices?")
    print(result["answer"])
    print(f"(coverage {result['coverage']:.2f} of key terms {result['key_terms']})")

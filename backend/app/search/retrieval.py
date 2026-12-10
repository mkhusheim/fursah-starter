"""Block: rank candidates by how well they match the topic.

Spec
----
search(text, candidates, top_k) -> list[Candidate]

Input:  the topic text (Arabic, may mix in English such as "Power BI"), the
        candidates that passed the rules, and how many to return.
Output: at most `top_k` candidates, best first, each with `score` set
        (higher is better). Candidates with no real match are left out.

Rules:
- Match on the opportunity's own words (title, description quotes), not on
  the city or type: those are filters, already applied.
- Arabic needs normalizing before matching: أ/إ/آ -> ا, ة -> ه, ى -> ي,
  remove tashkeel and tatweel.
- Any method is fine: keywords (BM25), embeddings, or the model as a reranker.

Check: checks/test_retrieval.py: for sample topics, the expected opportunity
is in your top results.
"""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import replace

from ..models import Candidate

# Words that carry no topic. They are written in normalized form (see normalize()).
STOPWORDS = {
    "في", "من", "الي", "على", "عن", "مع", "و", "او", "ان", "حول", "خلال", "بعد", "قبل", "هذا", "هذه",
    "ذلك", "هو", "هي", "نشاط", "فرصه", "ابحث", "for", "the", "in", "of", "and", "a", "to", "on", "with",
}
PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال")  # "the" and its glued forms


def normalize(text: str) -> str:
    """Arabic spelling variants become one: alef forms -> ا, ة -> ه, ى -> ي, no tashkeel or tatweel."""
    text = unicodedata.normalize("NFKC", str(text or "")).casefold()
    text = re.sub("[\u064B-\u065F\u0670\u0640]", "", text)
    return text.translate(str.maketrans("أإآٱىة", "اااايه"))


def tokens(text: str) -> list[str]:
    """Normalized words of `text`, without stopwords and without a leading "ال"."""
    words = []
    for word in re.findall(r"\w+", normalize(text)):
        for prefix in PREFIXES:
            if word.startswith(prefix) and len(word) - len(prefix) >= 3:
                word = word[len(prefix):]
                break
        if word not in STOPWORDS:
            words.append(word)
    return words


def search(text: str, candidates: list[Candidate], top_k: int = 10) -> list[Candidate]:
    """Rank candidates by how much of the topic their TITLE covers.

    score = 100 x (weight of the topic words found in the title / weight of all topic words), where a rare
    word weighs more than a common one (IDF, as in BM25). A title with every topic word scores about 100;
    a shorter title wins a tie, by a hair. Only the title is read: the city and the type are filters.
    """
    query = list(dict.fromkeys(tokens(text)))
    if not query or not candidates:
        return []
    docs = [set(tokens(c.opportunity.value("title") or "")) for c in candidates]
    total = len(candidates)
    weight = {}
    for word in query:
        containing = sum(word in doc for doc in docs)
        weight[word] = math.log(1 + (total - containing + 0.5) / (containing + 0.5))
    everything = sum(weight.values())

    ranked = []
    for candidate, doc in zip(candidates, docs):
        found = sum(weight[word] for word in query if word in doc)
        if found > 0:
            score = max(0.0, 100 * found / everything - 0.05 * len(doc))
            ranked.append(replace(candidate, score=round(score, 3)))
    ranked.sort(key=lambda c: (-c.score, c.opportunity.opportunity_id))
    return ranked[:top_k]

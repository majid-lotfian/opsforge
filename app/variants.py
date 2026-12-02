from dataclasses import dataclass

@dataclass(frozen=True)
class Variant:
    retrieval: str = "semantic"
    evidence: str = "legacy"
    review: bool = True

VARIANTS = {
    "baseline": Variant(),
    "llm-only": Variant(retrieval="none", review=False),
    "keyword": Variant(retrieval="keyword"),
    "complete-evidence": Variant(evidence="complete"),
    "investigator-only": Variant(review=False),
}

class SkipReview(Exception):
    pass

def lexical_rank(candidates, terms):
    def score(row):
        title = (row.get("title") or "").lower()
        body = (row.get("body") or "").lower()
        return sum(3 if t in title else 1 if t in body else 0 for t in terms)
    return sorted((r for r in candidates if score(r)>0),
                  key=lambda r: (-score(r), str(r["issue_id"])))[:6]

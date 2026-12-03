from dataclasses import dataclass

@dataclass(frozen=True)
class Variant:
    retrieval: str = "semantic"
    evidence: str = "legacy"
    review: bool = True
    adaptive: bool = False
    optimized: bool = False

VARIANTS = {
    "baseline": Variant(),
    "adaptive": Variant(adaptive=True),
    "optimized": Variant(adaptive=True, optimized=True),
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


def review_reasons(result, evidence, retrieval_method):
    reasons=[]
    if result.get("severity") not in ("low","medium"): reasons.append("severity")
    if result.get("confidence")!="high": reasons.append("confidence")
    if retrieval_method!="full_corpus_semantic": reasons.append("retrieval")
    allowed={str(e["issue_number"]) for e in evidence}
    causes=result.get("likely_causes")
    first=causes[0] if isinstance(causes,list) and causes and isinstance(causes[0],dict) else {}
    cited=first.get("supporting_issue_numbers")
    if not isinstance(cited,list) or not cited or not all(str(n) in allowed for n in cited): reasons.append("unsupported_top_hypothesis")
    if result.get("missing_information") or not isinstance(result.get("missing_information"),list): reasons.append("missing_information")
    if not result.get("recommended_steps"): reasons.append("missing_steps")
    return reasons


def optimized_reasons(result, evidence, retrieval_method):
    reasons=review_reasons(result,evidence,retrieval_method)
    if result.get("confidence")=="medium": reasons=[r for r in reasons if r!="confidence"]
    if isinstance(result.get("missing_information"),list): reasons=[r for r in reasons if r!="missing_information"]
    return reasons

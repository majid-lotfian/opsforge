"""Offline audit of the archived silver benchmark; no network or model calls."""
import argparse
from collections import Counter
import hashlib
import json
import re
import tarfile

QUOTAS = dict(scheduler=60, database=50, kubernetes=50, celery=50, dag=50,
              authentication=40, integration=50, network=40, performance=40,
              serialization=30, ambiguous=40)
SMOKE = {26773,45915,8638,21397,26834,40106,28655,12264,37435,42542,50708,57726,59093,13529}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive")
    a = p.parse_args()
    with tarfile.open(a.archive, "r:gz") as t:
        def read(name):
            return t.extractfile("opsforge-evaluation." + name).read()
        raw = read("jsonl")
        cases = [json.loads(x) for x in raw.splitlines() if x.strip()]
        plan = json.loads(read("manifest.json"))
        usage = [json.loads(x) for x in read("usage.jsonl").splitlines() if x.strip()]
    errors, warnings = [], []
    def check(ok, msg):
        if not ok:
            errors.append(msg)
    def warn(ok, msg):
        if not ok:
            warnings.append(msg)
    def norm(s):
        return " ".join(str(s).casefold().split())
    def strings(v):
        return isinstance(v, list) and all(isinstance(x,str) and x.strip() for x in v)
    check(len(cases)==500 and len(plan)==500, "Expected 500 cases and manifest entries")
    expected = {str(r["issue_number"]):r for r in plan}
    check(len(expected)==len(plan)==len({r["issue_id"] for r in plan}), "Duplicate manifest sources")
    ids = [str(c["id"]) for c in cases]
    check(len(set(ids))==len(ids) and set(ids)==set(expected), "Case IDs do not match unique manifest IDs")
    counts = Counter((c.get("sampling_category"),c.get("split")) for c in cases)
    check(counts==Counter({(k,s):n//5 if s=="development" else n-n//5 for k,n in QUOTAS.items() for s in ("development","heldout")}), "Category/split quotas differ")
    queries, methods, nulls = set(), Counter(), Counter()
    for c in cases:
        i = str(c["id"])
        r = expected.get(i,{})
        check(c.get("split")==r.get("split") and c.get("sampling_category")==r.get("category") and c.get("source_url")==r.get("url"), i+": manifest mismatch")
        check(c.get("relevant_issue_numbers")==[r.get("issue_number")], i+": source reference mismatch")
        check(c.get("label_status")=="silver_unreviewed", i+": unexpected label status")
        title, desc = c.get("title"), c.get("description")
        check(all(isinstance(x,str) and x.strip() for x in (title,desc)), i+": invalid query")
        q = norm(title)+" "+norm(desc)
        check(q not in queries, i+": duplicate normalized query")
        queries.add(q)
        check(not re.search(r"https?://|#\d+",q), i+": URL or issue reference in query")
        check(strings(c.get("evidence_quotes")) and bool(c.get("evidence_quotes")), i+": missing evidence")
        method = c.get("evidence_method","legacy_quotes")
        methods[method]+=1
        if method=="source_excerpt_ids_v1":
            e = c.get("evidence_ids")
            check(strings(e) and len(e)==len(set(e))==len(c.get("evidence_quotes",[])), i+": invalid evidence ID mapping")
        for key in ("required_diagnostic_steps","missing_information"):
            warn(strings(c.get(key)), i+": invalid "+key)
        warn(c.get("difficulty") in ("easy","medium","hard"), i+": invalid difficulty")
        for key in ("expected_root_cause","expected_resolution"):
            v=c.get(key)
            warn(key in c and (v is None or isinstance(v,str) and bool(v.strip())), i+": invalid "+key)
            if v is None:
                nulls[key]+=1
            if c.get("sampling_category")=="ambiguous":
                warn(v is None,i+": ambiguous case has "+key)
        if c.get("split")=="heldout":
            warn(int(i) not in SMOKE,i+": heldout source overlaps prior smoke tests")
    print(json.dumps({"cases":len(cases),"dataset_sha256":hashlib.sha256(raw).hexdigest(),
        "split_counts":dict(Counter(c.get("split") for c in cases)),
        "category_counts":dict(Counter(c.get("sampling_category") for c in cases)),
        "evidence_methods":dict(methods),"null_labels":dict(nulls),
        "logged_model_responses":len(usage),
        "logged_tokens":{k:sum(r.get(k) or 0 for r in usage) for k in ("input_tokens","output_tokens")},
        "errors":errors,"review_flags":warnings},indent=2))
    print("Structural audit:", "FAIL" if errors else "PASS")
    print("Semantic correctness, near duplicates and source entailment require separate review.")
    print("Usage log does not include original rejected generation responses.")
    raise SystemExit(1 if errors else 0)

if __name__=="__main__":
    main()

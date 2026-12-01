"""Select development cases for manual source evidence review."""
import argparse
import hashlib
import json
import tarfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("archive")
a = p.parse_args()
with tarfile.open(a.archive, "r:gz") as t:
    cases = [json.loads(line) for line in t.extractfile("opsforge-evaluation.jsonl") if line.strip()]
eligible = sorted((c for c in cases if c["split"]=="development"
                   and c["sampling_category"]!="ambiguous"
                   and c.get("expected_root_cause") is None
                   and c.get("expected_resolution") is None),
                  key=lambda c: hashlib.sha256(str(c["id"]).encode()).hexdigest())
seen = set()
for c in eligible:
    category = c["sampling_category"]
    if category in seen:
        continue
    seen.add(category)
    print(json.dumps({k:c.get(k) for k in ("id","sampling_category","source_url","title","description","evidence_quotes")},ensure_ascii=False))
print("Sample size:",len(seen))

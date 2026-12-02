"""Audit coverage, not semantic correctness, without model calls."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

def audit(cases):
    groups=defaultdict(Counter)
    flags=[]
    ids=set()
    for c in cases:
        cid=str(c["id"])
        if cid in ids:
            raise ValueError("Duplicate case ID: "+cid)
        ids.add(cid)
        category=c.get("sampling_category") or c.get("category")
        if not category:
            flags.append({"id":cid,"reason":"missing sampling category"})
        for group in ("all", "split:"+str(c.get("split")), "category:"+str(category)):
            counts=groups[group]
            counts["cases"]+=1
            for key in ("expected_root_cause","expected_resolution"):
                counts[key+"_present"]+=int(bool(c.get(key)))
            counts["both_present"]+=int(bool(c.get("expected_root_cause") and c.get("expected_resolution")))
        if category=="ambiguous" and (c.get("expected_root_cause") or c.get("expected_resolution")):
            flags.append({"id":cid,"reason":"ambiguous case has definitive label; review"})
        if not isinstance(c.get("resolution_status"),dict):
            flags.append({"id":cid,"reason":"missing or non-object resolution status"})
    return {"coverage":{k:dict(v) for k,v in sorted(groups.items())},"review_flags":flags,
            "semantic_validation":"not performed"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cases",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    cases=[json.loads(line) for line in Path(a.cases).read_text().splitlines() if line.strip()]
    result=audit(cases)
    Path(a.output).write_text(json.dumps(result,indent=2))
    print(json.dumps(result["coverage"],indent=2))

if __name__=="__main__":
    main()

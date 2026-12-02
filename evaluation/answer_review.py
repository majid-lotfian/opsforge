"""Offline blinded human review; no model calls or invented gold labels."""
import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter

DIMENSIONS=("root_cause","resolution","diagnostics","groundedness","uncertainty")
SCORES=(0,1,2)

def prepare(cases, reports):
    by_id={str(c["id"]):c for c in cases}
    output=[]
    mapping={}
    fingerprint=None
    for report in reports:
        identity=(report["dataset_sha256"],report["split"],report["case_ids"])
        if fingerprint is not None and identity!=fingerprint:
            raise ValueError("Reports must use identical dataset and cases")
        fingerprint=identity
        for row in report["results"]:
            if "error" in row:
                continue
            cid=str(row["case"])
            c=by_id[cid]
            if c["split"]!=report["split"]:
                raise ValueError("Split mismatch")
            key=hashlib.sha256((report["variant"]+":"+cid).encode()).hexdigest()[:20]
            if key in mapping:
                raise ValueError("Duplicate review item")
            mapping[key]={"variant":report["variant"],"case":cid}
            answer=row["investigation"]
            output.append({"review_id":key,"incident":{k:c.get(k) for k in ("title","description")},
                "reference":{k:c.get(k) for k in ("expected_root_cause","expected_resolution","required_diagnostic_steps","missing_information","resolution_status","evidence_quotes","source_url")},
                "answer":{k:answer.get(k) for k in ("summary","likely_causes","recommended_steps","confidence","missing_information","sources")},
                "scores":{k:None for k in DIMENSIONS},"notes":""})
    return sorted(output,key=lambda r:r["review_id"]),mapping

def summarize(rows,mapping):
    groups={}
    seen=set()
    for row in rows:
        key=row["review_id"]
        if key in seen:
            raise ValueError("Duplicate review")
        seen.add(key)
        variant=mapping[key]["variant"]
        group=groups.setdefault(variant,{k:Counter() for k in DIMENSIONS})
        for k in DIMENSIONS:
            value=row["scores"][k]
            if value is not None and (type(value) is not int or value not in SCORES):
                raise ValueError("Scores must be 0, 1, 2 or null")
            if k in ("root_cause","resolution") and not row["reference"].get("expected_"+k) and value is not None:
                raise ValueError("Missing reference must be unscored")
            group[k][str(value)]+=1
    return {v:{k:{"counts":dict(c),"scored":sum(c[str(i)] for i in SCORES),
                  "mean":sum(i*c[str(i)] for i in SCORES)/sum(c[str(i)] for i in SCORES) if sum(c[str(i)] for i in SCORES) else None}
               for k,c in g.items()} for v,g in groups.items()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    a=sub.add_parser("prepare")
    a.add_argument("--cases",required=True)
    a.add_argument("--reports",nargs="+",required=True)
    a.add_argument("--output",required=True)
    a.add_argument("--mapping",required=True)
    b=sub.add_parser("summarize")
    b.add_argument("--reviews",required=True)
    b.add_argument("--mapping",required=True)
    b.add_argument("--output",required=True)
    args=p.parse_args()
    if args.action=="prepare":
        raw=Path(args.cases).read_bytes()
        reports=[json.loads(Path(p).read_text()) for p in args.reports]
        if any(r["dataset_sha256"]!=hashlib.sha256(raw).hexdigest() for r in reports):
            raise ValueError("Dataset fingerprint mismatch")
        rows,mapping=prepare([json.loads(l) for l in raw.splitlines() if l.strip()],reports)
        Path(args.mapping).write_text(json.dumps(mapping,indent=2))
        result=rows
    else:
        result=summarize(json.loads(Path(args.reviews).read_text()),json.loads(Path(args.mapping).read_text()))
    Path(args.output).write_text(json.dumps(result,indent=2))

if __name__=="__main__":
    main()

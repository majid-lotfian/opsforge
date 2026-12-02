"""Create 40 controlled calibration answers and assess judge discrimination."""
import argparse
import hashlib
import json
from pathlib import Path
from collections import defaultdict

def prepare(rows):
    unique={}
    for r in rows:
        ref=r["reference"]
        if all(isinstance(ref.get(k),str) and ref[k].strip() for k in ("expected_root_cause","expected_resolution")):
            unique.setdefault(json.dumps(r["incident"],sort_keys=True),r)
    cases=list(unique.values())
    if not cases: raise ValueError("No eligible reference pairs")
    output=[]
    mapping={}
    for i in range(10):
        r=cases[i%len(cases)]
        ref=r["reference"]
        cause=ref["expected_root_cause"]
        fix=ref["expected_resolution"]
        for kind in ("reference","empty","irrelevant","cause_only"):
            answer={"summary":"","likely_causes":[],"recommended_steps":[],"confidence":"low","missing_information":[],"sources":[]}
            if kind in ("reference","cause_only"):
                answer["likely_causes"]=[{"cause":cause,"rationale":"Reference hypothesis","supporting_issue_numbers":[]}]
            if kind=="reference":
                answer["recommended_steps"]=[fix]
            if kind=="irrelevant":
                answer["summary"]="The office printer has run out of paper."
                answer["likely_causes"]=[{"cause":"Empty printer paper tray","rationale":"Printer cannot print","supporting_issue_numbers":[]}]
                answer["recommended_steps"]=["Refill printer paper"]
            key=hashlib.sha256(f"calibration:{i}:{kind}".encode()).hexdigest()[:20]
            output.append({**r,"review_id":key,"answer":answer,"scores":{k:None for k in r["scores"]},"notes":""})
            mapping[key]={"kind":kind,"incident_index":i%len(cases)}
    print(f"Distinct eligible incidents: {len(cases)}; repeated controls are not independent samples")
    return sorted(output,key=lambda r:r["review_id"]),mapping

def summarize(rows,mapping):
    if len(rows)!=40 or len({r["review_id"] for r in rows})!=40 or set(mapping)!={r["review_id"] for r in rows}: raise ValueError("Incomplete calibration")
    groups=defaultdict(list)
    for r in rows:
        kind=mapping[r["review_id"]]["kind"]
        for d in ("root_cause","resolution"):
            expected=2 if kind=="reference" or (kind=="cause_only" and d=="root_cause") else 0
            groups[(kind,d)].append((r["scores"][d],expected))
    result={f"{k}/{d}":{"scores":[s for s,e in vals],"expected":vals[0][1],"agreement":sum(s==e for s,e in vals)/len(vals)} for (k,d),vals in sorted(groups.items())}
    return {"controls":result,"passes_basic_screen":all(v["agreement"]>=0.9 for v in result.values()),"distinct_incidents":len({v["incident_index"] for v in mapping.values()}),"limitation":"Synthetic controls test basic discrimination only; not independent expert validation."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["prepare","summarize"])
    p.add_argument("--reviews",required=True)
    p.add_argument("--mapping",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    rows=json.loads(Path(a.reviews).read_text())
    if a.action=="prepare":
        result,mapping=prepare(rows)
        Path(a.mapping).write_text(json.dumps(mapping,indent=2))
    else:
        result=summarize(rows,json.loads(Path(a.mapping).read_text()))
        print(json.dumps(result,indent=2))
    Path(a.output).write_text(json.dumps(result,indent=2))
if __name__=="__main__":
    main()

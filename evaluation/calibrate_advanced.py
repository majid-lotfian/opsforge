"""Generate harder controls; cross-incident negatives require human verification."""
import argparse
import hashlib
import json
from pathlib import Path
from collections import defaultdict

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["prepare","summarize"])
    p.add_argument("--reviews",required=True)
    p.add_argument("--mapping",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    rows=json.loads(Path(a.reviews).read_text())
    if a.action=="prepare":
        unique={}
        for r in rows:
            ref=r["reference"]
            if all(isinstance(ref.get(k),str) and ref[k].strip() for k in ("expected_root_cause","expected_resolution")):
                unique.setdefault(json.dumps(r["incident"],sort_keys=True),r)
        cases=list(unique.values())
        if len(cases)<2: raise ValueError("Need distinct incidents")
        result=[]
        mapping={}
        for i in range(10):
            r=cases[i%len(cases)]
            other=cases[(i+1+i//len(cases))%len(cases)]
            ref=r["reference"]
            wrong=other["reference"]
            for kind in ("matched","swapped","wrong_first","correct_first"):
                cause=ref["expected_root_cause"]
                distractor=wrong["expected_root_cause"]
                def hypothesis(c):
                    return {"cause":c,"rationale":"","supporting_issue_numbers":[]}
                causes=[cause] if kind=="matched" else [distractor] if kind=="swapped" else [distractor,cause] if kind=="wrong_first" else [cause,distractor]
                fix=wrong["expected_resolution"] if kind=="swapped" else ref["expected_resolution"]
                answer={"summary":"","likely_causes":[hypothesis(c) for c in causes],"recommended_steps":[fix],"confidence":"low","missing_information":[],"sources":[]}
                key=hashlib.sha256(f"advanced:{i}:{kind}".encode()).hexdigest()[:20]
                result.append({**r,"review_id":key,"answer":answer,"scores":{k:None for k in r["scores"]},"notes":""})
                mapping[key]={"kind":kind,"incident_index":i%len(cases),"donor_index":(i+1+i//len(cases))%len(cases)}
        Path(a.mapping).write_text(json.dumps(mapping,indent=2))
        result.sort(key=lambda r:r["review_id"])
        print(f"Prepared {len(result)} controls from {len(cases)} distinct incidents")
    else:
        mapping=json.loads(Path(a.mapping).read_text())
        if len(rows)!=40 or len({r["review_id"] for r in rows})!=40 or set(mapping)!={r["review_id"] for r in rows}: raise ValueError("Incomplete controls")
        groups=defaultdict(list)
        for r in rows:
            kind=mapping[r["review_id"]]["kind"]
            for d in ("root_cause","resolution"):
                groups[(kind,d)].append(r["scores"][d])
        result={"controls":{f"{k}/{d}":{"scores":v,"mean":sum(x for x in v if x is not None)/len([x for x in v if x is not None]) if any(x is not None for x in v) else None,"perfect_scores":v.count(2),"unscored":v.count(None)} for (k,d),v in sorted(groups.items())},"limitation":"Swapped labels are candidate negatives, not verified incorrect answers. Inspect cross-incident compatibility before interpreting scores. Repeated incidents are not independent."}
        print(json.dumps(result,indent=2))
    Path(a.output).write_text(json.dumps(result,indent=2))
if __name__=="__main__":
    main()

"""Submit a deterministic stratified 100-case live campaign, with resumable results."""
import argparse
import collections
import getpass
import hashlib
import json
import os
from pathlib import Path
import time
import urllib.request
from evaluation.run_benchmark import TokenProvider, campaign_lock

URL = "https://opsforge-api-dev.orangecliff-adb8f18e.swedencentral.azurecontainerapps.io/api/analyze"

def select_cases(rows):
    groups = collections.defaultdict(list)
    for row in rows:
        if row.get("split") == "heldout":
            groups[row["sampling_category"]].append(row)
    if len(groups) != 11 or sum(map(len, groups.values())) != 400:
        raise ValueError("Expected 400 held-out cases across 11 categories")
    if len({str(r["id"]) for g in groups.values() for r in g}) != 400:
        raise ValueError("Duplicate case IDs")
    for g in groups.values():
        g.sort(key=lambda r: hashlib.sha256(str(r["id"]).encode()).hexdigest())
    selected = []
    while len(selected) < 100:
        for key in sorted(groups):
            if groups[key] and len(selected) < 100:
                selected.append(groups[key].pop(0))
    return selected

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cases", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    raw = Path(a.cases).read_bytes()
    cases = select_cases([json.loads(l) for l in raw.splitlines() if l.strip()])
    path = Path(a.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest = path.with_suffix(".manifest.json")
    meta = {"sha256": hashlib.sha256(raw).hexdigest(), "ids": [str(c["id"]) for c in cases], "variant": "optimized"}
    with campaign_lock(path.parent):
        if manifest.exists() and json.loads(manifest.read_text()) != meta:
            raise SystemExit("Manifest mismatch")
        if path.exists() and not manifest.exists():
            raise SystemExit("Missing manifest")
        manifest.write_text(json.dumps(meta))
        done = {r["case"] for r in map(json.loads, path.read_text().splitlines())} if path.exists() else set()
        opener = urllib.request.build_opener(NoRedirect())
        provider = TokenProvider(opener, getpass.getpass("Benchmark client secret: "))
        for c in cases:
            cid = str(c["id"])
            if cid in done:
                continue
            req = urllib.request.Request(URL, data=json.dumps({"title":c["title"], "description":c["description"], "variant":"optimized"}).encode(), headers={"Authorization":"Bearer "+provider.get(), "Content-Type":"application/json", "X-OpsForge-Evaluation":"synthetic"}, method="POST")
            with opener.open(req, timeout=240) as response:
                result = json.load(response)
            row = {"case":cid,"category":c["sampling_category"],"request_id":result["request_id"],"metrics":result["metrics"],"review_status":result["review_status"]}
            with path.open("a") as f:
                f.write(json.dumps(row)+"\n")
                f.flush()
                os.fsync(f.fileno())
            done.add(cid)
            print(f"{len(done)}/100 {cid} {row['request_id']}", flush=True)

if __name__ == "__main__":
    main()

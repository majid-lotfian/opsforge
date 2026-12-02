"""Read-only development pilot; never modifies the benchmark dataset."""
import argparse
import json
import tarfile
from pathlib import Path
from openai import OpenAI
from .config import settings
from .data import _query, issue_comments_all
from .evidence import source_excerpts, evidence_batches
from .generate_evaluation import generate

IDS = [14034,860,16936,49887,31058,53091,67845,37329,16850,35994]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--archive", required=True)
    p.add_argument("--output", default="/tmp/opsforge-evidence-pilot.jsonl")
    p.add_argument("--execute", action="store_true")
    a = p.parse_args()
    with tarfile.open(a.archive, "r:gz") as archive:
        members = [m for m in archive.getmembers() if Path(m.name).name == "opsforge-evaluation.jsonl"]
        if len(members) != 1:
            raise ValueError("Expected one dataset member")
        original = {int(c["id"]):c for c in map(json.loads, archive.extractfile(members[0]))}
    if any(original[i]["split"] != "development" for i in IDS):
        raise ValueError("Pilot must use development cases only")
    table = f"{settings.databricks_catalog}.{settings.databricks_schema}.github_issues"
    rows = _query(f"SELECT issue_id, issue_number, title, body, url FROM {table} WHERE issue_number IN ({','.join('?' for _ in IDS)})", IDS)
    if len(rows) != len(IDS) or {r["issue_number"] for r in rows} != set(IDS):
        raise ValueError("Missing or duplicate sources")
    comments = issue_comments_all([r["issue_id"] for r in rows])
    output = Path(a.output)
    usage = output.with_suffix(".usage.jsonl")
    if a.execute and (output.exists() or usage.exists()):
        raise ValueError("Choose a fresh output path to avoid mixing runs")
    client = OpenAI(base_url=settings.azure_openai_endpoint.rstrip("/")+"/",api_key=settings.azure_openai_api_key,timeout=120,max_retries=2) if a.execute else None
    calls = 0
    for r in rows:
        old = original[r["issue_number"]]
        r.update(category=old["sampling_category"],split="development")
        cs = comments[r["issue_id"]]
        batches = list(evidence_batches(source_excerpts(r,cs)))
        calls += 1 + (len(batches) if len(batches)>1 else 0)
        print(json.dumps({"id":r["issue_number"],"comments":len(cs),"comment_characters":sum(len(c["body"] or "") for c in cs),"batches":len(batches)}),flush=True)
        if client:
            try:
                case = generate(client,r,cs,usage_log=usage)
                record = {"id":r["issue_number"],"baseline":old,"improved":case}
            except ValueError as exc:
                record = {"id":r["issue_number"],"error":str(exc)}
            with output.open("a") as f:
                f.write(json.dumps(record)+"\n")
    print(f"Planned model calls excluding SDK retries: {calls}",flush=True)

if __name__ == "__main__":
    main()

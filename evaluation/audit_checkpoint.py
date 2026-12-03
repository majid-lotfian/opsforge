"""Read-only checkpoint audit; preserve all attempts and report first-attempt outcomes."""
import argparse
import json
from collections import Counter
from pathlib import Path

def audit(path):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    expected = set(json.loads(path.with_suffix(".manifest.json").read_text())["case_ids"])
    first = {}
    successful = set()
    for row in rows:
        cid = row["case"]
        if cid not in expected:
            raise ValueError(f"Unexpected case ID: {cid}")
        first.setdefault(cid, row)
        if "error" not in row:
            successful.add(cid)
    return {"records": len(rows), "unique": len(first),
            "duplicates": len(rows)-len(first),
            "first_attempt_successes": sum("error" not in r for r in first.values()),
            "any_attempt_successes": len(successful),
            "missing": len(expected-set(first)),
            "errors": dict(Counter(r["error"] for r in rows if "error" in r))}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("paths", nargs="+", type=Path)
    for path in p.parse_args().paths:
        print(path, json.dumps(audit(path)))

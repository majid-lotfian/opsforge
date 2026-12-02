"""Restore the original evaluation manifest safely after replica replacement."""
import argparse
import getpass
import hashlib
import json
import tarfile
import urllib.request
from pathlib import Path

DIGEST = "0c71c656cbe7f8f55cdbaa2c9247c5b946dffbc1cebcf9ce5c1e4aa4a29fca93"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", default="/tmp/opsforge-evaluation-v3.jsonl")
    a = p.parse_args()
    archive = Path("/tmp/opsforge-evaluation-final.tar.gz")
    if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        url = getpass.getpass("Read-only archive SAS URL: ")
        temporary = archive.with_suffix(".partial")
        try:
            urllib.request.urlretrieve(url, temporary)
            if hashlib.sha256(temporary.read_bytes()).hexdigest() != DIGEST:
                raise ValueError("Archive checksum mismatch")
            temporary.replace(archive)
        finally:
            temporary.unlink(missing_ok=True)
    with tarfile.open(archive, "r:gz") as t:
        members = [m for m in t.getmembers() if Path(m.name).name == "opsforge-evaluation.manifest.json" and m.isfile()]
        if len(members) != 1:
            raise ValueError("Expected exactly one manifest")
        data = t.extractfile(members[0]).read()
    plan = json.loads(data)
    if len(plan) != 500 or len({r["issue_id"] for r in plan}) != 500:
        raise ValueError("Invalid source manifest")
    output = Path(a.output)
    manifest = output.with_suffix(".manifest.json")
    if manifest.exists() and json.loads(manifest.read_text()) != plan:
        raise ValueError("Existing manifest differs; refusing overwrite")
    if output.exists() and not manifest.exists():
        raise ValueError("Existing output without manifest; investigate")
    if not manifest.exists():
        manifest.write_bytes(data)
    print("Archive verified; original manifest ready:", manifest, flush=True)

if __name__ == "__main__":
    main()

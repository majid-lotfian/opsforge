"""Resumable authenticated benchmark runner; standard library only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import statistics
import time
import urllib.request
import urllib.error
import urllib.parse
import getpass
import sys
import threading
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

class TokenProvider:
    def __init__(self, opener, secret=None):
        self.opener=opener
        self.secret=secret
        self.token=os.getenv('OPSFORGE_EVAL_TOKEN')
        self.expires=0
        self.lock=threading.Lock()

    def get(self, force=False):
        with self.lock:
            return self._get(force)

    def _get(self, force=False):
        if self.secret is None:
            return self.token
        if force or time.monotonic() >= self.expires-120:
            started=time.monotonic()
            data=urllib.parse.urlencode({'client_id':'8f6bdf1c-198c-4304-8305-dce37cddcc21','client_secret':self.secret,'scope':'api://eb300079-4ae6-466c-aaac-2fa070282d6b/.default','grant_type':'client_credentials'}).encode()
            req=urllib.request.Request('https://login.microsoftonline.com/28136eeb-46e6-49b8-847f-0de687e51daa/oauth2/v2.0/token',data=data,method='POST')
            try:
                with self.opener.open(req,timeout=30) as resp:
                    payload=json.load(resp)
                self.token=payload['access_token']
                self.expires=started+int(payload['expires_in'])
            except Exception:
                raise SystemExit('Token renewal failed; resume after resolving authentication') from None
            print('Access token renewed',flush=True)
        return self.token

@contextmanager
def campaign_lock(directory):
    lock = Path(directory) / ".benchmark-running"
    try:
        lock.mkdir()
    except FileExistsError:
        raise SystemExit(f"Benchmark lock exists: {lock}; verify no writer is active before removing it") from None
    try:
        yield
    finally:
        lock.rmdir()

def main(argv=None, shared_provider=None):
    if shared_provider is not None:
        return run(argv, shared_provider)
    args = sys.argv[1:] if argv is None else argv
    if "--execute" not in args or "--output" not in args:
        return run(argv, shared_provider)
    with campaign_lock(Path(args[args.index("--output")+1]).parent):
        return run(argv, shared_provider)

def run(argv=None, shared_provider=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url",required=True)
    p.add_argument("--cases",required=True)
    p.add_argument("--split",choices=["development","heldout"],required=True)
    p.add_argument("--variant",required=True,choices=["baseline","keyword","complete-evidence","investigator-only","llm-only","adaptive","optimized"])
    p.add_argument("--output",required=True)
    p.add_argument("--execute",action="store_true")
    p.add_argument("--limit",type=int)
    p.add_argument("--auto-token",action="store_true",help="Prompt securely for client secret and renew tokens")
    p.add_argument("--workers",type=int,choices=range(1,5),default=1)
    a=p.parse_args(argv)
    raw=Path(a.cases).read_bytes()
    cases=[c for line in raw.splitlines() if line.strip() for c in [json.loads(line)] if c.get("split")==a.split]
    ids=[str(c["id"]) for c in cases]
    if len(cases)!={"development":100,"heldout":400}[a.split] or len(set(ids))!=len(ids):
        p.error("Expected complete split with unique case IDs")
    if any(not c.get("relevant_issue_numbers") for c in cases):
        p.error("Missing reference issues")
    if a.limit is not None:
        if a.split != "development" or not 1 <= a.limit <= len(cases):
            p.error("Limit is only supported for development runs")
        cases=sorted(cases,key=lambda c:hashlib.sha256(str(c["id"]).encode()).hexdigest())[:a.limit]
    meta={"workers":a.workers,"case_ids":[str(c["id"]) for c in cases],"dataset_sha256":hashlib.sha256(raw).hexdigest(),"split":a.split,"variant":a.variant,"url":a.url}
    print(json.dumps({**meta,"cases":len(cases)}),flush=True)
    if not a.execute: return
    token=os.getenv("OPSFORGE_EVAL_TOKEN")
    from urllib.parse import urlsplit
    u=urlsplit(a.url)
    if u.scheme != "https" and not (u.scheme=="http" and u.hostname in ("localhost","127.0.0.1")):
        p.error("HTTPS required except for loopback testing")
    if not token and not a.auto_token and u.hostname not in ("localhost","127.0.0.1"): p.error("Set OPSFORGE_EVAL_TOKEN securely before execution")
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    opener=urllib.request.build_opener(NoRedirect())
    if a.auto_token and (u.hostname != "opsforge-api-dev.orangecliff-adb8f18e.swedencentral.azurecontainerapps.io" or u.scheme != "https" or u.port not in (None,443) or u.username or u.password or u.path not in ("","/") or u.query or u.fragment):
        p.error("Automatic token renewal requires the configured OpsForge HTTPS endpoint")
    provider=shared_provider or TokenProvider(opener,getpass.getpass("Benchmark client secret: ") if a.auto_token else None)
    if a.auto_token and not provider.secret: p.error("Client secret required")
    path=Path(a.output)
    checkpoint=path.with_suffix(".jsonl")
    manifest=path.with_suffix(".manifest.json")
    if manifest.exists() and {"workers":1, **json.loads(manifest.read_text())}!=meta:
        p.error("Checkpoint metadata mismatch")
    if checkpoint.exists() and not manifest.exists():
        p.error("Checkpoint missing manifest")
    manifest.write_text(json.dumps(meta))
    rows=[json.loads(l) for l in checkpoint.read_text().splitlines() if l.strip()] if checkpoint.exists() else []
    done={r["case"] for r in rows}
    if len(done)!=len(rows) or not done.issubset(set(meta["case_ids"])):
        p.error("Invalid checkpoint case IDs")
    def run_case(case):
        cid=str(case["id"])
        token=provider.get()
        req=urllib.request.Request(a.url.rstrip("/")+"/api/analyze",data=json.dumps({**{k:case[k] for k in ("title","description")},"variant":a.variant}).encode(),headers={"Content-Type":"application/json",**({"Authorization":"Bearer "+token} if token else {})},method="POST")
        start=time.monotonic()
        retries=[]
        try:
            for attempt in range(4):
                try:
                    with opener.open(req,timeout=240) as resp:
                        if "application/json" not in resp.headers.get("Content-Type",""): raise RuntimeError("Non-JSON response; check authentication")
                        result=json.load(resp)
                    break
                except urllib.error.HTTPError as e:
                    if e.code == 429 and attempt < 3:
                        delay = min(120, max(15 * 2**attempt, float(e.headers.get("Retry-After", "0")) if e.headers.get("Retry-After", "").isdigit() else 0))
                        e.close()
                        retries.append(delay)
                        print(f"Rate limited: {cid}; waiting {delay}s", flush=True)
                        time.sleep(delay)
                        continue
                    if e.code != 401 or not a.auto_token or attempt: raise
                    e.close()
                    req.add_header("Authorization","Bearer "+provider.get(force=True))
        except urllib.error.HTTPError as e:
            if e.code in (301,302,303,307,308,401,403,429): raise SystemExit(f"Stopped on HTTP {e.code}; resume after resolving")
            row={"case":cid,"error":f"HTTP {e.code}"}
        except RuntimeError: raise
        except Exception as e:
            row={"case":cid,"error":type(e).__name__}
        else:
            if result.get("variant") != a.variant and not (a.variant=="baseline" and "variant" not in result):
                raise RuntimeError("Backend variant mismatch")
            expected=set(map(str,case["relevant_issue_numbers"]))
            found={str(s["issue_number"]) for s in result.get("sources",[])}
            retrieved=result.get("retrieved_issue_numbers")
            ranked=list(dict.fromkeys(map(str,retrieved))) if isinstance(retrieved,list) else None
            retrieval_metrics={} if ranked is None else {"retrieval_hit":int(bool(expected.intersection(ranked))),"retrieval_recall":len(expected.intersection(ranked))/len(expected),"retrieval_precision":len(expected.intersection(ranked))/max(1,len(ranked)),"retrieval_mrr":next((1/(i+1) for i,n in enumerate(ranked) if n in expected),0.0)}
            row={**retrieval_metrics,"case":cid,"precision":len(expected&found)/max(1,len(found)),
                 "recall":len(expected&found)/len(expected),"hit":int(bool(expected&found)),
                 "latency_s":time.monotonic()-start,"metrics":result.get("metrics",{}),
                 "method":result.get("retrieval_method"),"review_status":result.get("review_status"),
                 "expected":sorted(expected),"cited":sorted(found),"investigation":result}
        row['rate_limit_delays_s']=retries
        return row
    pending=[c for c in cases if str(c["id"]) not in done]
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        iterator=iter(pending)
        active={pool.submit(run_case,c) for c in [next(iterator,None) for _ in range(a.workers)] if c is not None}
        while active:
            finished,active=wait(active,return_when=FIRST_COMPLETED)
            for future in finished:
                row=future.result()
                with checkpoint.open("a") as f:
                    f.write(json.dumps(row)+"\n")
                    f.flush()
                    os.fsync(f.fileno())
                rows.append(row)
                print(f"{len(rows)}/{len(cases)} completed: {row['case']}",flush=True)
            for _ in finished:
                case=next(iterator,None)
                if case is not None: active.add(pool.submit(run_case,case))
    valid=[r for r in rows if "error" not in r]
    report={**meta,"cases":len(rows),"successful":len(valid),"results":rows,
            "mean":{k:statistics.mean(r[k] for r in valid) for k in ("precision","recall","hit","latency_s")} if valid else {}}
    for k in ("retrieval_hit","retrieval_recall","retrieval_precision","retrieval_mrr"):
        values=[r[k] for r in valid if k in r]
        report["mean"][k]=statistics.mean(values) if values else None
    report["failure_rate"]=(len(rows)-len(valid))/len(rows) if rows else None
    if valid:
        latencies=sorted(r["latency_s"] for r in valid)
        import math
        report["median_latency_s"]=statistics.median(latencies)
        report["p95_latency_s"]=latencies[math.ceil(.95*len(latencies))-1]
        for key in ("chat_input_tokens","chat_output_tokens"):
            values=[r.get("metrics",{}).get(key) for r in valid]
            report[key+"_total"]=sum(values) if all(isinstance(v,(int,float)) for v in values) else None
    path.write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!="results"},indent=2))

def batch():
    p=argparse.ArgumentParser(description="Run remaining development pilots with one credential prompt")
    p.add_argument("--url",required=True)
    p.add_argument("--cases",required=True)
    p.add_argument("--output-dir",default="benchmarks")
    p.add_argument("--variants",nargs="+",choices=["baseline","keyword","complete-evidence","investigator-only","llm-only","adaptive","optimized"],default=["complete-evidence","investigator-only"])
    p.add_argument("--split",choices=["development","heldout"],default="development")
    p.add_argument("--limit",type=int)
    p.add_argument("--workers",type=int,choices=range(1,5),default=1)
    p.add_argument("--tag",default="pilot")
    a=p.parse_args(sys.argv[2:])
    if a.split=="heldout" and a.limit is not None: p.error("No heldout limit")
    if not a.tag.replace("-","").replace("_","").isalnum(): p.error("Invalid tag")
    Path(a.output_dir).mkdir(parents=True,exist_ok=True)
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    secret=getpass.getpass("Benchmark client secret: ")
    if not secret: p.error("Client secret required")
    provider=TokenProvider(urllib.request.build_opener(NoRedirect()),secret)
    del secret
    with campaign_lock(a.output_dir):
        for variant in a.variants:
            print(f"===== Starting {variant} benchmark =====",flush=True)
            main(["--url",a.url,"--cases",a.cases,"--split",a.split,"--variant",variant,"--workers",str(a.workers),"--output",str(Path(a.output_dir)/f"v3-{variant}-{a.tag}.json"),"--auto-token","--execute",*(["--limit",str(a.limit or 10)] if a.split=="development" and (a.limit is not None or a.tag=="pilot") else [])],shared_provider=provider)

if __name__=="__main__":
    if sys.argv[1:2]==["batch"]:
        batch()
    else:
        main()


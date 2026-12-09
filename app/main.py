from pathlib import Path
import os
from typing import Literal
import logging
import uuid
import time

log = logging.getLogger('uvicorn.error')
from fastapi import FastAPI, HTTPException, Request
from .experiment_auth import allowed_experiment
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from openai import RateLimitError
from .agent import analyze
from .config import settings

from .telemetry import configure, record_result, agent_span, record_evaluation_content

configure()
app = FastAPI(title="OpsForge", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[s.strip() for s in settings.cors_origins.split(",")],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

class Incident(BaseModel):
    variant: Literal['baseline','keyword','complete-evidence','investigator-only','llm-only','adaptive','optimized'] = 'baseline'
    title: str = Field(min_length=5, max_length=300)
    description: str = Field(min_length=10, max_length=10000)

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.post("/api/analyze")
def analyze_incident(incident: Incident, request: Request):
    if incident.variant != 'baseline' and not allowed_experiment(request.headers.get('x-ms-client-principal'), os.getenv('OPSFORGE_BENCHMARK_CLIENT_ID'), os.getenv('OPSFORGE_EXPERIMENTS_ENABLED')):
        raise HTTPException(status_code=403, detail='Experiment variants disabled')
    request_id = uuid.uuid4().hex
    started = time.monotonic()
    try:
        with agent_span():
            result = analyze(incident.title, incident.description, incident.variant)
            result['request_id'] = request_id
            record_result(result)
            if (os.getenv("OPSFORGE_EVALUATION_CAPTURE") == "true"
                    and request.headers.get("x-opsforge-evaluation") == "synthetic"
                    and allowed_experiment(request.headers.get("x-ms-client-principal"),
                                           os.getenv("OPSFORGE_BENCHMARK_CLIENT_ID"),
                                           os.getenv("OPSFORGE_EXPERIMENTS_ENABLED"))):
                record_evaluation_content(incident.title, incident.description, result)
        log.info('investigation id=%s duration_ms=%d method=%s', request_id, (time.monotonic()-started)*1000, result.get('retrieval_method'))
        return result
    except RateLimitError as exc:
        log.warning('investigation throttled id=%s', request_id)
        retry = exc.response.headers.get("retry-after", "30")
        raise HTTPException(status_code=429, detail="Downstream rate limit", headers={"Retry-After": retry if retry.isdigit() else "30"}) from exc
    except Exception as exc:
        log.error('investigation failed id=%s error_type=%s', request_id, type(exc).__name__)
        # Never leak Azure/Databricks credentials or raw connector exceptions to callers.
        raise HTTPException(status_code=502, detail="Incident analysis failed; inspect server logs") from exc

@app.get("/")
def index():
    return FileResponse(Path(__file__).with_name("index.html"))

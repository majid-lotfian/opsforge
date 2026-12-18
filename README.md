# OpsForge | Enterprise Agentic AI on Microsoft Azure

**Cloud-deployed incident investigation assistant combining historical incident knowledge, RAG and adaptive multi-agent reasoning.**

System failures can disrupt operations across banking, insurance, healthcare, e-commerce and telecommunications. Engineers often need to search fragmented historical records before identifying likely causes and diagnostic actions. OpsForge automates evidence retrieval and investigation support while leaving remediation decisions to humans.

## Results at a glance

| Benchmark finding | Measured result |
|---|---:|
| RAG vs LLM-only: judged resolution score | +17.65% |
| RAG vs LLM-only: judged root-cause score | +12.30% |
| Optimized vs investigator + reviewer: mean latency | −18.89% |
| Optimized vs investigator + reviewer: estimated chat cost | −9.69% |
| Live quality assessments passed | 99.33% (298/300) |

The evaluation covers 1,600 offline investigations across four architectures and 100 live investigations against the deployed Azure application. Two live evaluator errors and zero scored quality failures were reported. These are model-judged benchmark outcomes, not verified incident-resolution rates. See the evaluation section for denominators, assumptions and limitations.

## Data and technology stack

The reference corpus contains over 15,000 Apache Airflow GitHub issues and 72,000 comments. Scheduled GitHub Actions fetch issues and comments through the GitHub REST API, persist raw JSON in Azure Blob Storage and trigger Databricks ingestion into Unity Catalog Delta tables. A separate scheduled indexing job generates embeddings for issue titles and descriptions.

| Layer | Implementation |
|---|---|
| Ingestion and delivery | GitHub REST API, GitHub Actions, GHCR |
| Data storage and processing | Azure Blob Storage, Azure Databricks, Unity Catalog, Delta Lake |
| Retrieval | Databricks SQL, exact vector similarity, lexical fallback |
| AI models | Azure OpenAI GPT-5-mini and text-embedding-3-small |
| Agent execution | Python, FastAPI, investigator and conditional reviewer |
| Deployment | Azure Container Apps and Container Apps Jobs |
| Identity | Microsoft Entra ID, federated deployment identity |
| Observability and evaluation | OpenTelemetry, Application Insights, Azure AI Foundry |

## Architecture

```mermaid
flowchart TD
  G[Apache Airflow GitHub issues and comments] --> A[Scheduled GitHub Actions ingestion]
  A --> B[Azure Blob Storage]
  B --> D[Databricks ingestion / Delta tables]
  D --> I[Scheduled Container Apps indexing job]
  I --> E[Azure OpenAI text-embedding-3-small]
  I --> V[Delta embedding table]
  U[Web UI / REST client] --> H[Microsoft Entra ID authentication]
  H --> F[FastAPI on Azure Container Apps]
  F --> V
  F --> D
  F --> E
  F --> L[GPT-5-mini investigator and conditional reviewer]
  L --> F
  F --> T[Application Insights / OpenTelemetry]
  T --> Q[Azure AI Foundry trace evaluation]
```

## Retrieval and investigation

- Historical issues and comments are stored in Unity Catalog Delta tables.
- The indexer embeds issue titles and truncated descriptions, normalizes vectors and stores content hashes for incremental updates.
- Full-corpus retrieval computes exact similarity over stored vectors using SQL; this is not an approximate nearest-neighbor vector index.
- If index coverage is insufficient or vector retrieval fails, lexical candidate retrieval and semantic reranking provide a fallback.
- The baseline uses two sequential LLM calls for investigation and evidence review; the optimized variant conditionally skips review. They use the same deployed model; this is not independent expert validation.
- Historical evidence is treated as untrusted input; output citations are restricted to retrieved issue numbers.

## Operations

**Project lifecycle:** The published benchmarks document the completed cloud deployment. Automatic GitHub ingestion and image deployment have been paused to prevent further cloud usage. Restarting these workflows requires deliberate manual dispatch and an explicit authorization input. Azure-side scheduled jobs and resource lifecycle must be managed separately.

The API is deployed from GHCR by GitHub Actions using Azure federated identity and commit-specific image tags. The indexing job is configured separately in Azure Container Apps Jobs with a daily schedule (06:00 UTC, verify it follows ingestion). CI/CD deploys the indexer using commit-specific image tags through a separate deployment job, gated by AZURE_INDEXER_DEPLOY_ENABLED=true. The federated deployment identity requires Container Apps Jobs Contributor scoped to the indexing job (and Container Apps Contributor scoped separately to the API). Both deployment jobs and the indexer image verification succeeded in workflow run 45384646078.

The reference deployment was verified running with 100% traffic directed to ready revision 0000047 after temporary evaluation content capture was disabled. This records the verified deployment state, not a live uptime guarantee.

### Indexer

```bash
python -m app.vector_index
```

The embedding table must already exist. The indexer skips unchanged content using hashes and commits each batch. Interrupted runs may be restarted. Avoid concurrent indexing executions. Monitor Azure OpenAI rate limits, Databricks query history, job execution status and token expiry.

Required configuration (use secret references for credentials):

| Variable | Purpose |
|---|---|
| AZURE_OPENAI_ENDPOINT | OpenAI-compatible Azure endpoint |
| AZURE_OPENAI_API_KEY | Azure credential |
| AZURE_OPENAI_DEPLOYMENT | Chat deployment |
| AZURE_OPENAI_EMBEDDING_DEPLOYMENT | Embedding deployment |
| DATABRICKS_SERVER_HOSTNAME | Workspace hostname |
| DATABRICKS_HTTP_PATH | SQL warehouse path |
| DATABRICKS_TOKEN | Read credential |
| DATABRICKS_WRITE_TOKEN | Indexer-only write credential |
| DATABRICKS_CATALOG | Catalog |
| DATABRICKS_SCHEMA | Schema |

Keep the write credential restricted to indexing. Standalone indexing has succeeded and removal of the API write credential has been initiated. Verify API functionality and removal of unused secrets and older active revision references before declaring separation complete. Do not commit credentials. The reference deployment uses Microsoft Entra ID via Container Apps authentication; benchmark variants require a dedicated application role. CORS is not authentication.

### API

- GET /api/health
- POST /api/analyze with JSON fields title and description
- GET / provides the web interface

Analysis responses contain historical evidence, hypotheses, recommended steps, missing information, retrieval method, review status and performance metrics.

## Evaluation results

A 500-case historical benchmark contains 100 development and 400 held-out incidents across 11 categories. Four variants completed 400 recovered held-out investigations each (1,600 total). Quality is scored by an LLM judge against silver reference labels, not independently verified resolution outcomes.

| Metric | LLM only | RAG investigator | Investigator + reviewer | Optimized |
|---|---:|---:|---:|---:|
| Root-cause score (%) | 86.32 | 96.93 | 95.75 | 95.99 |
| Resolution score (%) | 78.95 | 92.88 | 89.78 | 89.63 |
| Diagnostic score (%) | 59.75 | 63.00 | 61.88 | 63.50 |
| Reference consistency (%) | 89.95 | 96.88 | 96.75 | 96.50 |
| Uncertainty handling (%) | 96.50 | 93.13 | 96.00 | 95.38 |
| Mean latency (s) | 15.21 | 26.69 | 38.11 | 30.91 |
| Estimated chat cost (USD, 400 cases) | 1.47 | 2.53 | 4.55 | 4.11 |

Scores are normalized rubric means (0–2); root cause has 212 eligible cases, resolution 323, other dimensions 400 except LLM-only reference consistency (398). RAG improved judged resolution by 17.65% relative to LLM-only and root cause by 12.30%. Retrieval hit rate was 95.75% for semantic variants against the known source issue. Optimized mean latency was 18.89% lower and estimated chat cost 9.69% lower than baseline; 142/400 reviewer calls were gated off. Baseline review completed 332/400, with 68 unavailable. These descriptive comparisons do not establish equivalence or causal performance gains: recovered runs used mixed concurrency and corpus/deployment drift was not controlled. Cost assumes $0.25/$2 per million chat input/output tokens, excludes retries, embeddings, judging and infrastructure.

### Live observability and evaluation

OpenTelemetry exports agent spans, retrieval and review metrics and aggregate chat token usage to Application Insights. Azure AI Foundry evaluates existing traces without replaying incident requests. Input/output capture is disabled by default and requires an authorized benchmark client, explicit configuration and a synthetic evaluation header. Only approved non-sensitive test inputs should be submitted.

On 2026-12-09, five synthetic deployed interactions passed relevance, fluency and coherence (5/5 each, 15 successful assessments across two runs; an initial coherence mapping error was corrected). These are pilot pass rates, not production accuracy. A subsequent category-balanced campaign of 100 unique held-out cases completed on 2026-12-09. Foundry reported 99 relevance passes (1 error), 99 coherence passes (1 error), and 100 fluency passes: 298/300 planned assessments passed (99.33%), zero quality failures, two evaluator errors on distinct cases. All three criteria passed for 98/100 cases. The run completed in 13 min 13 s and reported 808,633 evaluator tokens (298 invocations; duplicate usage aliases are not summed). Error causes were not established.

| Live optimized campaign metric | Result |
|---|---:|
| Completed investigations | 100 |
| Incident categories | 11 |
| Mean / median / p95 latency (s) | 34.05 / 37.632 / 46.204 |
| Mean retrieval latency (s) | 4.852 |
| Reviewer skipped / completed | 34 / 66 |
| Chat input / output tokens | 1,248,167 / 363,689 |
| Embedding tokens | 11,487 |
| Estimated investigation chat cost (USD) | 1.03942 |
| Estimated evaluator chat cost (USD) | 0.398118 |

Live cases overlap the offline held-out set; this is deployment validation, not independent generalization. Online groundedness was not evaluated. Costs use the same assumed rates and exclude infrastructure and unreported retries. The Foundry Evals SDK emitted a deprecation warning; future API compatibility requires review.

### Reproduce

See `evaluation/run_benchmark.py`, `evaluation/answer_review.py`, `evaluation/judge.py` and `evaluation/costs.py`. The expanded live campaign uses `evaluation/live_campaign.py` with an existing benchmark dataset and authenticated deployment.

## Limitations

Historical source issues remain in the retrieval corpus; held-out refers to evaluation cases, not unseen source incidents. Silver labels and model judgments are not independent expert validation. Reference consistency is not citation entailment. Issue descriptions and comments are truncated; index coverage does not guarantee per-record freshness. Ingestion and indexing schedules are independent. Warehouse startup, exhaustive scoring, rate limits and review can increase latency. No autonomous remediation is supported. Production security review remains outstanding.

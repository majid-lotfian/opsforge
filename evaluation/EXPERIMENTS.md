# Controlled incident investigation experiments

Use the same immutable dataset and case IDs for all variants. Tune only on development cases. Run the heldout split after configuration is frozen. Record deployed image, model deployments, corpus versions, time window and warehouse configuration. Avoid concurrent generation and ingestion during latency comparisons.

Variants: baseline (current semantic retrieval, legacy evidence, reviewer); keyword (lexical retrieval only); complete-evidence (complete discussions processed in bounded passage batches, selected evidence supplied to investigator); investigator-only (reviewer disabled). Complete evidence processing does not mean every passage reaches synthesis. Semantic fallback must be reported separately.

The existing API defaults to baseline. Nonbaseline variants require OPSFORGE_EXPERIMENTS_ENABLED=true. Restrict experimental deployments to authorized testers. Do not enable while dataset generation is running.

Run the benchmark with --split development --limit 10 --variant VARIANT --execute and a valid API token in OPSFORGE_EVAL_TOKEN. Use a distinct output file for each variant and deployment. Never commit tokens, datasets or investigation outputs. Use persistent protected storage. A dry run does not contact the API.

Retrieval metrics use ranked retrieved issue numbers; citation metrics use cited sources. The known source issue is not an exhaustive relevance set. These are historical source recovery proxies, not verified answer accuracy. Missing metrics on old deployments must remain missing. Report failure rates and paired successes, including fallback counts. Root-cause and resolution evaluation requires source-supported reviewed labels; do not score null labels as incorrect or correct automatically.

Chat usage includes evidence selection and reviewer usage where returned. Embedding usage is unavailable on semantic fallback. Costs require verified deployment-specific rates and do not include SQL, storage or compute unless separately measured. No measured improvement is claimed yet.

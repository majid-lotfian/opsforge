# Answer quality rubric

Reviewers receive randomized-order variant-blinded answers and source references. Keep the mapping separate. Verify reference labels against actual historical evidence before scoring; generated labels are silver, not ground truth. Use null for missing or unreliable references. Do not equate retrieval hit with correctness.

Score each dimension 0 (incorrect or unsupported), 1 (partially correct), 2 (correct and sufficiently supported). Root cause: distinguish supported hypotheses from definitive claims. Resolution: distinguish tested fixes, proposed fixes, workarounds and unresolved cases. Diagnostics: relevant, actionable, safe checks. Groundedness: verify each material historical claim against its cited issue and comments; unsupported claims lower the score. Uncertainty: appropriately qualify missing evidence and unresolved incidents.

A null root cause or resolution is not an incorrect answer. Review ambiguous cases for appropriate uncertainty. Never treat a recommended fix as actual incident resolution success. Actual resolution requires outcome evidence from a real intervention.

Use two independent reviewers where feasible; report agreement and adjudication. Report scored denominators, missing references and failure counts. The offline review tool summarizes individual variant scores; paired semantic comparisons require matching reviewed case IDs and dimensions.

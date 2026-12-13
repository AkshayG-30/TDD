# Phase 2 Design: Evidence-Grounded Autonomous Memory

**Project:** Temporal Knowledge Drift Detection (TDD)  
**Phase:** 2 — Persistent Memory, Verified Updates, and Future-Run Correction  
**Status:** Design baseline; implementation not yet complete  
**Branch:** `phase2/autonomous-memory-foundation`

---

## 1. Purpose

Phase 1 detects divergence between a frozen language model's claims and externally reconstructed world state. Phase 2 adds a persistent, versioned memory layer so that verified changes can influence later executions.

The system must not silently rewrite model parameters or overwrite historical facts. It must preserve the frozen model as a stable baseline and maintain a separate evidence-grounded memory that can be retrieved by future runs.

### Research objective

Determine whether a source-aware temporal verification system can maintain a persistent, auditable memory of verified world-state changes and use that memory to improve factual responses in subsequent executions without corrupting historical records.

### Terminology

- **Frozen model:** The baseline model whose parameters and identity remain unchanged during an experiment.
- **Current evidence model:** A model used to interpret evidence, extract structured information, and help reason over retrieved sources.
- **Persistent memory:** External, versioned records of entities, claims, relations, values, validity intervals, provenance, and verification decisions.
- **Memory update:** A controlled change to external memory after evidence validation. It does not mean changing the LLM's weights.
- **Future-run correction:** Retrieval of an accepted memory record during a later query and use of that record to inform the current answer.
- **Memory candidate:** A proposed fact update that has not yet passed the write policy.
- **Accepted memory:** A record that passed validation and is eligible for future retrieval.

---

## 2. Current repository baseline

The repository already contains the following relevant foundations:

- Dual-model provider abstraction in `backend/app/services/llm_service.py`.
- Claim extraction and temporal intent/query-planning services.
- Search orchestration with SerpAPI and mock providers.
- Source credibility, source importance, and source-independence services.
- Temporal event extraction and temporal conflict handling.
- World-state reconstruction in `backend/app/services/world_state.py`.
- Drift detection and classification services.
- PostgreSQL metadata models and service code.
- Qdrant embedding/vector-store code and Neo4j/Graphiti graph-service code.
- Evaluation services, benchmark artifacts, and frontend research views.

### Known integration work to verify before relying on these components

- The inspected `AnalysisPipeline` assigns optional vector, graph, and database service references to `None`; its optional-service initializer is a no-op. Verify and repair lifecycle initialization before treating those stores as active.
- The inspected database schema stores pipeline runs, claims, and evidence, but does not yet define a complete versioned memory lifecycle.
- The inspected `/api/evaluate` route includes hard-coded fallback/example metric values. Research endpoints must return measured results or an explicit unavailable state, never fabricated metrics.
- The drift classifier requires regression tests for consistency between taxonomy and drift type. A supported claim must not be labelled as knowledge drift.
- Model configuration must prove that the frozen baseline is stable and that the evidence model's identity/configuration is recorded per run.
- The top-level README and older implementation plan describe an earlier pipeline and must be reconciled with the current code before being treated as authoritative.

This section is a repository inspection record, not proof that every listed module is production-integrated or live-provider validated.

---

## 3. Phase 2 target architecture

```text
USER QUESTION
    |
    v
QUESTION UNDERSTANDING + TEMPORAL INTENT
    |
    +-----------------------------+
    |                             |
    v                             v
FROZEN MODEL                 MEMORY RETRIEVAL
(original baseline)          (accepted records only)
    |                             |
    v                             |
ORIGINAL ANSWER                  |
    |                             |
    v                             |
CLAIM EXTRACTION                  |
    |                             |
    +--------------+--------------+
                   |
                   v
          EVIDENCE INTELLIGENCE
      search -> scrape -> normalize
      source score -> independence
      temporal metadata -> conflicts
                   |
                   v
        WORLD-STATE RECONSTRUCTION
                   |
                   v
       CLAIM ALIGNMENT + DRIFT ANALYSIS
                   |
                   v
           MEMORY UPDATE GATE
                   |
          +--------+---------+
          |                  |
          v                  v
     REJECT / HOLD       ACCEPT CANDIDATE
     with reason              |
                              v
                    VERSIONED MEMORY STORE
                    PostgreSQL: canonical facts,
                    provenance, versions, audit
                    Qdrant: semantic retrieval
                    Neo4j: entity/temporal relations
                              |
                              v
                    FUTURE-RUN RETRIEVAL
                              |
                              v
                    CURRENT ANSWER CONTEXT
```

The frozen model remains unchanged. The memory layer changes through controlled external writes. The current evidence model can use accepted memory as context, but must still revalidate records when their volatility, expiry, or risk policy requires it.

---

## 4. Memory data model

A memory record must be independently traceable to its evidence and to the run that created or changed it.

### Required fields

| Field | Meaning |
|---|---|
| `memory_id` | Stable identifier for the logical memory |
| `version_id` | Immutable identifier for this version |
| `subject` | Entity or subject |
| `predicate` | Relation or property |
| `object_value` | Value asserted by the record |
| `claim_text` | Human-readable claim |
| `domain` | Domain/category |
| `valid_from` | When the fact became valid, if known |
| `valid_until` | When the fact stopped being valid, if known |
| `observed_at` | When TDD observed the evidence |
| `recorded_at` | When TDD wrote the memory |
| `status` | Candidate, accepted, superseded, rejected, disputed, expired |
| `confidence` | Calibrated confidence, not an unsupported LLM guess |
| `evidence_ids` | Evidence records supporting the memory |
| `source_cluster_ids` | Independent source clusters |
| `verification_run_id` | Run that produced the decision |
| `supersedes_version_id` | Previous version, when applicable |
| `policy_version` | Memory-write policy used |
| `model_provenance` | Model/provider/version used in extraction and adjudication |

### Storage responsibilities

- **PostgreSQL is the canonical system of record.** It stores memory identities, immutable versions, statuses, evidence links, audit events, and write decisions.
- **Qdrant is a retrieval index.** It stores embeddings for accepted memory text and useful evidence chunks. It is rebuildable from canonical records.
- **Neo4j/Graphiti is a relationship and temporal graph projection.** It represents entities, relations, and temporal transitions. It is rebuildable or reconcilable from canonical records.
- A vector or graph index must never be the only place where an accepted fact exists.

### Versioning rule

Never overwrite a previous fact. When a verified change occurs:
1. retain the previous version;
2. close its validity interval if evidence supports an end date;
3. create a new version;
4. link the new version to the prior version;
5. preserve all evidence and decision metadata.

Unknown dates must remain unknown. Do not invent `valid_from` or `valid_until`.

---

## 5. Memory lifecycle and write policy

Use an explicit state machine:

```text
EXTRACTED
   |
   v
CANDIDATE
   |
   v
EVIDENCE_VALIDATION
   |              |
   v              v
ACCEPTED        HELD / DISPUTED
   |              |
   v              v
ACTIVE          HUMAN REVIEW
   |
   +----> SUPERSEDED
   |
   +----> EXPIRED
```

Rejected candidates remain in the audit log with a reason. They must not enter normal memory retrieval.

### Automatic write gate

A candidate can be auto-accepted only when all configured conditions pass:

- Claim is atomic and has a stable entity/relation/value representation.
- Evidence directly supports the proposed value.
- Source provenance and retrieval timestamps are present.
- Independent corroboration is sufficient for the claim's risk class.
- Temporal interpretation is sufficiently supported.
- No unresolved high-impact contradiction remains.
- Evidence coverage and confidence meet the configured threshold.
- The update does not violate a domain-specific human-approval rule.
- The decision and policy version are recorded.

Thresholds must be configurable, versioned, and experimentally calibrated. Do not hard-code an arbitrary confidence value and describe it as scientifically validated.

### Human approval

Require review for:
- high-impact medical, legal, financial, safety, or identity-related facts;
- high-impact changes with conflicting evidence;
- low-confidence or incomplete temporal intervals;
- new entity merges or destructive graph operations;
- policy exceptions and manual corrections.

A rejected or disputed candidate must not silently become active memory.

---

## 6. Future-run correction workflow

For each future question:

1. Parse entities, relations, domain, and temporal intent.
2. Retrieve relevant accepted memory by exact entity/relation match and semantic similarity.
3. Filter by validity interval and current query reference time.
4. Calculate memory freshness/risk using domain volatility and the last verification time.
5. If memory is still eligible, provide it to the current answer model with its provenance and temporal scope.
6. If memory is stale, high-risk, or due for revalidation, run external evidence retrieval again.
7. Compare new evidence with the accepted memory.
8. If unchanged, record a verification event and update the last-verified timestamp without changing the fact version.
9. If changed, create a candidate new version and run the write gate.
10. Generate the user-facing answer with citations/provenance and a clear indication of whether it used accepted memory, freshly verified evidence, or unresolved information.

The system must never treat retrieved memory as automatically true. It is evidence with a history and a revalidation policy.

---

## 7. Model strategy: hosted and local

### Hosted API models

Groq/OpenAI-style inference APIs generally provide inference, not direct persistent updates to the provider's model weights. TDD must not claim that calling an API has trained or updated the hosted model.

Use hosted models for:
- frozen baseline inference;
- evidence interpretation;
- claim extraction;
- structured adjudication, with strict schemas and validation.

Record provider, exact model identifier, parameters, timestamp, and prompt/template version for every run.

### Local model demonstration

Use a local inference runtime such as Ollama or llama.cpp for a small quantized instruction model. Keep the local model behind the same provider interface as hosted models.

The recommended demonstration is:
- Frozen local model: fixed model artifact, checksum, quantization, and configuration.
- Current reasoning model: a separately configured local or hosted model.
- Persistent memory: PostgreSQL plus Qdrant/Neo4j as available.
- Future-run correction: retrieve accepted memory and inject it into the current model's context.

This demonstrates persistent correction without requiring weight updates.

### Optional later experiment: model adaptation

LoRA/QLoRA fine-tuning can be a separate research experiment after the external-memory workflow is reliable. It must not replace the immutable frozen baseline. Compare:
1. frozen model only;
2. frozen model + retrieved memory;
3. current model + retrieved memory;
4. optional locally adapted model.

Report whether the gain comes from external memory retrieval or weight adaptation.

---

## 8. Phase 2 implementation milestones

### P2.0 — Baseline audit and reproducibility
- Run all current tests and record the exact results.
- Capture current Git commit, dependency versions, environment configuration (excluding secrets), provider/model identifiers, and baseline benchmark metrics.
- Fix contradictory drift-classifier outputs.
- Remove hard-coded evaluation metric fallbacks.
- Verify actual DB/vector/graph initialization and health checks.
- Update stale README and implementation documentation.

**Exit criteria:** reproducible baseline; no fabricated metrics; known service availability; regression tests for drift taxonomy.

### P2.1 — Canonical persistent memory
- Add SQLAlchemy models and Alembic migrations for memory items, immutable memory versions, evidence links, verification events, and audit events.
- Implement repository/service layer with transactions and idempotency.
- Add memory lifecycle states and version supersession.
- Add API endpoints for memory list/detail/history/status.
- Ensure deletion/retention policy is explicit and auditable.

**Exit criteria:** accepted facts survive restart; version history is queryable; old values are never overwritten.

### P2.2 — Evidence-gated memory writes
- Convert verified world states into memory candidates.
- Implement deterministic write-policy evaluation.
- Preserve rejection/hold reasons.
- Add human-review workflow for disputed/high-risk updates.
- Record evidence, independent source clusters, temporal fields, thresholds, and policy version.

**Exit criteria:** only eligible candidates become accepted memory; all decisions are auditable.

### P2.3 — Memory retrieval and future-run correction
- Add exact and semantic retrieval.
- Add temporal validity filtering.
- Add volatility-based revalidation scheduling.
- Inject accepted memory into the current answer model with provenance.
- Revalidate stale/high-risk memory.
- Distinguish memory-derived answers from freshly verified answers.

**Exit criteria:** a fact learned in run N is retrievable in run N+1 and later; a changed fact creates a new version after verification.

### P2.4 — Autonomous revalidation and monitoring
- Add scheduled revalidation jobs for expiring/high-volatility memories.
- Add event-triggered revalidation when new evidence conflicts with active memory.
- Add bounded retries, rate limits, idempotency, backoff, and failure queues.
- Add alerts for changed, disputed, or expired memory.
- Do not allow unbounded autonomous browsing or repeated writes.

**Exit criteria:** background jobs can revalidate memory safely and recover from provider/database failures.

### P2.5 — Research evaluation
- Build a temporally annotated memory-update benchmark.
- Include stable facts, true changes, false initial model claims, conflicting evidence, stale memory, and repeated updates.
- Compare no-memory, memory retrieval, memory + revalidation, and optional local adaptation.
- Report accuracy, precision, recall, F1, false memory-write rate, stale-memory retrieval rate, temporal validity accuracy, provenance completeness, update latency, retrieval latency, and API/local compute cost.
- Run ablations removing source independence, temporal filtering, evidence gate, versioning, and revalidation.

**Exit criteria:** results are reproducible from saved configurations, data, code commit, and run artifacts.

---

## 9. Research-grade documentation requirements

Do not duplicate existing documentation. Audit each document first, then update it or add only the missing section.

Maintain this structure:

```text
docs/
  README.md
  architecture/
    phase1_baseline.md
    phase2_memory_architecture.md
    data_flow.md
    deployment_architecture.md
  design/
    memory_schema.md
    memory_lifecycle.md
    write_policy.md
    retrieval_policy.md
    model_provider_strategy.md
    adr/
  modules/
    question_understanding.md
    dual_model.md
    claim_extraction.md
    evidence_retrieval.md
    source_intelligence.md
    temporal_processing.md
    world_state.md
    drift_classification.md
    memory_store.md
    memory_retrieval.md
    memory_revalidation.md
  api/
    endpoints.md
    schemas.md
    error_codes.md
  database/
    schema.md
    migrations.md
    retention_and_versioning.md
  experiments/
    protocol.md
    benchmark_card.md
    metrics_definitions.md
    ablation_plan.md
    experiment_log/
  evaluation/
    datasets.md
    results.md
    limitations.md
  operations/
    setup.md
    configuration.md
    runbook.md
    troubleshooting.md
  security/
    threat_model.md
    prompt_injection.md
    memory_poisoning.md
  decisions/
    ADR-001-canonical-memory-store.md
    ADR-002-frozen-model-boundary.md
    ADR-003-memory-write-gate.md
```

### Required documentation for every module

Each module document must contain:

1. Purpose and research motivation.
2. Inputs and outputs with field definitions.
3. Algorithm and step-by-step execution.
4. Model/provider used and exact version/configuration.
5. Parameters, thresholds, defaults, and rationale.
6. Database tables and fields read/written.
7. API endpoints and error handling.
8. Dependencies and upstream/downstream modules.
9. Security and failure cases.
10. Unit/integration test mapping.
11. Performance measurements and resource usage.
12. Example input/output from an actual run.
13. Known limitations and unresolved issues.
14. Related papers and how the implementation differs.
15. Reproduction instructions.

### Per-run experiment record

Every research run should save a machine-readable JSON record containing:

- run ID and UTC timestamp;
- Git commit SHA and application version;
- dataset and benchmark version;
- frozen/current provider and exact model IDs;
- prompt/template versions;
- configuration and threshold versions;
- question, claims, evidence IDs, URLs and content hashes;
- source scores and source-cluster IDs;
- temporal metadata and world-state versions;
- drift result and memory write decision;
- token usage, latency, API cost or local resource measurements;
- test/evaluation version and output artifact paths.

Never store API keys, passwords, or other secrets in experiment records.

---

## 10. Phase 2 safety and research integrity

- Retrieved webpages are untrusted input; ignore instructions embedded in them.
- Never auto-promote an LLM-generated statement without evidence validation.
- Never overwrite historical facts.
- Never use a disputed memory as authoritative context.
- Never fabricate timestamps, source independence, confidence, or benchmark metrics.
- Keep frozen model artifacts and settings immutable during baseline experiments.
- Keep a complete audit trail for every accepted, rejected, superseded, or manually edited memory.
- Make memory writes idempotent so retries do not create duplicate versions.
- Provide a rollback operation that creates a new corrective version rather than erasing history.

---

## 11. Definition of done for Phase 2

Phase 2 is complete only when the following demonstration works:

1. Run 1: the frozen model states an old fact.
2. TDD retrieves evidence and establishes a verified change.
3. The write gate accepts a new memory version.
4. The application is restarted.
5. Run 2: the same question retrieves the accepted memory.
6. The current answer uses the updated fact and exposes its evidence and validity.
7. The frozen model still returns its original baseline answer.
8. A later contradictory update creates a new candidate, not an overwrite.
9. The system either accepts the new version under policy or holds it for review.
10. The entire sequence is reproducible from saved run records and documented configuration.

**The central Phase 2 principle:** TDD learns by updating its external, versioned, evidence-grounded memory. It does not silently modify the frozen model or treat an LLM's own output as proof.

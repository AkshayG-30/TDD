# Temporal Knowledge Drift Detection — Implementation Plan

## Overview
Build an end-to-end MVP that detects when factual knowledge in LLM-generated answers may be outdated.

## Architecture

```
User Question → LLM Answer → Claim Extraction → Temporal Classification
    → Evidence Retrieval → Claim Verification → Freshness Scoring → Final Response
```

## Tech Stack
- **Backend**: Python 3.11+, FastAPI, Pydantic v2, httpx, python-dotenv
- **Frontend**: React + Vite, vanilla CSS
- **LLM**: Abstracted via LLMProvider interface (OpenAI + Mock)
- **Search**: Abstracted via EvidenceProvider interface (Web search + Mock)

## Implementation Order

### Phase 1: Backend Foundation
1. Project structure & config (`core/config.py`, `core/logging.py`)
2. Pydantic schemas (`models/schemas.py`)
3. LLM service with provider abstraction (`services/llm_service.py`)

### Phase 2: Pipeline Services
4. Claim extractor (`services/claim_extractor.py`)
5. Temporal sensitivity classifier (`services/temporal_classifier.py`)
6. Evidence retriever (`services/evidence_retriever.py`)
7. Claim verifier (`services/claim_verifier.py`)
8. Freshness scorer (`services/freshness_scorer.py`)
9. Response generator (`services/response_generator.py`)

### Phase 3: API & Integration
10. Pipeline orchestrator (`services/pipeline.py`)
11. API routes (`api/routes.py`)
12. FastAPI app entry (`main.py`)

### Phase 4: Frontend
13. React + Vite setup
14. API client
15. Dashboard UI components

### Phase 5: Testing & Docs
16. Test cases (`data/test_cases.json`)
17. Unit tests
18. README, .env.example

## Key Design Decisions
- Every service is a standalone class with no cross-dependencies
- Mock providers allow full local testing without API keys
- All timestamps preserved for reproducibility
- Heuristic scores clearly labeled as MVP estimates

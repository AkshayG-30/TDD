# Temporal Knowledge Drift Detection — MVP Walkthrough

## What Was Built

A complete end-to-end MVP that detects when factual knowledge in LLM-generated answers may be outdated. The system works as a full pipeline from question input to verified, annotated output.

## Demo Recording

![Full demo of the Temporal Knowledge Drift Detector](C:/Users/wdrag/.gemini/antigravity-ide/brain/0b968ae3-6149-430c-bbaf-dfce7ab49253/full_demo_test_1790178291411.webp)

## Screenshots

### Initial Page
![Initial page with header, input, and analyze button](C:/Users/wdrag/.gemini/antigravity-ide/brain/0b968ae3-6149-430c-bbaf-dfce7ab49253/initial_page_1790178343430.png)

### Analysis Results — Overall Assessment & Warnings
![Results showing overall assessment, confidence, freshness, and warnings](C:/Users/wdrag/.gemini/antigravity-ide/brain/0b968ae3-6149-430c-bbaf-dfce7ab49253/results_page_top_1790178423152.png)

### Extracted Claims with Verification
![Claims with temporal sensitivity, verification status, and evidence](C:/Users/wdrag/.gemini/antigravity-ide/brain/0b968ae3-6149-430c-bbaf-dfce7ab49253/results_claims_sources_1790178513316.png)

---

## Project Structure

```
TDD/
├── backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI entry point
│   │   ├── api/routes.py              # /api/analyze, /api/health
│   │   ├── models/schemas.py          # All Pydantic models
│   │   ├── services/
│   │   │   ├── llm_service.py         # LLM provider abstraction (OpenAI + Mock)
│   │   │   ├── claim_extractor.py     # Factual claim extraction
│   │   │   ├── temporal_classifier.py # Temporal sensitivity classification
│   │   │   ├── evidence_retriever.py  # Evidence retrieval (SerpAPI + Mock)
│   │   │   ├── claim_verifier.py      # Claim verification against evidence
│   │   │   ├── freshness_scorer.py    # MVP heuristic freshness scoring
│   │   │   ├── response_generator.py  # Final answer generation with corrections
│   │   │   └── pipeline.py            # End-to-end orchestrator
│   │   └── core/
│   │       ├── config.py              # Pydantic settings from .env
│   │       └── logging.py             # Structured logging
│   ├── tests/
│   │   ├── test_services.py           # 18 unit tests for all services
│   │   └── test_api.py                # 5 API integration tests
│   └── .env                           # Local config (mock mode)
├── frontend/
│   └── src/
│       ├── App.jsx                    # React dashboard
│       └── App.css                    # Professional research UI styles
├── data/
│   ├── test_cases.json                # 10 test scenarios
│   └── sample_claims.json             # 5 sample claims
├── docs/implementation_plan.md
├── .env.example
├── README.md
└── requirements.txt
```

## Technologies Used

| Layer | Technology |
|-------|-----------|
| Backend Framework | FastAPI 0.115.0 |
| Data Validation | Pydantic v2 |
| LLM Integration | OpenAI SDK (+ Mock provider) |
| Evidence Retrieval | SerpAPI (+ Mock provider) |
| HTTP Client | httpx |
| Frontend | React + Vite |
| Styling | Vanilla CSS (Inter font, blue accent) |
| Testing | pytest + pytest-asyncio |

## Test Results

**23/23 tests passing** — 0 warnings

| Test Suite | Tests | Status |
|-----------|-------|--------|
| API integration tests | 5 | ✅ All pass |
| LLM Service | 2 | ✅ All pass |
| Claim Extractor | 2 | ✅ All pass |
| Temporal Classifier | 3 | ✅ All pass |
| Evidence Retriever | 3 | ✅ All pass |
| Claim Verifier | 2 | ✅ All pass |
| Freshness Scorer | 3 | ✅ All pass |
| Response Generator | 3 | ✅ All pass |

## End-to-End Pipeline Verification

Tested with: *"What is the latest version of FastAPI?"*

| Pipeline Step | Result |
|--------------|--------|
| LLM Answer | Generated answer mentioning version 0.115.0 |
| Claims Extracted | 3 claims (version, date, feature) |
| Temporal Sensitivity | All classified as HIGH |
| Evidence Retrieved | 2 sources (PyPI, Official Docs) |
| Verification | POTENTIALLY_OUTDATED (evidence shows 0.115.6) |
| Freshness Score | 10% (MVP heuristic) |
| Temporal Risk | CRITICAL |
| Warnings | 4 warnings about outdated information |
| Final Answer | Corrected with evidence-based information |

## How to Run

### Backend
```bash
cd backend
venv\Scripts\activate          # Windows
python -m uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm run dev
```

- **Backend API**: http://localhost:8000 (docs at /docs)
- **Frontend**: http://localhost:5173

## Known Limitations

- Uses mock providers by default (no real API calls)
- Freshness score is an MVP heuristic, not calibrated
- Mock evidence is hardcoded for a few topics
- No persistent storage or analysis history
- Single-turn analysis only
- No authentication

## Recommended Next Steps

1. **Integrate real web search** (SerpAPI/Brave) for live evidence retrieval
2. **Connect OpenAI** by setting `LLM_PROVIDER=openai` in `.env`
3. **Add more mock evidence** for broader topic coverage
4. **Build evaluation framework** with the 10 test cases
5. **Add domain-specific volatility profiles**
6. **Implement analysis history** with database storage

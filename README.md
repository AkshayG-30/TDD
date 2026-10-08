# Temporal Knowledge Drift Detection in LLMs

A research MVP that detects when factual knowledge used in LLM-generated answers may be outdated.

## Architecture

```
User Question → LLM Answer → Claim Extraction → Temporal Classification
    → Evidence Retrieval → Claim Verification → Freshness Scoring → Final Response
```

### Pipeline Modules
| Module | Description |
|--------|-------------|
| LLM Service | Generates initial answer via configurable provider |
| Claim Extractor | Extracts structured factual claims from LLM output |
| Temporal Classifier | Rates each claim's temporal sensitivity (STATIC/LOW/MEDIUM/HIGH) |
| Evidence Retriever | Searches for current evidence via pluggable provider |
| Claim Verifier | Compares claims against retrieved evidence |
| Freshness Scorer | Computes heuristic freshness score and temporal risk |
| Response Generator | Produces final corrected/annotated answer |

## Installation

### Prerequisites
- Python 3.11+
- Node.js 18+ (for frontend)

### Backend Setup

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate
# Linux/Mac
source venv/bin/activate

pip install -r ../requirements.txt
```

### Environment Variables

```bash
cp .env.example .env
# Edit .env with your API keys
```

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `LLM_PROVIDER` | No | `mock` | LLM provider: `openai` or `mock` |
| `OPENAI_API_KEY` | If using openai | — | OpenAI API key |
| `MODEL_NAME` | No | `gpt-4o-mini` | Model name |
| `EVIDENCE_PROVIDER` | No | `mock` | Evidence provider: `serpapi` or `mock` |
| `SERPAPI_KEY` | If using serpapi | — | SerpAPI key |
| `APP_HOST` | No | `0.0.0.0` | Server host |
| `APP_PORT` | No | `8000` | Server port |
| `LOG_LEVEL` | No | `INFO` | Logging level |

### Running Backend

```bash
cd backend
python -m uvicorn app.main:app --reload --port 8000
```

### Running Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend runs at `http://localhost:5173` and the backend API at `http://localhost:8000`.

## API Documentation

Interactive docs available at `http://localhost:8000/docs` when the backend is running.

### POST /api/analyze

**Request:**
```json
{
    "question": "What is the latest version of FastAPI?"
}
```

**Response:**
```json
{
    "query": "What is the latest version of FastAPI?",
    "generated_answer": "...",
    "claims": [
        {
            "claim_id": "C001",
            "text": "FastAPI version is 0.115.0",
            "claim_type": "software_version",
            "temporal_sensitivity": {
                "level": "HIGH",
                "reason": "Software version information changes frequently"
            },
            "verification": {
                "status": "SUPPORTED",
                "confidence": 0.91,
                "reasoning": "..."
            },
            "freshness": {
                "score": 84,
                "risk": "LOW",
                "reason": "..."
            },
            "evidence": [...]
        }
    ],
    "overall": {
        "answer_confidence": 0.91,
        "knowledge_freshness": 84,
        "temporal_risk": "LOW"
    },
    "final_answer": "...",
    "warnings": [],
    "sources": [],
    "metadata": {
        "model_used": "mock-llm-v1",
        "timestamp": "2026-09-23T12:00:00Z",
        "pipeline_duration_ms": 150
    }
}
```

## Test Instructions

### Run Unit Tests
```bash
cd backend
python -m pytest tests/ -v
```

### Manual Test
```bash
curl -X POST http://localhost:8000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the latest version of FastAPI?"}'
```

## Current MVP Limitations

This is an initial MVP. The following are **NOT yet implemented**:

- Full temporal knowledge graphs
- Advanced event evolution graphs
- Learned knowledge-volatility models
- Research-grade freshness calibration
- Large benchmark datasets
- Continuous model monitoring
- Automatic model editing
- Multi-agent verification
- Advanced historical timeline reconstruction
- Formal uncertainty calibration
- Production-grade search integration
- Domain-specific volatility profiles

The freshness score is an **MVP heuristic** and should not be treated as a scientifically validated metric.

## Planned Future Improvements

1. Real web search integration (Google, Bing, Brave)
2. Knowledge graph construction for temporal tracking
3. Domain-specific volatility profiles
4. Benchmark dataset creation and evaluation
5. Multi-source verification with conflict resolution
6. Adaptive verification depth based on claim importance
7. Historical timeline reconstruction
8. Formal uncertainty quantification
9. Continuous monitoring mode
10. Research paper evaluation framework

## License

Research project — not for production use.

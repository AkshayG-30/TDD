"""Tests for individual pipeline services using mock provider."""

import pytest
import asyncio
from datetime import datetime, timezone

from app.services.llm_service import LLMService, MockLLMProvider
from app.services.claim_extractor import ClaimExtractor
from app.services.temporal_classifier import TemporalSensitivityClassifier
from app.services.evidence_retriever import EvidenceRetriever, MockEvidenceProvider
from app.services.claim_verifier import ClaimVerifier
from app.services.freshness_scorer import FreshnessScorer
from app.services.response_generator import ResponseGenerator
from app.models.schemas import (
    Claim, EvidenceItem, Freshness, Verification, VerificationStatus,
    TemporalSensitivity, TemporalSensitivityLevel, TemporalRisk,
)


# ──────── Fixtures ────────

@pytest.fixture
def llm_service():
    return LLMService(provider=MockLLMProvider())


@pytest.fixture
def claim_extractor(llm_service):
    return ClaimExtractor(llm_service)


@pytest.fixture
def temporal_classifier(llm_service):
    return TemporalSensitivityClassifier(llm_service)


@pytest.fixture
def evidence_retriever():
    return EvidenceRetriever(provider=MockEvidenceProvider())


@pytest.fixture
def claim_verifier(llm_service):
    return ClaimVerifier(llm_service)


@pytest.fixture
def freshness_scorer():
    return FreshnessScorer()


@pytest.fixture
def response_generator(llm_service):
    return ResponseGenerator(llm_service)


# ──────── LLM Service Tests ────────

class TestLLMService:
    @pytest.mark.asyncio
    async def test_generate_answer(self, llm_service):
        response = await llm_service.generate_answer("What is the latest version of FastAPI?")
        assert response.answer
        assert response.model_name == "mock-llm-v1"
        assert response.timestamp is not None

    @pytest.mark.asyncio
    async def test_generate_with_system(self, llm_service):
        result = await llm_service.generate_with_system(
            prompt="test prompt",
            system_prompt="You are a test system.",
        )
        assert isinstance(result, str)


# ──────── Claim Extractor Tests ────────

class TestClaimExtractor:
    @pytest.mark.asyncio
    async def test_extract_claims(self, claim_extractor):
        text = "FastAPI version 0.115.0 is currently available. It was released in September 2024."
        claims = await claim_extractor.extract_claims(text)
        assert len(claims) > 0
        assert all(c.claim_id for c in claims)
        assert all(c.text for c in claims)
        assert all(c.claim_type for c in claims)

    @pytest.mark.asyncio
    async def test_extract_claims_returns_list(self, claim_extractor):
        claims = await claim_extractor.extract_claims("Some text with facts.")
        assert isinstance(claims, list)


# ──────── Temporal Classifier Tests ────────

class TestTemporalClassifier:
    @pytest.mark.asyncio
    async def test_classify_high(self, temporal_classifier):
        result = await temporal_classifier.classify("The latest Python version is 3.12")
        assert result.level in [s for s in TemporalSensitivityLevel]
        assert result.reason

    @pytest.mark.asyncio
    async def test_heuristic_fallback_high(self, temporal_classifier):
        result = temporal_classifier._heuristic_classify("The latest version of React is 19.0")
        assert result.level == TemporalSensitivityLevel.HIGH

    @pytest.mark.asyncio
    async def test_heuristic_fallback_static(self, temporal_classifier):
        result = temporal_classifier._heuristic_classify("Newton's law of gravity states F = Gm1m2/r^2")
        assert result.level == TemporalSensitivityLevel.STATIC


# ──────── Evidence Retriever Tests ────────

class TestEvidenceRetriever:
    @pytest.mark.asyncio
    async def test_search_fastapi(self, evidence_retriever):
        results = await evidence_retriever.search("FastAPI latest version")
        assert len(results) > 0
        assert results[0].evidence_id
        assert results[0].title
        assert results[0].url

    @pytest.mark.asyncio
    async def test_search_for_claim(self, evidence_retriever):
        results = await evidence_retriever.search_for_claim("Python 3.12 released")
        assert isinstance(results, list)

    @pytest.mark.asyncio
    async def test_search_default(self, evidence_retriever):
        results = await evidence_retriever.search("unknown topic xyz")
        assert len(results) > 0


# ──────── Claim Verifier Tests ────────

class TestClaimVerifier:
    @pytest.mark.asyncio
    async def test_verify_with_evidence(self, claim_verifier):
        claim = Claim(claim_id="C001", text="FastAPI version is 0.115.0", claim_type="software_version")
        evidence = [
            EvidenceItem(
                evidence_id="E001",
                title="FastAPI PyPI",
                url="https://pypi.org/project/fastapi/",
                snippet="FastAPI 0.115.6 latest release",
                source="PyPI",
                retrieved_at=datetime.now(timezone.utc),
            )
        ]
        result = await claim_verifier.verify(claim, evidence)
        assert result.status in [s for s in VerificationStatus]
        assert 0.0 <= result.confidence <= 1.0
        assert result.reasoning

    @pytest.mark.asyncio
    async def test_verify_no_evidence(self, claim_verifier):
        claim = Claim(claim_id="C002", text="Some claim", claim_type="general_fact")
        result = await claim_verifier.verify(claim, [])
        assert result.status == VerificationStatus.UNVERIFIED


# ──────── Freshness Scorer Tests ────────

class TestFreshnessScorer:
    def test_score_supported_claim(self, freshness_scorer):
        claim = Claim(
            claim_id="C001", text="Test claim", claim_type="general_fact",
            temporal_sensitivity=TemporalSensitivity(level=TemporalSensitivityLevel.LOW, reason="test"),
            verification=Verification(
                status=VerificationStatus.SUPPORTED, confidence=0.9,
                reasoning="test", evidence_ids=["E001"],
            ),
            evidence=[
                EvidenceItem(
                    evidence_id="E001", title="T", url="http://x", snippet="s",
                    source="S", retrieved_at=datetime.now(timezone.utc),
                )
            ],
        )
        result = freshness_scorer.score_claim(claim)
        assert result.score >= 50
        assert result.risk in [TemporalRisk.LOW, TemporalRisk.MEDIUM]

    def test_score_contradicted_claim(self, freshness_scorer):
        claim = Claim(
            claim_id="C002", text="Test claim", claim_type="software_version",
            temporal_sensitivity=TemporalSensitivity(level=TemporalSensitivityLevel.HIGH, reason="test"),
            verification=Verification(
                status=VerificationStatus.CONTRADICTED, confidence=0.2,
                reasoning="test", evidence_ids=["E001"],
            ),
            evidence=[
                EvidenceItem(
                    evidence_id="E001", title="T", url="http://x", snippet="s",
                    source="S", retrieved_at=datetime.now(timezone.utc),
                )
            ],
        )
        result = freshness_scorer.score_claim(claim)
        assert result.score <= 50
        assert result.risk in (TemporalRisk.HIGH, TemporalRisk.CRITICAL)

    def test_score_overall(self, freshness_scorer):
        claims = [
            Claim(
                claim_id="C001", text="t", claim_type="g",
                verification=Verification(status=VerificationStatus.SUPPORTED, confidence=0.9, reasoning="t", evidence_ids=[]),
            ),
        ]
        claims[0].freshness = Freshness(score=80, risk=TemporalRisk.LOW, reason="t")
        overall_f, overall_r, overall_c = freshness_scorer.score_overall(claims)
        assert 0 <= overall_f <= 100
        assert overall_r in [r for r in TemporalRisk]


# ──────── Response Generator Tests ────────

class TestResponseGenerator:
    @pytest.mark.asyncio
    async def test_generate_final_answer(self, response_generator):
        claims = [
            Claim(
                claim_id="C001", text="FastAPI version is 0.115.0", claim_type="software_version",
                verification=Verification(
                    status=VerificationStatus.POTENTIALLY_OUTDATED, confidence=0.4,
                    reasoning="Newer version found", evidence_ids=["E001"],
                ),
                evidence=[
                    EvidenceItem(
                        evidence_id="E001", title="PyPI", url="https://pypi.org",
                        snippet="FastAPI 0.115.6", source="PyPI",
                        retrieved_at=datetime.now(timezone.utc),
                    )
                ],
            )
        ]
        result = await response_generator.generate_final_answer(
            question="What is the latest FastAPI version?",
            initial_answer="FastAPI version is 0.115.0",
            claims=claims,
        )
        assert isinstance(result, str)
        assert len(result) > 0

    def test_generate_warnings(self, response_generator):
        claims = [
            Claim(
                claim_id="C001", text="Some outdated claim", claim_type="software_version",
                verification=Verification(
                    status=VerificationStatus.CONTRADICTED, confidence=0.2,
                    reasoning="Wrong", evidence_ids=[],
                ),
            )
        ]
        warnings = response_generator.generate_warnings(claims, TemporalRisk.HIGH)
        assert len(warnings) > 0

    def test_collect_sources(self, response_generator):
        claims = [
            Claim(
                claim_id="C001", text="t", claim_type="g",
                evidence=[
                    EvidenceItem(
                        evidence_id="E001", title="Source A", url="http://a.com",
                        snippet="s", source="A", retrieved_at=datetime.now(timezone.utc),
                    ),
                    EvidenceItem(
                        evidence_id="E002", title="Source B", url="http://b.com",
                        snippet="s", source="B", retrieved_at=datetime.now(timezone.utc),
                    ),
                ],
            )
        ]
        sources = response_generator.collect_sources(claims)
        assert len(sources) == 2

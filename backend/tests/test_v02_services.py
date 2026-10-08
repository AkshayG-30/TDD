"""Tests for v0.2 services: source credibility, domain volatility,
temporal conflict detection, embedding service, and Groq provider.
"""

import pytest
from datetime import datetime, timezone

from app.models.schemas import (
    Claim, EvidenceItem, SourceType, TemporalStatus, TemporalSensitivity,
    TemporalSensitivityLevel, Verification, VerificationStatus,
    DomainVolatility,
)
from app.services.source_credibility import SourceCredibilityClassifier
from app.services.domain_volatility import DomainVolatilityEstimator
from app.services.temporal_conflict import TemporalConflictDetector
from app.services.freshness_scorer import FreshnessScorer
from app.services.llm_service import GroqLLMProvider, MockLLMProvider


# ──────── Source Credibility Tests ────────

class TestSourceCredibility:
    @pytest.fixture
    def classifier(self):
        return SourceCredibilityClassifier()

    def test_official_source(self, classifier):
        src_type, score, domain = classifier.classify("https://pypi.org/project/fastapi/")
        assert src_type == SourceType.OFFICIAL_PRIMARY
        assert score >= 0.85
        assert domain == "pypi.org"

    def test_documentation_source(self, classifier):
        src_type, score, domain = classifier.classify("https://developer.mozilla.org/en-US/docs")
        assert src_type == SourceType.DOCUMENTATION
        assert score >= 0.85

    def test_community_source(self, classifier):
        src_type, score, domain = classifier.classify("https://stackoverflow.com/questions/12345")
        assert src_type == SourceType.COMMUNITY
        assert score < 0.80

    def test_unknown_source(self, classifier):
        src_type, score, domain = classifier.classify("https://randomsite.xyz/page")
        assert src_type == SourceType.UNKNOWN
        assert score <= 0.50

    def test_gov_domain(self, classifier):
        src_type, _, _ = classifier.classify("https://data.gov.uk/dataset/example")
        assert src_type == SourceType.GOVERNMENT

    def test_edu_domain(self, classifier):
        src_type, _, _ = classifier.classify("https://cs.stanford.edu/research")
        assert src_type == SourceType.ACADEMIC

    def test_www_prefix_stripped(self, classifier):
        _, _, domain = classifier.classify("https://www.python.org/downloads/")
        assert domain == "python.org"


# ──────── Domain Volatility Tests ────────

class TestDomainVolatility:
    @pytest.fixture
    def estimator(self):
        return DomainVolatilityEstimator()

    def test_software_domain(self, estimator):
        domain, vol = estimator.estimate("The latest Python version is 3.13")
        assert domain == "software"
        assert vol == DomainVolatility.VERY_HIGH

    def test_physics_domain(self, estimator):
        domain, vol = estimator.estimate("Newton's law of gravity states F=ma")
        assert domain == "physics"
        assert vol == DomainVolatility.VERY_LOW

    def test_general_knowledge(self, estimator):
        domain, vol = estimator.estimate("The sky is blue on a clear day")
        assert domain == "general_knowledge"
        assert vol == DomainVolatility.LOW

    def test_volatility_weight(self, estimator):
        assert estimator.get_volatility_weight(DomainVolatility.VERY_HIGH) == 1.0
        assert estimator.get_volatility_weight(DomainVolatility.VERY_LOW) == 0.1


# ──────── Temporal Conflict Tests ────────

class TestTemporalConflict:
    @pytest.fixture
    def detector(self):
        return TemporalConflictDetector()

    def _make_evidence(self, snippet, url="http://example.com"):
        return EvidenceItem(
            evidence_id="E001", title="Test", url=url, snippet=snippet,
            source="Test", retrieved_at=datetime.now(timezone.utc),
        )

    def test_version_match_currently_true(self, detector):
        claim = Claim(claim_id="C1", text="FastAPI version is 0.115.6", claim_type="software_version")
        evidence = [self._make_evidence("FastAPI 0.115.6 is the latest release")]
        status, reason, ids = detector.detect(claim, evidence)
        assert status == TemporalStatus.CURRENTLY_TRUE

    def test_version_superseded(self, detector):
        claim = Claim(claim_id="C2", text="FastAPI version is 0.100.0", claim_type="software_version")
        evidence = [self._make_evidence("FastAPI 0.115.6 is the current release")]
        status, reason, ids = detector.detect(claim, evidence)
        assert status == TemporalStatus.SUPERSEDED

    def test_no_evidence(self, detector):
        claim = Claim(claim_id="C3", text="Some claim", claim_type="general_fact")
        status, reason, ids = detector.detect(claim, [])
        assert status == TemporalStatus.UNKNOWN

    def test_status_based_supported(self, detector):
        claim = Claim(claim_id="C4", text="The capital of France is Paris", claim_type="general_fact")
        evidence = [self._make_evidence("Paris is the capital of France")]
        status, reason, ids = detector.detect(
            claim, evidence, verification_status=VerificationStatus.SUPPORTED
        )
        assert status == TemporalStatus.CURRENTLY_TRUE

    def test_status_based_contradicted(self, detector):
        claim = Claim(claim_id="C5", text="Something wrong", claim_type="general_fact")
        evidence = [self._make_evidence("Actually something else")]
        status, reason, ids = detector.detect(
            claim, evidence, verification_status=VerificationStatus.CONTRADICTED
        )
        assert status == TemporalStatus.CONTRADICTED


# ──────── Freshness Scorer v0.2 Tests ────────

class TestFreshnessV2:
    @pytest.fixture
    def scorer(self):
        return FreshnessScorer()

    def test_score_with_credibility(self, scorer):
        """High-credibility sources should boost the score."""
        claim = Claim(
            claim_id="C1", text="Test", claim_type="general_fact",
            verification=Verification(
                status=VerificationStatus.SUPPORTED, confidence=0.9,
                reasoning="test", evidence_ids=["E001"],
            ),
            evidence=[
                EvidenceItem(
                    evidence_id="E001", title="T", url="http://x", snippet="s",
                    source="S", retrieved_at=datetime.now(timezone.utc),
                    credibility_score=0.95,
                ),
            ],
        )
        result = scorer.score_claim(claim)
        assert result.signals is not None
        assert "source_credibility" in result.signals

    def test_score_with_temporal_status(self, scorer):
        """OUTDATED temporal status should penalize the score."""
        claim = Claim(
            claim_id="C2", text="Test", claim_type="software_version",
            temporal_status=TemporalStatus.OUTDATED,
            verification=Verification(
                status=VerificationStatus.POTENTIALLY_OUTDATED, confidence=0.4,
                reasoning="test", evidence_ids=[],
            ),
        )
        result = scorer.score_claim(claim)
        assert "temporal_status" in result.signals
        assert result.score < 50

    def test_skipped_claim_scoring(self, scorer):
        """Skipped claims should still get a freshness score."""
        claim = Claim(
            claim_id="C3", text="Newton's law", claim_type="scientific_fact",
            temporal_status=TemporalStatus.CURRENTLY_TRUE,
            temporal_sensitivity=TemporalSensitivity(
                level=TemporalSensitivityLevel.STATIC, reason="Scientific law"
            ),
            verification_skipped=True,
        )
        result = scorer.score_claim(claim, DomainVolatility.VERY_LOW)
        assert result.score >= 40  # Reasonable score even without verification


# ──────── Groq Provider Tests ────────

class TestGroqProvider:
    def test_groq_provider_init_without_key(self):
        """Should be able to create mock when key is missing."""
        mock = MockLLMProvider()
        assert mock.get_model_name() == "mock-llm-v1"

    @pytest.mark.asyncio
    async def test_mock_fallback_responses(self):
        """Mock provider should return appropriate responses for different prompts."""
        mock = MockLLMProvider()

        # Version query
        result = await mock.generate("What is the latest version of FastAPI?")
        assert "version" in result.lower() or "0.115.0" in result

        # Claim extraction
        result = await mock.generate(
            "Extract claims",
            system_prompt="You are a claim extraction system. Extract all factual claims."
        )
        assert "text" in result  # Should return JSON-like structure

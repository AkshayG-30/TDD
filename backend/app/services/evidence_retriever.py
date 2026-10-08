"""Evidence Retriever — searches for current evidence to verify claims.

Uses a pluggable provider interface. Supports SerpAPI and Mock providers.
"""

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import List, Optional

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.schemas import EvidenceItem, SourceType
from app.services.source_credibility import SourceCredibilityClassifier

logger = get_logger("evidence_retriever")


class EvidenceProvider(ABC):
    """Abstract interface for evidence retrieval providers."""

    @abstractmethod
    async def search(self, query: str, num_results: int = 5) -> List[EvidenceItem]:
        pass


class MockEvidenceProvider(EvidenceProvider):
    """Mock provider returning realistic test evidence."""

    MOCK_EVIDENCE_DB = {
        "fastapi": [
            EvidenceItem(
                evidence_id="E001",
                title="FastAPI - PyPI",
                url="https://pypi.org/project/fastapi/",
                snippet="FastAPI 0.115.6 — latest release. A modern, fast web framework for building APIs with Python based on standard Python type hints.",
                source="PyPI (Official Package Registry)",
                source_domain="pypi.org",
                source_type=SourceType.OFFICIAL_PRIMARY,
                credibility_score=0.90,
                retrieved_at=datetime.now(timezone.utc),
            ),
            EvidenceItem(
                evidence_id="E002",
                title="FastAPI Official Documentation",
                url="https://fastapi.tiangolo.com/",
                snippet="FastAPI framework, high performance, easy to learn. Current stable release: 0.115.6.",
                source="Official Documentation",
                source_domain="fastapi.tiangolo.com",
                source_type=SourceType.OFFICIAL_PRIMARY,
                credibility_score=0.95,
                retrieved_at=datetime.now(timezone.utc),
            ),
        ],
        "python": [
            EvidenceItem(
                evidence_id="E001",
                title="Python Downloads",
                url="https://www.python.org/downloads/",
                snippet="Python 3.13.0 is now available. Download the latest version of Python.",
                source="python.org (Official)",
                retrieved_at=datetime.now(timezone.utc),
            ),
            EvidenceItem(
                evidence_id="E002",
                title="Python Release Schedule - PEP 719",
                url="https://peps.python.org/pep-0719/",
                snippet="Python 3.13 was released on October 7, 2024. Python 3.14 is scheduled for October 2025.",
                source="Python PEPs (Official)",
                retrieved_at=datetime.now(timezone.utc),
            ),
        ],
        "react": [
            EvidenceItem(
                evidence_id="E001",
                title="React - npm",
                url="https://www.npmjs.com/package/react",
                snippet="React 19.0.0 — latest release. A JavaScript library for building user interfaces.",
                source="npm (Official Registry)",
                retrieved_at=datetime.now(timezone.utc),
            ),
        ],
        "default": [
            EvidenceItem(
                evidence_id="E001",
                title="Search Result",
                url="https://example.com/result",
                snippet="Relevant information found regarding the query topic. Details may vary based on recent updates.",
                source="Web Search",
                retrieved_at=datetime.now(timezone.utc),
            ),
        ],
    }

    async def search(self, query: str, num_results: int = 5) -> List[EvidenceItem]:
        lower = query.lower()
        for key in self.MOCK_EVIDENCE_DB:
            if key in lower and key != "default":
                items = self.MOCK_EVIDENCE_DB[key]
                # Refresh timestamps
                for item in items:
                    item.retrieved_at = datetime.now(timezone.utc)
                return items[:num_results]
        defaults = self.MOCK_EVIDENCE_DB["default"]
        for item in defaults:
            item.retrieved_at = datetime.now(timezone.utc)
        return defaults[:num_results]


class SerpAPIProvider(EvidenceProvider):
    """SerpAPI-based web search provider."""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.credibility_classifier = SourceCredibilityClassifier()

    async def search(self, query: str, num_results: int = 5) -> List[EvidenceItem]:
        import httpx
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(
                    "https://serpapi.com/search",
                    params={
                        "q": query,
                        "api_key": self.api_key,
                        "num": num_results,
                        "engine": "google",
                    },
                )
                response.raise_for_status()
                data = response.json()

            results = data.get("organic_results", [])
            evidence = []
            for i, r in enumerate(results[:num_results]):
                url = r.get("link", "")
                displayed_source = r.get("displayed_link", "Web")
                
                # Extract credibility and domain
                source_type, credibility, domain = self.credibility_classifier.classify(url, displayed_source)
                
                # Attempt to parse date from snippet or date field if SerpAPI provides it
                pub_date = None
                date_str = r.get("date")
                if date_str:
                    try:
                        from dateutil.parser import parse
                        parsed = parse(date_str)
                        if parsed.tzinfo is None:
                            parsed = parsed.replace(tzinfo=timezone.utc)
                        pub_date = parsed
                    except Exception:
                        pass
                
                evidence.append(
                    EvidenceItem(
                        evidence_id=f"E{str(i + 1).zfill(3)}",
                        title=r.get("title", "Untitled"),
                        url=url,
                        snippet=r.get("snippet", ""),
                        source=displayed_source,
                        source_domain=domain,
                        source_type=source_type,
                        credibility_score=credibility,
                        publication_date=pub_date,
                        retrieved_at=datetime.now(timezone.utc),
                    )
                )
            return evidence
        except Exception as e:
            logger.error(f"SerpAPI search failed: {e}", exc_info=True)
            return []


class EvidenceRetriever:
    """Main evidence retrieval service."""

    def __init__(self, provider: Optional[EvidenceProvider] = None):
        if provider:
            self.provider = provider
        else:
            self.provider = self._create_provider()
        logger.info(f"EvidenceRetriever initialized with {type(self.provider).__name__}")

    def _create_provider(self) -> EvidenceProvider:
        settings = get_settings()
        if settings.evidence_provider == "serpapi" and settings.effective_serpapi_key:
            return SerpAPIProvider(api_key=settings.effective_serpapi_key)
        return MockEvidenceProvider()

    async def search(self, query: str, num_results: int = 5) -> List[EvidenceItem]:
        """Search for evidence relevant to a claim."""
        logger.info(f"Searching evidence for: {query[:80]}...")
        try:
            results = await self.provider.search(query, num_results)
            logger.info(f"Found {len(results)} evidence items")
            return results
        except Exception as e:
            logger.error(f"Evidence search failed: {e}")
            return []

    async def search_for_claim(self, claim_text: str, context: str = "") -> List[EvidenceItem]:
        """Build a search query from a claim and search."""
        query = f"{claim_text} {context}".strip()
        if len(query) > 200:
            query = query[:200]
        return await self.search(query)

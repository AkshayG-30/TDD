"""Provider interfaces for the Temporal Knowledge Drift Detection pipeline v0.4.

Provides abstractions for LLM, Search, and Scraper providers to ensure
the architecture is not tightly coupled to specific implementations (e.g., Groq, SerpAPI).
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class LLMRequest(BaseModel):
    """A generalized LLM generation request."""
    prompt: str
    system_prompt: Optional[str] = None
    temperature: float = 0.0
    max_tokens: int = 4000
    json_mode: bool = False


class LLMResponse(BaseModel):
    """A generalized LLM generation response."""
    model_config = {"protected_namespaces": ()}
    content: str
    model_name: str
    usage: Optional[Dict[str, int]] = None
    latency_ms: Optional[int] = None


class LLMProvider(ABC):
    """Abstract interface for LLM providers."""
    
    @abstractmethod
    async def generate(self, request: LLMRequest) -> LLMResponse:
        """Generate text from the LLM."""
        pass


class SearchResult(BaseModel):
    """A generalized search result."""
    url: str
    title: str
    snippet: str
    source_domain: Optional[str] = None
    published_date: Optional[str] = None
    extracted_metadata: Optional[Dict[str, Any]] = None


class SearchProvider(ABC):
    """Abstract interface for search providers."""
    
    @abstractmethod
    async def search(self, query: str, num_results: int = 5) -> List[SearchResult]:
        """Perform a search query and return normalized results."""
        pass


class ScrapeResult(BaseModel):
    """A generalized scrape result."""
    url: str
    content: str
    title: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    status_code: int = 200


class ScraperProvider(ABC):
    """Abstract interface for web scrapers."""
    
    @abstractmethod
    async def scrape(self, url: str) -> ScrapeResult:
        """Fetch and extract content from a URL."""
        pass

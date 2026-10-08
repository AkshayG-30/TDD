
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.schemas import EvidenceItem, Claim
from app.models.provider_interfaces import SearchProvider, SearchResult

from app.services.source_credibility import SourceCredibilityClassifier
from app.services.source_importance import SourceImportanceEngine
from app.services.source_independence import SourceIndependenceDetector

logger = get_logger("search_orchestrator")


class SerpApiSearchProvider(SearchProvider):
    def __init__(self, primary_key: str, fallback_key: Optional[str] = None):
        self.primary_key = primary_key
        self.fallback_key = fallback_key
        self.current_key = primary_key
        try:
            import httpx
            self.httpx = httpx
        except ImportError:
            raise ImportError("httpx is required. Install with pip install httpx")

    async def _execute_search(self, client, key: str, query: str, num_results: int):
        response = await client.get(
            "https://serpapi.com/search.json",
            params={
                "q": query,
                "api_key": key,
                "engine": "google",
                "num": num_results,
            },
        )
        if response.status_code == 429:
            raise RuntimeError("SerpAPI rate limit or quota exceeded (HTTP 429)")
        response.raise_for_status()
        data = response.json()
        if "error" in data:
            raise RuntimeError(f"SerpAPI API error: {data['error']}")
        return data

    async def search(self, query: str, num_results: int = 5, timeout: float = 30.0) -> List[SearchResult]:
        keys_to_try = [self.current_key]
        if self.fallback_key and self.fallback_key != self.current_key:
            keys_to_try.append(self.fallback_key)

        data = None
        last_error = None
        async with self.httpx.AsyncClient(timeout=timeout) as client:
            for key in keys_to_try:
                try:
                    data = await self._execute_search(client, key, query, num_results)
                    if key != self.current_key:
                        logger.warning("Active SerpAPI key switched to fallback key.")
                        self.current_key = key
                    break
                except Exception as e:
                    last_error = e
                    logger.warning(f"SerpAPI search with key (...{key[-6:]}) failed for '{query}': {e}")
                    if self.fallback_key and key != self.fallback_key:
                        logger.info(f"Failing over to alternate SerpAPI key (...{self.fallback_key[-6:]})")
                        continue

        if not data:
            logger.error(f"All SerpAPI search attempts failed for query '{query}': {last_error}")
            return []

        results = []
        for result in data.get("organic_results", [])[:num_results]:
            results.append(
                SearchResult(
                    url=result.get("link", ""),
                    title=result.get("title", ""),
                    snippet=result.get("snippet", ""),
                )
            )
        return results


class MockSearchProvider(SearchProvider):
    async def search(self, query: str, num_results: int = 5, timeout: float = 30.0) -> List[SearchResult]:
        return [
            SearchResult(
                url="https://mock.com/1",
                title="Mock Result 1",
                snippet=f"Mock result for {query}",
            )
        ]


class SearchOrchestrator:
    def __init__(self):
        settings = get_settings()
        if settings.evidence_provider == "serpapi" and settings.effective_serpapi_key:
            self.provider = SerpApiSearchProvider(
                primary_key=settings.effective_serpapi_key,
                fallback_key=settings.effective_serpapi_fallback_key,
            )
        else:
            self.provider = MockSearchProvider()
            
        self.credibility_classifier = SourceCredibilityClassifier()
        self.importance_engine = SourceImportanceEngine()
        self.independence_detector = SourceIndependenceDetector()

    async def gather_evidence(
        self, queries: List[str], claim: Optional[Claim] = None, timeout: float = 30.0
    ) -> List[EvidenceItem]:
        """Execute multiple queries in parallel, gather evidence, and score/cluster it."""
        import asyncio
        if not queries:
            return []
        
        target_claim = claim or Claim(claim_id="C000", text=queries[0], claim_type="general_fact")
        
        # Run all search queries in parallel
        search_tasks = [self.provider.search(query, timeout=timeout) for query in queries]
        results_lists = await asyncio.gather(*search_tasks, return_exceptions=True)
        
        all_results = []
        for results in results_lists:
            if isinstance(results, Exception):
                logger.warning(f"Search query failed: {results}")
                continue
            all_results.extend(results)

        evidence_items = []
        for res in all_results:
            item = EvidenceItem(
                evidence_id=str(uuid.uuid4()),
                url=res.url,
                title=res.title,
                snippet=res.snippet,
                source="Web Search",
                retrieved_at=datetime.now(timezone.utc)
            )
        
            source_type, cred_score, domain = self.credibility_classifier.classify(item.url, item.source)
            item.source_type = source_type
            item.credibility_score = cred_score
            item.source_domain = domain
            
      
            importance = self.importance_engine.evaluate(item.url, item.source_type, target_claim)
            item.importance = importance
            
            evidence_items.append(item)
            
        clusters = self.independence_detector.cluster_evidence(evidence_items)
        

        final_evidence = []
        for cluster in clusters:
       
            cluster.sort(key=lambda e: e.importance.final_score if e.importance else 0.0, reverse=True)
      
            if cluster:
          
                rep = cluster[0]
                if rep.importance:
                    rep.importance.independence = max(0.1, 1.0 - (len(cluster) * 0.1))
                final_evidence.append(rep)
                
     
        final_evidence.sort(key=lambda e: e.importance.final_score if e.importance else 0.0, reverse=True)
        return final_evidence[:get_settings().max_sources]

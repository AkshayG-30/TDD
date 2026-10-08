"""Query Planning Engine for v0.4.

Generates multiple evidence-seeking queries based on a question and its temporal intent.
Iteratively generates new queries if evidence is insufficient or conflicting.
"""
import json
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone

from app.core.logging import get_logger
from app.models.schemas import TemporalIntent
from app.services.llm_service import LLMService

logger = get_logger("query_planner")


class QueryPlanner:
    def __init__(self, llm_service: Optional[LLMService] = None):
        self.llm_service = llm_service or LLMService()

    async def generate_initial_queries(
        self, 
        question: str, 
        intent: TemporalIntent,
        volatility: int
    ) -> List[str]:
        """Generate a set of search queries for a given question and intent."""
        
        intent_str = intent.value if hasattr(intent, "value") else str(intent)
        prompt = (
            f"Generate 3-5 distinct search queries to find evidence for the following question.\n"
            f"Question: \"{question}\"\n"
            f"Temporal Intent: {intent_str}\n"
            f"Volatility Level: {volatility}\n\n"
            "Include variations such as:\n"
            "- A direct query\n"
            "- A temporal query (e.g., adding current year or 'latest')\n"
            "- An event query (e.g., 'announcement', 'update')\n"
            "Return ONLY a JSON array of strings, e.g. [\"query 1\", \"query 2\"]."
        )

        system_prompt = (
            "You are a Search Query Planner. Your goal is to generate highly effective search engine queries "
            "to verify the factual correctness of a question. Focus on finding authoritative, independent evidence."
        )

        try:
            response_text = await self.llm_service.generate_current_evidence(
                prompt, system_prompt, max_tokens=150
            )
            start = response_text.find('[')
            end = response_text.rfind(']') + 1
            if start != -1 and end != 0:
                queries = json.loads(response_text[start:end])
                if isinstance(queries, list) and all(isinstance(q, str) for q in queries):
                    return queries
        except Exception as e:
            logger.error(f"Failed to generate queries: {e}")
            
        # Fallback
        return [
            question,
            f"{question} current {datetime.now().year}",
            f"{question} news announcement"
        ]

    async def generate_followup_queries(
        self,
        question: str,
        unresolved_claims: List[str],
        conflicting_evidence: List[str]
    ) -> List[str]:
        """Generate follow-up queries when evidence is insufficient or conflicts."""
        # Simple fallback for now
        queries = []
        for claim in unresolved_claims[:2]:
            queries.append(f"{claim} evidence")
        
        if conflicting_evidence:
            queries.append(f"{question} clarification debate")
            
        return queries or [f"{question} deep dive authoritative"]

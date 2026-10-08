"""Dynamic Source Importance Engine for v0.4.

Dynamically evaluates source importance for a specific claim rather than using fixed rules.
Calculates a 10-dimensional vector and a final dynamic_source_score.
"""
from typing import Dict, Any, List

from app.core.logging import get_logger
from app.models.schemas import SourceImportance, SourceType, Claim

logger = get_logger("source_importance")


class SourceImportanceEngine:
    def __init__(self):
        pass

    def evaluate(self, source_url: str, source_type: SourceType, claim: Claim) -> SourceImportance:
        """Evaluate a source against a claim to determine its importance vector.
        
        Args:
            source_url: URL of the source.
            source_type: The classified type of the source.
            claim: The claim being verified.
            
        Returns:
            SourceImportance object containing the 10 dimensions and a final score.
        """
        # MVP implementations of the 10 dimensions
        
        # 1. Authority
        authority = 0.5
        if source_type in (SourceType.OFFICIAL_PRIMARY, SourceType.GOVERNMENT):
            authority = 0.95
        elif source_type in (SourceType.ACADEMIC, SourceType.STANDARDS):
            authority = 0.85
        elif source_type == SourceType.REPUTABLE_NEWS:
            authority = 0.75
            
        # 2. Relevance (mocked based on keywords)
        relevance = 0.7  # Default good relevance if retrieved
        if claim.subject and claim.subject.lower() in source_url.lower():
            relevance = 0.9
            
        # 3. Directness
        directness = 0.6
        if source_type == SourceType.OFFICIAL_PRIMARY:
            directness = 0.9
            
        # 4. Recency
        recency = 0.8  # Assume recent since it's freshly searched
        
        # 5. Temporal Alignment
        temporal_alignment = 0.7
        
        # 6. Specificity
        specificity = 0.6
        
        # 7. Provenance
        provenance = authority * 0.9
        
        # 8. Independence (will be adjusted later by independence detector)
        independence = 1.0
        
        # 9. Corroboration (adjusted later)
        corroboration = 0.5
        
        # 10. Freshness
        freshness = 0.8
        
        # Calculate final score (weighted average)
        weights = {
            "authority": 0.2,
            "relevance": 0.15,
            "directness": 0.1,
            "recency": 0.1,
            "temporal_alignment": 0.15,
            "specificity": 0.05,
            "provenance": 0.05,
            "independence": 0.1,
            "corroboration": 0.05,
            "freshness": 0.05,
        }
        
        final_score = (
            authority * weights["authority"] +
            relevance * weights["relevance"] +
            directness * weights["directness"] +
            recency * weights["recency"] +
            temporal_alignment * weights["temporal_alignment"] +
            specificity * weights["specificity"] +
            provenance * weights["provenance"] +
            independence * weights["independence"] +
            corroboration * weights["corroboration"] +
            freshness * weights["freshness"]
        )
        
        return SourceImportance(
            authority=round(authority, 3),
            relevance=round(relevance, 3),
            directness=round(directness, 3),
            recency=round(recency, 3),
            temporal_alignment=round(temporal_alignment, 3),
            specificity=round(specificity, 3),
            provenance=round(provenance, 3),
            independence=round(independence, 3),
            corroboration=round(corroboration, 3),
            freshness=round(freshness, 3),
            final_score=round(final_score, 3)
        )

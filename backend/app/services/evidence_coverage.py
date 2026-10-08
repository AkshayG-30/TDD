"""Evidence Coverage Analyzer for v0.4.

Determines if the current cluster of evidence sufficiently covers the claim
or if another search iteration is required.
"""
from typing import List

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.schemas import EvidenceItem, Claim

logger = get_logger("evidence_coverage")


class EvidenceCoverageAnalyzer:
    def __init__(self):
        self.settings = get_settings()

    def evaluate_coverage(self, claim: Claim, evidence: List[EvidenceItem]) -> bool:
        """Evaluate if the current evidence is sufficient to make a judgment.
        
        Args:
            claim: The claim being verified.
            evidence: The current set of filtered evidence items.
            
        Returns:
            True if coverage is sufficient, False if more searching is needed.
        """
        if not evidence:
            return False
            
        # 1. Total Evidence Count
        if len(evidence) < 2:
            return False
            
        # 2. Cumulative Importance
        total_importance = sum(e.importance.final_score for e in evidence if e.importance)
        if total_importance < self.settings.min_coverage:
            logger.info(f"Insufficient cumulative importance: {total_importance} < {self.settings.min_coverage}")
            return False
            
        # 3. Source Independence (are they all from the same cluster?)
        # For this simple check, we assume if we have 2 items with high independence scores, we're good.
        independent_sources = sum(1 for e in evidence if e.importance and e.importance.independence >= 0.8)
        if independent_sources < 2:
            logger.info(f"Insufficient independent sources: {independent_sources} < 2")
            return False
            
        return True

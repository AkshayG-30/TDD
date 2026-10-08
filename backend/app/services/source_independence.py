"""Source Independence Detector for v0.4.

Detects when multiple evidence sources originate from the same information
to prevent treating copies as independent corroboration.
"""
from typing import List, Dict, Set
from collections import defaultdict

from app.core.logging import get_logger
from app.models.schemas import EvidenceItem

logger = get_logger("source_independence")


class SourceIndependenceDetector:
    def __init__(self):
        pass

    def cluster_evidence(self, evidence: List[EvidenceItem]) -> List[List[EvidenceItem]]:
        """Cluster evidence items based on similarity to detect non-independent sources.
        
        Args:
            evidence: List of retrieved evidence items.
            
        Returns:
            List of clusters, where each cluster is a list of EvidenceItems.
        """
        if not evidence:
            return []
            
        clusters: List[List[EvidenceItem]] = []
        assigned: Set[str] = set()
        
        for item in evidence:
            if item.evidence_id in assigned:
                continue
                
            current_cluster = [item]
            assigned.add(item.evidence_id)
            
            # Compare with all other unassigned items
            for other in evidence:
                if other.evidence_id in assigned:
                    continue
                    
                # Heuristic: same domain or highly similar snippet
                is_similar = self._are_similar(item, other)
                
                if is_similar:
                    current_cluster.append(other)
                    assigned.add(other.evidence_id)
                    
            clusters.append(current_cluster)
            
        logger.info(f"Clustered {len(evidence)} evidence items into {len(clusters)} independent clusters.")
        return clusters

    def _are_similar(self, item1: EvidenceItem, item2: EvidenceItem) -> bool:
        """Heuristic to check if two items are likely derived from the same source."""
        # 1. Exact same domain
        if item1.source_domain and item2.source_domain and item1.source_domain == item2.source_domain:
            return True
            
        # 2. Textual overlap in snippets (Jaccard similarity of words)
        words1 = set(item1.snippet.lower().split())
        words2 = set(item2.snippet.lower().split())
        
        if not words1 or not words2:
            return False
            
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        jaccard = len(intersection) / len(union) if union else 0
        
        # High threshold for treating as a copy
        if jaccard > 0.6:
            return True
            
        return False

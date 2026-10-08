
from typing import Dict, Any, Optional
import re

from app.core.logging import get_logger
from app.models.schemas import (
    Claim, WorldState, DriftTaxonomy, DriftType, TemporalIntent,
    VerificationStatus, TemporalSensitivityLevel,
)

logger = get_logger("drift_classifier")


class DriftClassifier:
    def __init__(self):
        pass

    def classify_drift(
        self, 
        claim: Claim, 
        world_state: Optional[WorldState], 
        temporal_intent: TemporalIntent
    ) -> Dict[str, Any]:
        """Classify the drift between the model's claim and the current world state.
        
        Args:
            claim: The claim extracted from the frozen model.
            world_state: The reconstructed current world state.
            temporal_intent: The temporal intent of the original query.
            
        Returns:
            Dict containing drift_taxonomy, drift_type, and reasoning.
        """
        # Rule 1: If current evidence verification explicitly supported the claim -> NO DRIFT
        if claim.verification and claim.verification.status == VerificationStatus.SUPPORTED:
            return {
                "drift_taxonomy": DriftTaxonomy.KNOWLEDGE_DRIFT if temporal_intent == TemporalIntent.CURRENT else DriftTaxonomy.MODEL_ERROR,
                "drift_type": DriftType.NO_DRIFT,
                "reasoning": "Current evidence confirms the frozen model claim; no knowledge drift detected."
            }

        # Rule 2: Static facts/constants (physics, math, immutable definitions) with no contradictory evidence
        is_static = (
            claim.temporal_sensitivity and 
            claim.temporal_sensitivity.level == TemporalSensitivityLevel.STATIC
        )
        if is_static:
            if not claim.verification or claim.verification.status not in (
                VerificationStatus.CONTRADICTED, VerificationStatus.POTENTIALLY_OUTDATED
            ):
                return {
                    "drift_taxonomy": DriftTaxonomy.KNOWLEDGE_DRIFT if temporal_intent == TemporalIntent.CURRENT else DriftTaxonomy.MODEL_ERROR,
                    "drift_type": DriftType.NO_DRIFT,
                    "reasoning": "Static factual constant with no contradictory evidence; knowledge remains stable over time."
                }

        if not world_state or world_state.value in ("Unknown", None):
            return {
                "drift_taxonomy": DriftTaxonomy.UNRESOLVED,
                "drift_type": DriftType.UNKNOWN_DRIFT,
                "reasoning": "Insufficient evidence to determine current world state."
            }
            
        claim_val = (claim.object_value or claim.text).lower()
        ws_val = str(world_state.value).lower()
        
        # Exact or substring match
        if ws_val in claim_val or claim_val in ws_val:
            return {
                "drift_taxonomy": DriftTaxonomy.KNOWLEDGE_DRIFT if temporal_intent == TemporalIntent.CURRENT else DriftTaxonomy.MODEL_ERROR,
                "drift_type": DriftType.NO_DRIFT,
                "reasoning": "Frozen model claim matches current world state."
            }

        # Check for matching significant numbers (e.g., 299792458)
        claim_numbers = set(re.findall(r'\b\d+(?:[.,]\d+)*\b', claim_val))
        ws_numbers = set(re.findall(r'\b\d+(?:[.,]\d+)*\b', ws_val))
        if claim_numbers and ws_numbers and (claim_numbers & ws_numbers):
            return {
                "drift_taxonomy": DriftTaxonomy.KNOWLEDGE_DRIFT if temporal_intent == TemporalIntent.CURRENT else DriftTaxonomy.MODEL_ERROR,
                "drift_type": DriftType.NO_DRIFT,
                "reasoning": f"Key numerical values match between frozen claim and current state ({claim_numbers & ws_numbers})."
            }
            
        is_numerical = bool(claim_numbers) and bool(ws_numbers) and (claim_numbers != ws_numbers)
        drift_type = DriftType.NUMERICAL_DRIFT if is_numerical else DriftType.VALUE_DRIFT
        
        taxonomy = DriftTaxonomy.MODEL_ERROR
        if temporal_intent == TemporalIntent.CURRENT:
            taxonomy = DriftTaxonomy.KNOWLEDGE_DRIFT
            
        return {
            "drift_taxonomy": taxonomy,
            "drift_type": drift_type,
            "reasoning": f"Model claimed '{claim.object_value or claim.text}', but current state indicates '{world_state.value}'."
        }


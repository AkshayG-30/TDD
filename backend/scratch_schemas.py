import re

with open("app/models/schemas.py", "r", encoding="utf-8") as f:
    content = f.read()

# 1. Add v0.4 Enums
v04_enums = """
class DriftTaxonomy(str, Enum):
    MODEL_ERROR = "MODEL_ERROR"
    KNOWLEDGE_DRIFT = "KNOWLEDGE_DRIFT"
    UNRESOLVED = "UNRESOLVED"

class DriftType(str, Enum):
    NO_DRIFT = "NO_DRIFT"
    VALUE_DRIFT = "VALUE_DRIFT"
    RELATIONSHIP_DRIFT = "RELATIONSHIP_DRIFT"
    NUMERICAL_DRIFT = "NUMERICAL_DRIFT"
    STATUS_DRIFT = "STATUS_DRIFT"
    ADDITION_DRIFT = "ADDITION_DRIFT"
    REMOVAL_DRIFT = "REMOVAL_DRIFT"
    TEMPORAL_STATE_DRIFT = "TEMPORAL_STATE_DRIFT"
    POLICY_DRIFT = "POLICY_DRIFT"
    ENTITY_DRIFT = "ENTITY_DRIFT"
    MULTI_HOP_DRIFT = "MULTI_HOP_DRIFT"
    PARTIAL_DRIFT = "PARTIAL_DRIFT"
    UNKNOWN_DRIFT = "UNKNOWN_DRIFT"

class TemporalIntent(str, Enum):
    CURRENT = "CURRENT"
    HISTORICAL = "HISTORICAL"
    FUTURE = "FUTURE"
    RANGE = "RANGE"
    STATIC = "STATIC"
    UNKNOWN = "UNKNOWN"

class EvidenceStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    LIKELY_SUPPORTED = "LIKELY_SUPPORTED"
    UNCERTAIN = "UNCERTAIN"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"

"""

content = content.replace("# v0.3 enums", "# v0.4 enums\n" + v04_enums + "\n# v0.3 enums")

# 2. Add SourceImportance and WorldState models
v04_models = """
class SourceImportance(BaseModel):
    authority: float = 0.0
    relevance: float = 0.0
    directness: float = 0.0
    recency: float = 0.0
    temporal_alignment: float = 0.0
    specificity: float = 0.0
    provenance: float = 0.0
    independence: float = 0.0
    corroboration: float = 0.0
    freshness: float = 0.0
    final_score: float = 0.0

class WorldState(BaseModel):
    entity: str
    relation: str
    value: str
    valid_from: Optional[str] = None
    valid_until: Optional[str] = None
    confidence: float = 0.0
    supporting_sources: List[str] = Field(default_factory=list)

"""

content = content.replace("class EvidenceItem(BaseModel):", v04_models + "\nclass EvidenceItem(BaseModel):")

# 3. Add to EvidenceItem
content = content.replace("credibility_score: Optional[float] = Field(None, ge=0.0, le=1.0)", "credibility_score: Optional[float] = Field(None, ge=0.0, le=1.0)\n    # v0.4\n    importance: Optional[SourceImportance] = None")

# 4. Add to AnalyzeResponse
analyze_resp_v04 = """
    # v0.4 dual-model response structure
    frozen_model: Optional[Dict[str, Any]] = None
    current_state: Optional[Dict[str, Any]] = None
    temporal_analysis: Optional[Dict[str, Any]] = None
    source_analysis: Optional[Dict[str, Any]] = None
    drift: Optional[Dict[str, Any]] = None
    historical_analysis: Optional[Dict[str, Any]] = None
    evidence_status: Optional[str] = None
"""

content = content.replace("what_changed: List[WhatChanged] = Field(default_factory=list)", "what_changed: List[WhatChanged] = Field(default_factory=list)\n" + analyze_resp_v04)

with open("app/models/schemas.py", "w", encoding="utf-8") as f:
    f.write(content)
print("Updated schemas.py successfully.")

import re

with open("app/core/config.py", "r", encoding="utf-8") as f:
    content = f.read()

v04_config = """    # v0.4 Dual Model Config
    frozen_model_provider: str = "groq"
    frozen_model_name: str = "llama-3.1-8b-instant"
    current_model_provider: str = "groq"
    current_model_name: str = "llama-3.1-8b-instant"
    
    # v0.4 Search Limits
    max_search_iterations: int = 3
    max_queries: int = 5
    max_sources: int = 15
    search_timeout: int = 30
    
    # v0.4 Scoring Thresholds
    min_evidence_score: float = 0.5
    min_coverage: float = 0.7
    min_corroboration: float = 0.6
    min_temporal_confidence: float = 0.6
"""

# Insert right after model_name: str = "gpt-4o-mini"
content = content.replace(
    'model_name: str = "gpt-4o-mini"',
    'model_name: str = "gpt-4o-mini"\n\n' + v04_config
)

with open("app/core/config.py", "w", encoding="utf-8") as f:
    f.write(content)
print("Updated config.py successfully.")

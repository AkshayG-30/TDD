import re

with open("app/services/pipeline.py", "r", encoding="utf-8") as f:
    content = f.read()

# Replace the schemas import to include TemporalRisk
new_schemas_import = """from app.models.schemas import (
    AnalyzeRequest, AnalyzeResponse, OverallAssessment, PipelineMetadata,
    TemporalSensitivityLevel, TemporalStatus, TimelineEvent,
    VerificationMetadata, TemporalRisk,
)"""

content = re.sub(
    r"from app\.models\.schemas import \([\s\S]*?\)",
    new_schemas_import,
    content
)

with open("app/services/pipeline.py", "w", encoding="utf-8") as f:
    f.write(content)
print("Updated pipeline.py imports successfully.")

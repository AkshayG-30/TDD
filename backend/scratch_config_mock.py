import re

with open("app/core/config.py", "r", encoding="utf-8") as f:
    content = f.read()

# Replace providers with mock
content = content.replace('frozen_model_provider: str = "groq"', 'frozen_model_provider: str = "mock"')
content = content.replace('current_model_provider: str = "groq"', 'current_model_provider: str = "mock"')
content = content.replace('evidence_provider: str = "serpapi"', 'evidence_provider: str = "mock"')

with open("app/core/config.py", "w", encoding="utf-8") as f:
    f.write(content)
print("Updated config to use mock providers.")

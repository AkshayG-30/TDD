import re

with open("app/core/config.py", "r", encoding="utf-8") as f:
    content = f.read()

content = content.replace("llama-3.1-8b-instant", "llama-3.3-70b-versatile")

with open("app/core/config.py", "w", encoding="utf-8") as f:
    f.write(content)

with open("app/services/llm_service.py", "r", encoding="utf-8") as f:
    content = f.read()

fix_llm = """    async def generate_current_evidence(self, prompt: str, system_prompt: str) -> str:
        \"\"\"Generate with the current evidence model.\"\"\"
        try:
            return await self.current_model.generate(prompt=prompt, system_prompt=system_prompt)
        except Exception as e:
            logger.error(f"Current evidence model generation failed: {e}")
            return ""

    async def generate_with_system(self, prompt: str, system_prompt: str) -> str:
        \"\"\"Backward compatibility for older services.\"\"\"
        return await self.generate_current_evidence(prompt, system_prompt)
"""
content = content.replace(
    'async def generate_current_evidence(self, prompt: str, system_prompt: str) -> str:\n        """Generate with the current evidence model."""\n        try:\n            return await self.current_model.generate(prompt=prompt, system_prompt=system_prompt)\n        except Exception as e:\n            logger.error(f"Current evidence model generation failed: {e}")\n            return ""',
    fix_llm
)

with open("app/services/llm_service.py", "w", encoding="utf-8") as f:
    f.write(content)
print("Fixed issues.")

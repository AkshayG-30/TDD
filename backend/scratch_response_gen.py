import re

with open("app/services/response_generator.py", "r", encoding="utf-8") as f:
    content = f.read()

# Replace ResponseGenerator implementation
new_rg = """
class ResponseGenerator:
    \"\"\"Generates the final response combining all pipeline results.\"\"\"

    def __init__(self, llm_service):
        self.llm_service = llm_service

    async def generate_final_response(
        self,
        question: str,
        initial_answer: str,
        claims: List[Claim],
        reference_date: Optional[str] = None,
    ) -> str:
        \"\"\"Generate a corrected/annotated final answer for v0.4.\"\"\"
        
        # Build claims context
        claims_context = []
        for i, c in enumerate(claims):
            context = f"Claim {i+1}: {c.text}\\nStatus: {c.temporal_status}\\n"
            if hasattr(c, "evidence") and c.evidence:
                context += f"Evidence snippet: {c.evidence[0].snippet}\\n"
            claims_context.append(context)

        prompt = (
            f"Original Question: {question}\\n"
            f"Reference Date: {reference_date or 'None'}\\n"
            f"Frozen Model Answer: {initial_answer}\\n\\n"
            "=== Verified Claims & Current World State ===\\n"
            + "\\n".join(claims_context)
            + "\\n\\nPlease generate the corrected final answer."
        )

        try:
            # Check if llm_service has generate_current_evidence (v0.4)
            if hasattr(self.llm_service, "generate_current_evidence"):
                return await self.llm_service.generate_current_evidence(prompt, FINAL_ANSWER_SYSTEM_PROMPT)
            else:
                return await self.llm_service.generate_with_system(prompt, FINAL_ANSWER_SYSTEM_PROMPT)
        except Exception as e:
            logger.error(f"Failed to generate final response: {e}")
            return f"[Error: Failed to generate response - {e}]"
            
    async def generate_final_answer(self, *args, **kwargs):
        # Backward comp
        return await self.generate_final_response(*args, **kwargs)
"""

content = re.sub(
    r"class ResponseGenerator:.*",
    new_rg,
    content,
    flags=re.DOTALL
)

with open("app/services/response_generator.py", "w", encoding="utf-8") as f:
    f.write(content)
print("Updated response_generator.py successfully.")

import re

with open("app/services/llm_service.py", "r", encoding="utf-8") as f:
    content = f.read()

# Replace LLMService implementation
new_service = """
class DualModelService:
    \"\"\"v0.4 Dual-Model Service for managing the Frozen and Current models.\"\"\"

    def __init__(self):
        self.frozen_model = self._create_provider("frozen")
        self.current_model = self._create_provider("current")
        logger.info(f"DualModelService initialized. Frozen: {self.frozen_model.get_model_name()}, Current: {self.current_model.get_model_name()}")

    def _create_provider(self, model_type: str) -> LLMProvider:
        settings = get_settings()
        
        if model_type == "frozen":
            provider_type = settings.frozen_model_provider
            model_name = settings.frozen_model_name
        else:
            provider_type = settings.current_model_provider
            model_name = settings.current_model_name
            
        if provider_type == "groq":
            if not settings.groq_api_key:
                logger.warning(f"Groq API key not set for {model_type}, falling back to mock provider")
                return MockLLMProvider()
            return GroqLLMProvider(api_key=settings.groq_api_key, model_name=model_name)
        elif provider_type == "openai":
            if not settings.openai_api_key:
                logger.warning(f"OpenAI API key not set for {model_type}, falling back to mock provider")
                return MockLLMProvider()
            return OpenAIProvider(api_key=settings.openai_api_key, model_name=model_name)
        else:
            return MockLLMProvider()

    async def generate_frozen_answer(self, question: str) -> LLMResponse:
        \"\"\"Generate answer using the frozen model.\"\"\"
        try:
            answer = await self.frozen_model.generate(
                prompt=question,
                system_prompt="You are a knowledgeable assistant. Answer the following question accurately based on your parametric knowledge."
            )
        except Exception as e:
            logger.error(f"Frozen model generation failed: {e}")
            answer = f"[Error: Frozen LLM unavailable - {e}]"

        return LLMResponse(
            answer=answer,
            model_name=self.frozen_model.get_model_name(),
            timestamp=datetime.now(timezone.utc),
        )

    async def generate_current_evidence(self, prompt: str, system_prompt: str) -> str:
        \"\"\"Generate with the current evidence model.\"\"\"
        try:
            return await self.current_model.generate(prompt=prompt, system_prompt=system_prompt)
        except Exception as e:
            logger.error(f"Current evidence model generation failed: {e}")
            return ""

# Backward compatibility
class LLMService(DualModelService):
    async def generate_answer(self, question: str) -> LLMResponse:
        return await self.generate_frozen_answer(question)
        
    async def generate_with_system(self, prompt: str, system_prompt: str) -> str:
        return await self.generate_current_evidence(prompt, system_prompt)

"""

content = re.sub(
    r"class LLMService:.*",
    new_service,
    content,
    flags=re.DOTALL
)

with open("app/services/llm_service.py", "w", encoding="utf-8") as f:
    f.write(content)
print("Updated llm_service.py successfully.")

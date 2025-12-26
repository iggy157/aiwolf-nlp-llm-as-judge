"""
LLM client implementations for OpenAI, Claude (Anthropic), and Gemini (Google).
"""

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv())


@dataclass
class EvaluationResult:
    """Result of an LLM evaluation."""

    criterion: str
    score: float  # 1-5 scale
    reasoning: str
    details: dict[str, Any] | None = None


class BaseLLMClient(ABC):
    """Abstract base class for LLM clients."""

    def __init__(self, model: str | None = None, temperature: float | None = None):
        self.model = model
        self.temperature = temperature if temperature is not None else float(os.getenv("TEMPERATURE", "0"))

    @abstractmethod
    async def evaluate(self, prompt: str, system_prompt: str) -> str:
        """Send evaluation request to the LLM."""
        pass

    @abstractmethod
    def get_model_name(self) -> str:
        """Get the name of the model being used."""
        pass


class OpenAIClient(BaseLLMClient):
    """OpenAI API client."""

    def __init__(self, model: str | None = None, api_key: str | None = None, temperature: float | None = None):
        super().__init__(model, temperature)
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o")
        self._client = None

    def _get_client(self):
        if self._client is None:
            try:
                from openai import AsyncOpenAI
            except ImportError:
                raise ImportError(
                    "openai package is required. Install with: pip install openai"
                )
            self._client = AsyncOpenAI(api_key=self.api_key)
        return self._client

    async def evaluate(self, prompt: str, system_prompt: str) -> str:
        client = self._get_client()
        response = await client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            temperature=self.temperature,
        )
        return response.choices[0].message.content or ""

    def get_model_name(self) -> str:
        return f"OpenAI ({self.model})"


class ClaudeClient(BaseLLMClient):
    """Anthropic Claude API client."""

    def __init__(self, model: str | None = None, api_key: str | None = None, temperature: float | None = None):
        super().__init__(model, temperature)
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.model = model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
        self._client = None

    def _get_client(self):
        if self._client is None:
            try:
                from anthropic import AsyncAnthropic
            except ImportError:
                raise ImportError(
                    "anthropic package is required. Install with: pip install anthropic"
                )
            self._client = AsyncAnthropic(api_key=self.api_key)
        return self._client

    async def evaluate(self, prompt: str, system_prompt: str) -> str:
        client = self._get_client()
        response = await client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=system_prompt,
            messages=[{"role": "user", "content": prompt}],
            temperature=self.temperature,
        )
        return response.content[0].text if response.content else ""

    def get_model_name(self) -> str:
        return f"Claude ({self.model})"


class GeminiClient(BaseLLMClient):
    """Google Gemini API client."""

    def __init__(self, model: str | None = None, api_key: str | None = None, temperature: float | None = None):
        super().__init__(model, temperature)
        self.api_key = api_key or os.getenv("GOOGLE_API_KEY")
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-1.5-pro")
        self._client = None

    def _get_client(self):
        if self._client is None:
            try:
                import google.generativeai as genai
            except ImportError:
                raise ImportError(
                    "google-generativeai package is required. "
                    "Install with: pip install google-generativeai"
                )
            genai.configure(api_key=self.api_key)
            self._client = genai.GenerativeModel(
                model_name=self.model,
                system_instruction=None,  # Will be set per request
            )
        return self._client

    async def evaluate(self, prompt: str, system_prompt: str) -> str:
        try:
            import google.generativeai as genai
        except ImportError:
            raise ImportError(
                "google-generativeai package is required. "
                "Install with: pip install google-generativeai"
            )
        genai.configure(api_key=self.api_key)
        model = genai.GenerativeModel(
            model_name=self.model,
            system_instruction=system_prompt,
        )
        response = await model.generate_content_async(
            prompt,
            generation_config=genai.types.GenerationConfig(temperature=self.temperature),
        )
        return response.text if response.text else ""

    def get_model_name(self) -> str:
        return f"Gemini ({self.model})"


def get_all_clients() -> list[BaseLLMClient]:
    """Get instances of all available LLM clients."""
    clients = []

    # Try to create each client, skip if API key is not available
    if os.getenv("OPENAI_API_KEY"):
        clients.append(OpenAIClient())
    if os.getenv("ANTHROPIC_API_KEY"):
        clients.append(ClaudeClient())
    if os.getenv("GOOGLE_API_KEY"):
        clients.append(GeminiClient())

    return clients

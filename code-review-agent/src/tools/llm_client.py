"""
LLM Client wrapper with token tracking and retry logic.
"""

import asyncio
import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    content: str
    tokens_used: int
    model: str


class LLMClient:
    """
    Unified LLM client supporting OpenAI-compatible APIs.
    Includes automatic retry, token tracking, and rate limit handling.
    """

    def __init__(self, api_key: str, model: str = "gpt-4o", base_url: Optional[str] = None):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url or "https://api.openai.com/v1"
        self._total_tokens = 0

    @property
    def total_tokens_used(self) -> int:
        return self._total_tokens

    async def complete(
        self,
        user: str,
        system: Optional[str] = None,
        max_tokens: int = 2000,
        temperature: float = 0.1,
        response_format: Optional[str] = None,
        retries: int = 3,
    ) -> LLMResponse:
        """
        Send a completion request with retry logic.
        """
        import httpx

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": user})

        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if response_format == "json":
            payload["response_format"] = {"type": "json_object"}

        for attempt in range(retries):
            try:
                async with httpx.AsyncClient(timeout=60) as client:
                    resp = await client.post(
                        f"{self.base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        json=payload,
                    )
                    resp.raise_for_status()
                    data = resp.json()

                    tokens = data.get("usage", {}).get("total_tokens", 0)
                    self._total_tokens += tokens

                    return LLMResponse(
                        content=data["choices"][0]["message"]["content"],
                        tokens_used=tokens,
                        model=self.model,
                    )
            except Exception as e:
                if attempt < retries - 1:
                    wait = 2 ** attempt
                    logger.warning(f"LLM request failed (attempt {attempt+1}): {e}. Retrying in {wait}s...")
                    await asyncio.sleep(wait)
                else:
                    raise

"""Model fallback: try each configured model in order until one answers.

Each model first gets its own retries (see providers._post). Only failures that another model could avoid move on to
the next one: rate limits and quota, provider outages, timeouts, network errors and a model the key cannot use. A
rejected key or a bad request fails at once, because every model behind the same key would fail the same way.

The whole chain shares one deadline, so a request never waits longer than LLM_TOTAL_TIMEOUT_SECONDS in total.
Logs name the models and the error code only: never the key or the prompt.
"""
from __future__ import annotations

import asyncio
import logging

from vidya_shared.errors import ProviderError

from .base import ChatMessage, LLMProvider, LLMResult

log = logging.getLogger("vidya.llm")

FALLBACK_CODES = frozenset({"ai_quota", "ai_provider_down", "ai_timeout", "ai_unreachable", "ai_model_not_found"})


class FallbackProvider:
    """Looks like one provider to the rest of the app; `name` and `model` describe the primary model.
    The LLMResult it returns names the model that actually answered."""

    def __init__(self, providers: list[LLMProvider], total_timeout: float):
        if not providers:
            raise ValueError("FallbackProvider needs at least one provider")
        self.providers = providers
        self.total_timeout = total_timeout
        self.name = providers[0].name
        self.model = providers[0].model

    @property
    def fallback_models(self) -> list[str]:
        return [p.model for p in self.providers[1:]]

    async def complete(self, system: str, messages: list[ChatMessage], max_tokens: int | None = None,
                       temperature: float = 0.4, json_output: bool = False) -> LLMResult:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.total_timeout
        last_error: ProviderError | None = None
        for index, provider in enumerate(self.providers):
            remaining = deadline - loop.time()
            if remaining <= 0:
                break
            try:
                result = await asyncio.wait_for(
                    provider.complete(system, messages, max_tokens=max_tokens, temperature=temperature,
                                      json_output=json_output),
                    timeout=remaining,
                )
            except asyncio.TimeoutError:
                last_error = ProviderError("The AI took too long to respond. Try again or shorten the input.", 504,
                                           code="ai_timeout")
            except ProviderError as exc:
                if exc.code not in FALLBACK_CODES:
                    raise
                last_error = exc
            else:
                if index:
                    log.info("Answered by fallback model %s/%s", provider.name, provider.model)
                return result
            nxt = self.providers[index + 1].model if index + 1 < len(self.providers) else None
            if nxt and deadline - loop.time() > 0:
                log.warning("Model %s/%s failed (%s); falling back to %s",
                            provider.name, provider.model, last_error.code, nxt)
            else:
                log.warning("Model %s/%s failed (%s); no fallback left", provider.name, provider.model, last_error.code)
        raise last_error or ProviderError("The AI took too long to respond. Try again or shorten the input.", 504,
                                          code="ai_timeout")

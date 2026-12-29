"""Concrete LLM provider adapters. Each one only translates our common interface into one
vendor's HTTP API, so swapping providers never touches application logic or the frontend."""
from __future__ import annotations

import asyncio
import logging
import random

import httpx

from vidya_shared.errors import ProviderError

from .base import ChatMessage, LLMResult

log = logging.getLogger("vidya.llm")


def _raise_for_status(provider: str, resp: httpx.Response) -> None:
    if resp.status_code < 400:
        return
    # Do not log request bodies: they may contain student content.
    log.warning("%s returned HTTP %s", provider, resp.status_code)
    if resp.status_code in (401, 403):
        raise ProviderError(f"{provider} rejected the API key. Check the key in this backend's .env file.", 502, code="ai_invalid_key")
    if resp.status_code == 429:
        raise ProviderError(f"{provider} rate limit or quota reached. Wait a moment and try again, or check the plan's quota.", 429, code="ai_quota")
    if resp.status_code == 404:
        raise ProviderError(f"{provider} could not find the configured model. Check the model name in this backend's .env file.", 502, code="ai_model_not_found")
    if resp.status_code >= 500:
        raise ProviderError(f"{provider} is having problems right now. Try again shortly.", 502, code="ai_provider_down")
    detail = ""
    try:
        detail = str(resp.json())[:300]
    except Exception:
        detail = resp.text[:300]
    raise ProviderError(f"{provider} returned an error (HTTP {resp.status_code}).", 502, detail)


RETRY_STATUS = {429, 500, 502, 503, 504, 529}
MAX_RETRY_WAIT = 8.0
BASE_RETRY_WAIT = 1.0


def _retry_wait(resp: httpx.Response | None, attempt: int) -> float:
    """Seconds to wait before retry number `attempt + 1`: the provider's retry-after if it sent one, otherwise
    exponential backoff with full jitter (so many clients retrying at once do not hit the provider together)."""
    if resp is not None:
        try:
            return min(max(float(resp.headers.get("retry-after", "")), 0.0), MAX_RETRY_WAIT)
        except ValueError:
            pass
    ceiling = min(MAX_RETRY_WAIT, BASE_RETRY_WAIT * (2 ** attempt))
    return random.uniform(ceiling / 4, ceiling)


def _default_retries() -> int:
    from vidya_shared.settings import get_settings
    return max(0, get_settings().llm_max_retries)


async def _post(provider: str, url: str, *, headers: dict, json: dict, timeout: float, retries: int | None = None,
                retry_timeouts: bool = True) -> dict:
    """POST with retries for brief outages (dropped connections, 429/5xx, and timeouts unless retry_timeouts is
    off). Errors that will not go away by themselves (bad key, unknown model, bad request) are not retried.
    retry_timeouts is turned off when another model is configured as a fallback: a model that was too slow once is
    usually slow again, so moving on is quicker than waiting a second full timeout."""
    if retries is None:
        retries = _default_retries()
    for attempt in range(retries + 1):
        resp = None
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(url, headers=headers, json=json)
        except httpx.TimeoutException as exc:
            if attempt < retries and retry_timeouts:
                log.warning("%s timed out; retrying", provider)
                continue
            raise ProviderError(f"{provider} took too long to respond. Try again or shorten the input.", 504, code="ai_timeout") from exc
        except httpx.HTTPError as exc:
            if attempt < retries:
                await asyncio.sleep(_retry_wait(None, attempt))
                continue
            raise ProviderError(f"Could not reach {provider}. Check the server's internet connection.", 502, code="ai_unreachable") from exc
        if resp.status_code in RETRY_STATUS and attempt < retries:
            wait = _retry_wait(resp, attempt)
            log.warning("%s returned HTTP %s; retry %d of %d in %.1fs", provider, resp.status_code, attempt + 1, retries, wait)
            await asyncio.sleep(wait)
            continue
        break
    _raise_for_status(provider, resp)
    try:
        return resp.json()
    except ValueError as exc:
        raise ProviderError(f"{provider} returned an unreadable response.", 502) from exc


class AnthropicProvider:
    name = "anthropic"
    retry_timeouts = True  # set to False when a fallback model follows this one

    def __init__(self, api_key: str, model: str, url: str, timeout: float, default_max_tokens: int):
        self.api_key, self.model, self.url = api_key, model, url
        self.timeout, self.default_max_tokens = timeout, default_max_tokens

    async def complete(self, system, messages, max_tokens=None, temperature=0.4, json_output=False) -> LLMResult:
        body = {
            "model": self.model,
            "max_tokens": max_tokens or self.default_max_tokens,
            "temperature": temperature,
            "system": system,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
        }
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        data = await _post("Anthropic", self.url, headers=headers, json=body, timeout=self.timeout, retry_timeouts=self.retry_timeouts)
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        return LLMResult(text=text, provider=self.name, model=data.get("model", self.model),
                         truncated=data.get("stop_reason") == "max_tokens")


class GeminiProvider:
    name = "gemini"
    retry_timeouts = True

    def __init__(self, api_key: str, model: str, timeout: float, default_max_tokens: int):
        self.api_key, self.model = api_key, model
        self.timeout, self.default_max_tokens = timeout, default_max_tokens

    async def complete(self, system, messages, max_tokens=None, temperature=0.4, json_output=False) -> LLMResult:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        gen_config: dict = {"maxOutputTokens": max_tokens or self.default_max_tokens, "temperature": temperature}
        if json_output:
            gen_config["responseMimeType"] = "application/json"
        if self.model.startswith("gemini-3"):
            # Gemini 3 models think by default; translation and lesson text do not need deep reasoning, and a
            # low level keeps replies within the request timeout.
            gen_config["thinkingConfig"] = {"thinkingLevel": "low"}
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [
                {"role": "model" if m.role == "assistant" else "user", "parts": [{"text": m.content}]}
                for m in messages
            ],
            "generationConfig": gen_config,
        }
        headers = {"x-goog-api-key": self.api_key, "content-type": "application/json"}
        data = await _post("Google Gemini", url, headers=headers, json=body, timeout=self.timeout, retry_timeouts=self.retry_timeouts)
        candidates = data.get("candidates") or []
        if not candidates:
            reason = (data.get("promptFeedback") or {}).get("blockReason")
            raise ProviderError("Google Gemini returned no answer" + (f" (blocked: {reason})." if reason else "."))
        cand = candidates[0]
        text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []))
        return LLMResult(text=text, provider=self.name, model=self.model,
                         truncated=cand.get("finishReason") == "MAX_TOKENS")


class OpenAICompatibleProvider:
    """Works with OpenAI and any server exposing /chat/completions (Groq, OpenRouter, Ollama, vLLM ...)."""

    name = "openai_compatible"
    retry_timeouts = True

    def __init__(self, api_key: str, base_url: str, model: str, timeout: float, default_max_tokens: int):
        self.api_key, self.base_url, self.model = api_key, base_url.rstrip("/"), model
        self.timeout, self.default_max_tokens = timeout, default_max_tokens

    async def complete(self, system, messages, max_tokens=None, temperature=0.4, json_output=False) -> LLMResult:
        body = {
            "model": self.model,
            "max_tokens": max_tokens or self.default_max_tokens,
            "temperature": temperature,
            "messages": [{"role": "system", "content": system}]
            + [{"role": m.role, "content": m.content} for m in messages],
        }
        headers = {"content-type": "application/json"}
        if self.api_key:
            headers["authorization"] = f"Bearer {self.api_key}"
        data = await _post("The AI provider", f"{self.base_url}/chat/completions", headers=headers, json=body,
                           timeout=self.timeout, retry_timeouts=self.retry_timeouts)
        choices = data.get("choices") or []
        if not choices:
            raise ProviderError("The AI provider returned no answer.")
        msg = choices[0].get("message") or {}
        return LLMResult(text=msg.get("content") or "", provider=self.name, model=data.get("model", self.model),
                         truncated=choices[0].get("finish_reason") == "length")

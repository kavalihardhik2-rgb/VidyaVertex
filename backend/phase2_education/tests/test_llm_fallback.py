"""Retries, backoff and model fallback for AI calls, against a mocked HTTP transport (no real provider)."""
import asyncio

import httpx
import pytest

from vidya_shared import settings as settings_module
from vidya_shared.errors import ProviderError
from vidya_shared.llm import FallbackProvider, providers
from vidya_shared.llm.base import ChatMessage, LLMResult

MSG = [ChatMessage("user", "x")]


def ok(text="hi"):
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}]})


@pytest.fixture
def transport(monkeypatch):
    """Route Gemini requests by model name to scripted replies; record the order of calls and backoff waits."""
    state = {"script": {}, "calls": [], "sleeps": []}

    def handler(request):
        model = request.url.path.rsplit("/", 1)[-1].split(":")[0]
        state["calls"].append(model)
        replies = state["script"][model]
        reply = replies.pop(0) if len(replies) > 1 else replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply

    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler)))

    async def fake_sleep(seconds):
        state["sleeps"].append(seconds)

    monkeypatch.setattr(providers.asyncio, "sleep", fake_sleep)
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    monkeypatch.setattr(settings_module, "_settings", None)
    yield state
    settings_module._settings = None


def chain(*models, total=30.0):
    ps = [providers.GeminiProvider("k", m, 5, 100) for m in models]
    for p in ps[:-1]:
        p.retry_timeouts = False
    return FallbackProvider(ps, total)


@pytest.mark.anyio
async def test_retries_429_then_succeeds_and_honours_retry_after(transport):
    transport["script"]["a"] = [httpx.Response(429, headers={"retry-after": "3"}, json={}), ok()]
    res = await providers.GeminiProvider("k", "a", 5, 100).complete("s", MSG)
    assert res.text == "hi"
    assert transport["calls"] == ["a", "a"]
    assert transport["sleeps"] == [3.0]


@pytest.mark.anyio
async def test_retry_after_is_capped(transport):
    transport["script"]["a"] = [httpx.Response(503, headers={"retry-after": "600"}, json={}), ok()]
    await providers.GeminiProvider("k", "a", 5, 100).complete("s", MSG)
    assert transport["sleeps"] == [providers.MAX_RETRY_WAIT]


def test_backoff_is_exponential_with_jitter():
    for attempt in range(5):
        ceiling = min(providers.MAX_RETRY_WAIT, providers.BASE_RETRY_WAIT * 2 ** attempt)
        waits = {providers._retry_wait(None, attempt) for _ in range(50)}
        assert all(ceiling / 4 <= w <= ceiling for w in waits)
        assert len(waits) > 1  # jittered, not a fixed delay


@pytest.mark.anyio
@pytest.mark.parametrize("status", [500, 502, 503, 504, 529])
async def test_5xx_exhausts_retries_then_falls_back(transport, status):
    transport["script"]["a"] = [httpx.Response(status, json={})]
    transport["script"]["b"] = [ok("from b")]
    res = await chain("a", "b").complete("s", MSG)
    assert res.text == "from b" and res.model == "b"
    assert transport["calls"] == ["a", "a", "a", "b"]  # 1 try + 2 retries on a, then b
    assert len(transport["sleeps"]) == 2


@pytest.mark.anyio
@pytest.mark.parametrize("status", [400, 401, 403])
async def test_client_errors_are_not_retried_and_do_not_fall_back(transport, status):
    transport["script"]["a"] = [httpx.Response(status, json={})]
    transport["script"]["b"] = [ok()]
    with pytest.raises(ProviderError):
        await chain("a", "b").complete("s", MSG)
    assert transport["calls"] == ["a"]
    assert transport["sleeps"] == []


@pytest.mark.anyio
async def test_unknown_model_falls_back_without_retrying(transport):
    transport["script"]["a"] = [httpx.Response(404, json={})]
    transport["script"]["b"] = [ok()]
    res = await chain("a", "b").complete("s", MSG)
    assert res.model == "b"
    assert transport["calls"] == ["a", "b"]


@pytest.mark.anyio
async def test_timeout_falls_back_at_once(transport):
    transport["script"]["a"] = [httpx.ReadTimeout("slow")]
    transport["script"]["b"] = [ok()]
    res = await chain("a", "b").complete("s", MSG)
    assert res.model == "b"
    assert transport["calls"] == ["a", "b"]  # no second full timeout on the slow model


@pytest.mark.anyio
async def test_timeout_is_retried_when_there_is_no_fallback(transport):
    transport["script"]["a"] = [httpx.ReadTimeout("slow"), ok()]
    res = await providers.GeminiProvider("k", "a", 5, 100).complete("s", MSG)
    assert res.text == "hi"
    assert transport["calls"] == ["a", "a"]


@pytest.mark.anyio
async def test_network_error_is_retried(transport):
    transport["script"]["a"] = [httpx.ConnectError("down"), ok()]
    await providers.GeminiProvider("k", "a", 5, 100).complete("s", MSG)
    assert transport["calls"] == ["a", "a"]


@pytest.mark.anyio
async def test_all_models_fail_raises_last_error_and_stops(transport):
    transport["script"]["a"] = [httpx.Response(503, json={})]
    transport["script"]["b"] = [httpx.Response(429, json={})]
    transport["script"]["c"] = [httpx.Response(503, json={})]
    with pytest.raises(ProviderError) as e:
        await chain("a", "b", "c").complete("s", MSG)
    assert e.value.code == "ai_provider_down"
    assert transport["calls"] == ["a"] * 3 + ["b"] * 3 + ["c"] * 3


class SlowProvider:
    name, retry_timeouts = "fake", False

    def __init__(self, model, delay, fail=False):
        self.model, self.delay, self.fail, self.calls = model, delay, fail, 0

    async def complete(self, system, messages, **kw):
        self.calls += 1
        await asyncio.sleep(self.delay)
        if self.fail:
            raise ProviderError("down", code="ai_provider_down")
        return LLMResult("late", self.name, self.model)


@pytest.mark.anyio
async def test_total_deadline_covers_the_whole_chain():
    # a fails after 0.3s, b is still working when the 0.4s budget runs out, so c is never tried.
    a, b, c = SlowProvider("a", 0.3, fail=True), SlowProvider("b", 0.3), SlowProvider("c", 0)
    with pytest.raises(ProviderError) as e:
        await FallbackProvider([a, b, c], total_timeout=0.4).complete("s", MSG)
    assert e.value.code == "ai_timeout"
    assert (a.calls, b.calls, c.calls) == (1, 1, 0)  # the deadline stops the chain before c


def test_builder_makes_ordered_chain_from_env(monkeypatch):
    from vidya_shared import llm
    monkeypatch.setattr(llm, "_override", None)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("GEMINI_MODEL", "a")
    monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "b, a ,c")
    monkeypatch.setattr(settings_module, "_settings", None)
    try:
        p = llm.get_provider()
        assert isinstance(p, FallbackProvider)
        assert [x.model for x in p.providers] == ["a", "b", "c"]  # duplicates dropped, order kept
        assert [x.retry_timeouts for x in p.providers] == [False, False, True]
        assert llm.provider_status() == {"configured": True, "provider": "gemini", "model": "a",
                                         "fallback_models": ["b", "c"]}
        monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "")
        monkeypatch.setattr(settings_module, "_settings", None)
        assert isinstance(llm.get_provider(), providers.GeminiProvider)  # no fallbacks: plain provider
    finally:
        settings_module._settings = None

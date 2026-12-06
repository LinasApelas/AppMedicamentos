import asyncio
import json

import httpx
import pytest
from openai import RateLimitError

from syncmed_agent.agent import GroqLLM
from syncmed_agent.config import Settings


def test_groq_destino_chave_ferramentas_e_json_sem_fallback(monkeypatch):
    monkeypatch.setenv("OPENAI_BASE_URL", "https://wrong.invalid/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "wrong-provider-key")

    async def scenario():
        seen = []

        def handler(request):
            assert str(request.url) == "https://api.groq.com/openai/v1/chat/completions"
            assert request.headers["authorization"] == "Bearer groq-unit-test-only"
            seen.append(json.loads(request.content))
            return httpx.Response(200, json={
                "id": "test-completion", "object": "chat.completion", "created": 0,
                "model": "openai/gpt-oss-20b",
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": "{}"}}],
            })

        llm = GroqLLM(Settings(api_key="groq-unit-test-only"),
                      http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        try:
            messages = [{"role": "system", "content": "Regras fixas"},
                        {"role": "user", "content": "Como usar o aplicativo?"}]
            await llm.complete(messages)
            await llm.complete(messages, final=True)
        finally:
            await llm.close()
        assert len(seen) == 2
        for body in seen:
            assert body["model"] == "openai/gpt-oss-20b"
            assert body["temperature"] == 0
            assert body["reasoning_effort"] == "low"
            assert body["max_completion_tokens"] == 2048
            assert "store" not in body
        assert seen[0]["parallel_tool_calls"] is False
        assert seen[0]["tools"][0]["function"]["name"] == "buscar_no_faq"
        assert "response_format" not in seen[0]
        assert seen[1]["response_format"]["json_schema"]["strict"] is True
        assert "tools" not in seen[1]

    asyncio.run(scenario())


def test_groq_limite_de_cota_nao_repete_nem_troca_provedor():
    async def scenario():
        attempts = []

        def handler(request):
            attempts.append(str(request.url))
            return httpx.Response(429, json={"error": {
                "message": "Rate limit reached", "type": "tokens", "code": "rate_limit_exceeded",
            }})

        llm = GroqLLM(Settings(api_key="groq-unit-test-only"),
                      http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        try:
            with pytest.raises(RateLimitError):
                await llm.complete([{"role": "user", "content": "Como usar?"}])
        finally:
            await llm.close()
        assert attempts == ["https://api.groq.com/openai/v1/chat/completions"]

    asyncio.run(scenario())


def test_configuracao_usa_apenas_chave_groq(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "old-openai-key")
    monkeypatch.setenv("OPENAI_CHAT_MODEL", "old-openai-model")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_CHAT_MODEL", raising=False)
    settings = Settings.from_env()
    assert settings.api_key == ""
    assert settings.model == "openai/gpt-oss-20b"
    monkeypatch.setenv("GROQ_API_KEY", " groq-unit-test-only ")
    monkeypatch.setenv("GROQ_CHAT_MODEL", "openai/gpt-oss-120b")
    settings = Settings.from_env()
    assert settings.api_key == "groq-unit-test-only"
    assert settings.model == "openai/gpt-oss-120b"
    assert "groq-unit-test-only" not in repr(settings)

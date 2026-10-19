"""Contract tests use synthetic keys and isolated MockTransport; no paid API calls."""

import json
import pytest
import httpx
from pydantic import ValidationError
from backend.llm import Connection, ModelError, generate, list_models

RESPONSES = {
    "openai_chat": {
        "model": "actual-model",
        "choices": [
            {"message": {"content": "真实正文", "reasoning_content": "不得当作正文"}}
        ],
    },
    "azure_chat": {"choices": [{"message": {"content": "真实正文"}}]},
    "openai_responses": {
        "output": [
            {"type": "reasoning", "summary": []},
            {
                "type": "message",
                "content": [{"type": "output_text", "text": "真实正文"}],
            },
        ]
    },
    "anthropic": {
        "content": [
            {"type": "thinking", "thinking": "不得当作正文"},
            {"type": "text", "text": "真实正文"},
        ]
    },
    "gemini": {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"thought": True, "text": "不得当作正文"},
                        {"text": "真实正文"},
                    ]
                }
            }
        ]
    },
    "ollama": {"message": {"content": "真实正文"}, "eval_count": 3},
}


@pytest.mark.parametrize(
    "protocol,path,auth",
    [
        ("openai_chat", "/v1/chat/completions", "bearer"),
        ("openai_responses", "/v1/responses", "bearer"),
        ("anthropic", "/v1/messages", "x-api-key"),
        ("gemini", "/v1/models/test-model:generateContent", "x-goog-api-key"),
        ("ollama", "/v1/api/chat", "none"),
        ("azure_chat", "/v1/openai/deployments/test-model/chat/completions", "api-key"),
    ],
)
def test_native_contract(protocol, path, auth):
    def handler(r):
        assert r.url.path == path
        payload = json.loads(r.content)
        assert "not-a-real-key" not in r.url.query.decode()
        if auth != "none":
            assert (
                r.headers["authorization" if auth == "bearer" else auth]
                == ("Bearer " if auth == "bearer" else "") + "not-a-real-key"
            )
        if protocol == "openai_responses":
            assert payload["store"] is False and payload["instructions"] == "system"
        elif protocol == "anthropic":
            assert (
                r.headers["anthropic-version"] == "2023-06-01"
                and payload["system"] == "system"
                and all(m["role"] != "system" for m in payload["messages"])
            )
        elif protocol == "gemini":
            assert (
                payload["contents"][0]["parts"][0]["text"] == "user"
                and payload["systemInstruction"]["parts"][0]["text"] == "system"
            )
        elif protocol == "ollama":
            assert (
                payload["stream"] is False and payload["options"]["num_predict"] == 2048
            )
        elif protocol == "azure_chat":
            assert r.url.params["api-version"] == "2024-10-21"
        return httpx.Response(200, json=RESPONSES[protocol])

    c = Connection(
        name="test",
        protocol=protocol,
        auth=auth,
        base_url="https://models.example/v1",
        model="test-model",
        api_version="2024-10-21",
    )
    r = generate(
        c,
        "not-a-real-key",
        "system",
        [{"role": "user", "content": "user"}],
        transport=httpx.MockTransport(handler),
    )
    assert r.text == "真实正文"


@pytest.mark.parametrize("code", [401, 403, 404, 429, 500, 302])
def test_safe_errors_do_not_echo_credentials(code):
    c = Connection(name="test", base_url="https://models.example/v1", model="model")
    with pytest.raises(ModelError) as exc:
        generate(
            c,
            "not-a-real-key",
            "test",
            [{"role": "user", "content": "test"}],
            transport=httpx.MockTransport(
                lambda r: httpx.Response(code, json={"error": "not-a-real-key"})
            ),
        )
    assert "not-a-real-key" not in str(exc.value) and str(code) in str(exc.value)


@pytest.mark.parametrize(
    "protocol,data,expected",
    [
        (
            "openai_chat",
            {"data": [{"id": "model-a"}, {"id": "model-b"}]},
            ["model-a", "model-b"],
        ),
        (
            "gemini",
            {
                "models": [
                    {
                        "name": "models/gemini-a",
                        "supportedGenerationMethods": ["generateContent"],
                    },
                    {
                        "name": "models/embed",
                        "supportedGenerationMethods": ["embedContent"],
                    },
                ]
            },
            ["gemini-a"],
        ),
        ("ollama", {"models": [{"name": "qwen3:8b"}]}, ["qwen3:8b"]),
    ],
)
def test_model_listing(protocol, data, expected):
    c = Connection(
        name="test", protocol=protocol, base_url="https://models.example", auth="none"
    )
    assert (
        list_models(
            c,
            "",
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=data)),
        )
        == expected
    )


def test_mimo_auth_and_token_parameter():
    def handler(r):
        assert r.headers["api-key"] == "not-a-real-key"
        p = json.loads(r.content)
        assert "max_completion_tokens" in p and "max_tokens" not in p
        return httpx.Response(200, json=RESPONSES["openai_chat"])

    c = Connection(
        name="MiMo",
        provider="mimo",
        base_url="https://api.xiaomimimo.com/v1/chat/completions",
        model="model",
        auth="api-key",
    )
    generate(
        c,
        "not-a-real-key",
        "test",
        [{"role": "user", "content": "test"}],
        transport=httpx.MockTransport(handler),
    )


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "https://user:secret@example.com",
        "https://example.com?key=secret",
        "http://127.0.0.1:11434",
        "https://169.254.169.254/",
    ],
)
def test_unsafe_base_urls_rejected(url):
    with pytest.raises(ValidationError):
        Connection(name="test", base_url=url)


def test_empty_reasoning_only_does_not_count_as_success():
    c = Connection(name="test", base_url="https://models.example", model="model")
    with pytest.raises(ModelError):
        generate(
            c,
            "fake",
            "test",
            [{"role": "user", "content": "test"}],
            transport=httpx.MockTransport(
                lambda r: httpx.Response(
                    200,
                    json={
                        "choices": [
                            {
                                "message": {
                                    "content": None,
                                    "reasoning_content": "secret reasoning",
                                }
                            }
                        ]
                    },
                )
            ),
        )

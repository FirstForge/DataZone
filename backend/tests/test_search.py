"""Search protocol contracts without paid requests or real provider credentials."""

import json
import httpx
import pytest
from backend.search import SearchConfig, search_web, clean_results
from backend.llm import ModelError


@pytest.mark.parametrize("provider", ["tavily", "brave", "searxng"])
def test_search_sends_query_only_and_normalizes_sources(provider):
    seen = []

    def respond(r):
        seen.append(r)
        item = {
            "title": "来源",
            "url": "https://example.org/article",
            "content": "<b>公开资料</b>，不能当作内部制度",
            "description": "公开资料",
        }
        return httpx.Response(
            200,
            json={"web": {"results": [item]}}
            if provider == "brave"
            else {"results": [item]},
        )

    config = SearchConfig(
        provider=provider, base_url="https://search.example.org", enabled=True
    )
    result = search_web(
        config, "only-test-secret", "公开问题", transport=httpx.MockTransport(respond)
    )
    assert (
        result[0]["url"] == "https://example.org/article"
        and "<b>" not in result[0]["content"]
    )
    request = seen[0]
    body = (
        json.loads(request.content)
        if request.method == "POST"
        else dict(request.url.params)
    )
    assert "query" in body or "q" in body
    assert (
        "documents" not in body
        and "history" not in body
        and "only-test-secret" not in str(request.url)
    )
    if provider == "tavily":
        assert request.headers["Authorization"] == "Bearer only-test-secret"
    if provider == "brave":
        assert request.headers["X-Subscription-Token"] == "only-test-secret"


def test_search_failure_is_explicit_and_filters_unsafe_links():
    with pytest.raises(ModelError):
        search_web(
            SearchConfig(),
            "test",
            "问题",
            transport=httpx.MockTransport(lambda _: httpx.Response(429)),
        )
    with pytest.raises(ModelError):
        search_web(
            SearchConfig(),
            "test",
            "问题",
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json=[])),
        )
    assert (
        clean_results(
            [
                {"url": url, "content": "content"}
                for url in [
                    "javascript:alert(1)",
                    "file:///tmp/test",
                    "https://localhost/a",
                    "https://127.0.0.1/a",
                    "https://user:pass@example.org/a",
                ]
            ]
        )
        == []
    )

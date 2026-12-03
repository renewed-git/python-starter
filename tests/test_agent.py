"""Runs the full agent loop with a scripted fake LLM: no API key, no network."""

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

import scraper.agent as agent_mod
from scraper.fetcher import BlockedError, Page


class FakeToolModel(GenericFakeChatModel):
    """A fake chat model that accepts tools (the agent requires bind_tools)."""

    def bind_tools(self, tools, **kwargs):
        return self


class FakeFetcher:
    """Stands in for PoliteFetcher: serves canned HTML, blocks one URL."""

    def get(self, url):
        if "blocked" in url:
            raise BlockedError(f"Blocked or CAPTCHA page, skipping: {url}")
        return Page(url=url, status=200, html="<html><body><p>Hello from the test page</p></body></html>")


def make_model(*turns):
    return FakeToolModel(messages=iter(turns))


def test_agent_reads_page_and_answers(monkeypatch):
    model = make_model(
        AIMessage(content="", tool_calls=[{"name": "read_page", "args": {"url": "https://example.com/"}, "id": "1"}]),
        AIMessage(content="The page says hello."),
    )
    monkeypatch.setattr(agent_mod, "get_llm", lambda: model)

    agent, visited = agent_mod.build_agent(FakeFetcher(), max_pages=3)
    result = agent.invoke({"messages": [{"role": "user", "content": "What does the page say?"}]})

    assert visited == ["https://example.com/"]
    tool_output = [m for m in result["messages"] if m.type == "tool"][0].content
    assert "Hello from the test page" in tool_output
    assert result["messages"][-1].content == "The page says hello."


def test_agent_gets_blocked_message_instead_of_crash(monkeypatch):
    model = make_model(
        AIMessage(content="", tool_calls=[{"name": "read_page", "args": {"url": "https://example.com/blocked"}, "id": "1"}]),
        AIMessage(content="That page was blocked, so I skipped it."),
    )
    monkeypatch.setattr(agent_mod, "get_llm", lambda: model)

    agent, _ = agent_mod.build_agent(FakeFetcher(), max_pages=3)
    result = agent.invoke({"messages": [{"role": "user", "content": "Read the blocked page"}]})

    tool_output = [m for m in result["messages"] if m.type == "tool"][0].content
    assert tool_output.startswith("BLOCKED:")


def test_agent_page_budget(monkeypatch):
    calls = [
        AIMessage(content="", tool_calls=[{"name": "read_page", "args": {"url": f"https://example.com/{i}"}, "id": str(i)}])
        for i in range(3)
    ]
    model = make_model(*calls, AIMessage(content="done"))
    monkeypatch.setattr(agent_mod, "get_llm", lambda: model)

    agent, visited = agent_mod.build_agent(FakeFetcher(), max_pages=2)
    result = agent.invoke({"messages": [{"role": "user", "content": "Read three pages"}]})

    assert len(visited) == 2
    tool_outputs = [m.content for m in result["messages"] if m.type == "tool"]
    assert tool_outputs[-1].startswith("BLOCKED:") and "budget" in tool_outputs[-1]

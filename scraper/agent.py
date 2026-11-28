"""The LangChain agent: give it a goal in plain English, it decides what to fetch.

The agent only gets three tools. All network access goes through the
PoliteFetcher, so the LLM can't bypass the rate limit, robots.txt, or the
CAPTCHA stop no matter what it decides to do.
"""

from __future__ import annotations

from langchain.agents import create_agent
from langchain_core.tools import tool

from .extract import get_llm
from .fetcher import BlockedError, PoliteFetcher
from .html_utils import extract_links, html_to_text

SYSTEM_PROMPT = """You are a careful web research agent.
- Use `read_page` to read a URL and `list_links` to discover where to go next.
- Visit as few pages as needed to answer the goal (hard limit: {max_pages}).
- If a tool says a page is BLOCKED, do not retry it. Move on or report it.
- Stay on the starting site unless the goal says otherwise.
- Finish with a concise answer. When asked for data, return it as a JSON list."""


def build_agent(fetcher: PoliteFetcher, max_pages: int = 10):
    visited: list[str] = []

    def _fetch(url: str):
        if len(visited) >= max_pages:
            raise BlockedError(f"Page budget of {max_pages} used up.")
        visited.append(url)
        return fetcher.get(url)

    @tool
    def read_page(url: str) -> str:
        """Fetch a URL and return its visible text (truncated)."""
        try:
            return html_to_text(_fetch(url).html)
        except BlockedError as e:
            return f"BLOCKED: {e}"
        except Exception as e:  # network errors etc. go back to the LLM as text
            return f"ERROR: {e}"

    @tool
    def list_links(url: str) -> str:
        """Fetch a URL and return the links on it as 'text -> url' lines."""
        try:
            page = _fetch(url)
        except BlockedError as e:
            return f"BLOCKED: {e}"
        except Exception as e:
            return f"ERROR: {e}"
        return "\n".join(f"{l['text']} -> {l['url']}" for l in extract_links(page.html, url))

    @tool
    def pages_visited() -> str:
        """Return how many pages have been fetched so far and the budget."""
        return f"{len(visited)}/{max_pages}: " + ", ".join(visited)

    agent = create_agent(
        model=get_llm(),
        tools=[read_page, list_links, pages_visited],
        system_prompt=SYSTEM_PROMPT.format(max_pages=max_pages),
    )
    return agent, visited


def run_goal(goal: str, start_url: str, fetcher: PoliteFetcher, max_pages: int = 10) -> str:
    agent, visited = build_agent(fetcher, max_pages)
    result = agent.invoke(
        {"messages": [{"role": "user", "content": f"Start URL: {start_url}\nGoal: {goal}"}]}
    )
    return result["messages"][-1].content

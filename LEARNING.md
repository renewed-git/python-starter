# Learning Guide

Work through these levels in order. Each one has: **read** (what to study in
the code), **run** (prove it works), and **build** (an exercise you write
yourself). Commit after every level, so your GitHub history shows your progress.

---

## Level 0: Setup (30 min)

**Run**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v
```
The tests need no API key. Then copy `.env.example` to `.env` and add your OpenAI key.

**Learn:** why `.env` is in `.gitignore`. Leaked API keys on GitHub get scraped
by bots within minutes.

---

## Level 1: The polite fetcher (no AI yet)

**Read** `scraper/fetcher.py` top to bottom. Questions to answer for yourself:
1. What happens on the *second* request to the same host? (`_wait_turn`)
2. Why use `time.monotonic()` instead of `time.time()`?
3. What does `Retry-After` mean, and why double `backoff` each retry?
4. Why does the cache key use a SHA-256 hash of the URL?

**Run** in a Python shell:
```python
from scraper.fetcher import PoliteFetcher
f = PoliteFetcher(min_delay=2)
for n in range(1, 4):
    p = f.get(f"https://books.toscrape.com/catalogue/page-{n}.html")
    print(p.url, p.status, p.from_cache)
```
Run it twice. The second run should be instant because it is all cache hits.

**Build**
- [ ] Add a `max_pages_per_host` limit that raises `BlockedError` when it is exceeded.
- [ ] Add logging (`import logging`) that prints each URL, its status, and the wait time.
- [ ] Write a test for your limit in `tests/test_fetcher.py`.

---

## Level 2: HTML to LLM-ready text

**Read** `scraper/html_utils.py`.

**Learn:** LLMs charge per token. Raw HTML is about 80% markup. Stripping it
cuts cost and improves accuracy. `max_chars` is a crude token budget.

**Build**
- [ ] Use `tiktoken` to measure tokens before and after `html_to_text` on a real page.
- [ ] Replace the character limit with a token limit.
- [ ] Bonus: split long pages into chunks and extract from each (LangChain's
      `RecursiveCharacterTextSplitter`).

---

## Level 3: Structured extraction (your first LLM call)

**Read** `scraper/extract.py`. The key line is `llm.with_structured_output(schema)`.
LangChain turns your Pydantic model into a JSON schema, the model is forced to
answer in that shape, and the result is validated.

**Run**
```powershell
python -m scraper extract https://books.toscrape.com/ --schema books --out books.json
```

**Build**
- [ ] Add a new schema, e.g. `HNStory(title, points, comments, url)`, register it in
      `SCHEMAS`, and run it on `https://news.ycombinator.com/`.
- [ ] Add a `Field(description=...)` to every field and see if accuracy improves.
- [ ] Compare `gpt-4o-mini` with a bigger model (set `OPENAI_MODEL` in `.env`).
      Record the cost and accuracy differences in a table in the README. Recruiters love this.

---

## Level 4: The agent

**Read** `scraper/agent.py`.
- `@tool` turns a Python function into something the LLM can call. The **docstring
  is the description the model sees**, so write it carefully.
- `create_agent` runs the loop: model, then tool call, then result, then model, and so on.
- Notice that the tools return `"BLOCKED: ..."` as text instead of crashing.
  That lets the model react ("skip that, try another page").

**Run**
```powershell
python -m scraper agent https://quotes.toscrape.com/ "Find all quotes tagged 'love' on the first 3 pages" --max-pages 5
```

**Build**
- [ ] Add an `extract_data(url, schema_name)` tool that calls `extract.py`, so the agent
      returns validated objects.
- [ ] Print each tool call as it happens. Look up `agent.stream(...)` in the LangChain docs.
- [ ] Add LangSmith tracing (free tier) and screenshot a trace for your README.

---

## Level 5: Blocked pages and CAPTCHAs (the right way)

**Read** `looks_blocked` and `_handle_block` in `fetcher.py`.

The design rule is: **a CAPTCHA means the site said no to automation, so we stop.**
The options are to skip the page (default) or to pause for a human (`--pause-on-block`).

**Build**
- [ ] Write a block report: collect every blocked URL and save it to `blocked.json`
      at the end of a run.
- [ ] Add a check: if 3+ pages on one host are blocked, stop crawling that host entirely.
- [ ] Research whether the site has an official API, and write a `sources/` adapter for it.

---

## Level 6: Portfolio polish

- [ ] Add GitHub Actions to run `pytest` on every push (`.github/workflows/test.yml`).
- [ ] Add JavaScript rendering with Playwright for sites that need it. Keep it behind
      the same `PoliteFetcher` rules.
- [ ] Record a short GIF of the agent running and put it at the top of the README.
- [ ] Write a "Design decisions" section: why polite crawling, why Pydantic, why a page budget.

## Docs worth bookmarking

- LangChain agents: https://docs.langchain.com/oss/python/langchain/agents
- Structured output: https://docs.langchain.com/oss/python/langchain/structured-output
- Pydantic: https://docs.pydantic.dev
- robots.txt spec: https://www.rfc-editor.org/rfc/rfc9309

# Polite LLM Scraper

[![tests](https://github.com/renewed-git/python-starter/actions/workflows/tests.yml/badge.svg)](https://github.com/renewed-git/python-starter/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![LangChain](https://img.shields.io/badge/LangChain-1.x-green)

**Tell it what you want in plain English, and an AI agent browses the site, reads
the pages and hands back clean, structured data. It never ignores a site's rules.**

```powershell
python -m scraper agent https://quotes.toscrape.com/ "Find 5 quotes by Albert Einstein and their tags"
python -m scraper extract https://books.toscrape.com/ --schema books --out books.json
```

## What it does

| Mode | What happens |
|---|---|
| `agent` | A LangChain tool-calling agent gets a goal and a start URL. It decides which pages to read and which links to follow, within a hard page budget, then answers. |
| `extract` | One page in, validated JSON out. You describe the data as a Pydantic model and GPT fills it in, so no fragile CSS selectors are needed. |

## How it works

```
 your goal
     |
     v
+-----------+   tool calls   +-------------------+   HTTP   +---------+
| GPT agent | -------------> | read_page         | -------> | website |
| (LangChain| <------------- | list_links        | <------- |         |
|  create_  |   page text    | pages_visited     |          +---------+
|  agent)   |                +---------+---------+
+-----------+                          |
     |                       every request goes through
     v                                 v
  answer /                 +-------------------------+
  JSON                     | PoliteFetcher           |
                           | robots.txt, rate limit, |
                           | backoff, cache, page    |
                           | limit, CAPTCHA stop     |
                           +-------------------------+
```

The AI never touches the network directly. It can only call three tools, and
every tool goes through `PoliteFetcher`, so no decision the model makes can skip
the rate limit, `robots.txt` or the block detection.

## Design decisions

- **Safety lives in code, not in the prompt.** The prompt asks the agent to be
  careful, but the guarantees (page budget, robots.txt, delays) are enforced in
  Python, where the model can't talk its way around them.
- **Polite crawling.** Per-host delay with random jitter, `Crawl-delay` support,
  exponential backoff on 429/503 that honours `Retry-After`, a per-host page cap,
  and an honest User-Agent.
- **CAPTCHAs mean stop.** Challenge and bot-wall pages are detected and skipped,
  or paused for a human with `--pause-on-block`. They are never bypassed.
- **Errors become text for the model.** A blocked page returns `"BLOCKED: ..."` to
  the agent instead of crashing, so it can choose another route.
- **Pydantic for structure.** `with_structured_output` turns a schema into a JSON
  contract, and the output is validated before it reaches you.
- **Cheap by default.** HTML is stripped to visible text and truncated before
  it reaches the model, responses are cached on disk, and the default model is
  `gpt-4o-mini`.

## Tests

`pytest` runs 9 tests on every push (GitHub Actions, Python 3.11 and 3.12).
**No API key or network is needed:** the agent tests drive the real LangChain
agent loop with a scripted fake model, covering tool calls, blocked pages and the
page budget.

## Quick start

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env     # then add your OpenAI API key to .env
pytest -v
```

## Project layout

| File | Role |
|---|---|
| `scraper/fetcher.py` | Polite HTTP layer: robots.txt, rate limit, backoff, cache, page cap, block detection, logging |
| `scraper/html_utils.py` | HTML to clean text, link extraction |
| `scraper/extract.py` | Pydantic schemas + structured extraction |
| `scraper/agent.py` | LangChain agent and its three tools |
| `scraper/cli.py` | Command line interface |
| `tests/` | Offline tests for the fetcher and the agent loop |
| `HOW_IT_WORKS.md` | Plain-English walkthrough of every file |
| `LEARNING.md` | Roadmap of further features |

## How I built it

I built this with an AI pair-programmer and wrote these parts myself: the
**per-host page limit**, **request logging** and the **page-limit test**.
Next on the roadmap (`LEARNING.md`): token-based truncation, an
`extract_data` agent tool, and Playwright for JavaScript-heavy sites.

## Responsible use

Only scrape sites whose terms allow it. Good practice targets are
`books.toscrape.com`, `quotes.toscrape.com` and Wikipedia. Prefer an official API
whenever one exists.

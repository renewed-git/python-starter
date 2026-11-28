# Polite LLM Scraper

A LangChain + GPT web scraping agent. Describe what you want in plain English;
the agent decides which pages to read and returns structured data. All network
access goes through a deliberately well-behaved fetcher.

## Features

- **Agent mode**: a LangChain tool-calling agent explores a site toward a goal
  ("find 5 quotes by Einstein") under a hard page budget.
- **Extract mode**: page text in, validated Pydantic objects out. No CSS selectors needed.
- **Polite by design**: follows `robots.txt` (including `Crawl-delay`), adds a delay
  plus random jitter per host, backs off exponentially on 429/503, caches pages,
  and sends an honest User-Agent.
- **Stops at CAPTCHAs**: CAPTCHA and bot-wall pages are detected and skipped
  (or paused for manual review with `--pause-on-block`), never bypassed.

## Quick start

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # then put your OpenAI key in .env
pytest
python -m scraper extract https://books.toscrape.com/ --schema books
python -m scraper agent https://quotes.toscrape.com/ "Find 5 quotes by Albert Einstein and their tags"
```

## Layout

| File | Role |
|---|---|
| `scraper/fetcher.py` | Polite HTTP layer: robots.txt, rate limiting, backoff, cache, block detection |
| `scraper/html_utils.py` | HTML to clean text, link extraction |
| `scraper/extract.py` | Pydantic schemas + `with_structured_output` extraction |
| `scraper/agent.py` | LangChain agent with `read_page` / `list_links` tools |
| `scraper/cli.py` | Command line interface |
| `LEARNING.md` | Step-by-step guide to understanding and extending this project |

## Responsible use

Only scrape sites whose terms allow it. Good practice targets:
`books.toscrape.com`, `quotes.toscrape.com`, Wikipedia, and Hacker News.
Prefer an official API whenever one exists.

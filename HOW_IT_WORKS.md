# How It Works (plain English)

## The 20-second pitch

> "It's an AI web scraper. You give it a goal in plain English, like 'find 5
> quotes by Einstein', and a GPT-powered LangChain agent decides which pages to
> read. Every request goes through a 'polite' fetcher I control in code, so the
> AI can't overload a site or ignore its rules, and it stops at CAPTCHAs instead
> of bypassing them. It can also turn any page into validated JSON using
> Pydantic. There are 9 automated tests, and they run on GitHub without an API key."

---

## What happens when you run a command

`python -m scraper agent https://quotes.toscrape.com/ "Find quotes by Einstein"`

1. **`__main__.py`** is what runs when you type `python -m scraper`. It just calls `main()` in `cli.py`.
2. **`cli.py`** reads your command, loads your API key from `.env`, creates one
   `PoliteFetcher`, and calls `run_goal(...)` in `agent.py`.
3. **`agent.py`** creates the agent: a GPT model plus 3 tools. It sends GPT the goal.
4. **GPT replies with a tool call**, such as "call `list_links` on the start page".
   LangChain runs that Python function and sends the result back to GPT.
5. **Each tool calls `fetcher.get(url)`**, which checks the cache, robots.txt and
   the page limit, waits its turn, downloads the page and checks for CAPTCHAs.
6. **`html_utils.py`** shrinks the page to plain text so GPT reads less (cheaper).
7. Steps 4–6 repeat until GPT has enough, then it writes a final answer, which gets printed.

That loop (*model thinks, then calls a tool, gets the result, and thinks again*) is
what "agent" means.

---

## File by file

### `fetcher.py`: the polite downloader (no AI)
The most important file. Every web request goes through `PoliteFetcher.get()`, in this order:

| Step | What it does | Why |
|---|---|---|
| Cache | If we've saved this page before, return it from `.cache/` | Don't bother the site twice; faster re-runs |
| robots.txt | Check the site's bot rules (`allowed()`) | Respect what the site owner said |
| Page limit *(I wrote this)* | Count pages per site; stop at 50 | A confused agent can't crawl forever |
| Wait | `_wait_turn()` sleeps 3–5 s since the last hit on that site | Don't overload the server |
| Download | `requests` gets the page; *logging (I wrote this)* prints the status | |
| Backoff | On 429 "too many requests", wait 5, 10, 20, 40 s | Slow down when the site asks |
| Block check | `looks_blocked()` looks for CAPTCHA words or a 403 | Stop instead of bypassing |
| Save | Write the page to the cache | |

Key words to know:
- **Status codes:** 200 OK, 403 forbidden, 404 not found, 429 slow down.
- **Jitter:** a random extra wait, so requests aren't on an exact beat.
- **`time.monotonic()`:** a stopwatch that can't jump, used for measuring waits.
- **SHA-256 hash:** turns a URL into a safe filename for the cache.

### `html_utils.py`: cleaning pages
- `html_to_text()` removes scripts, styles, menus and footers, then keeps the visible text, cut to 12,000 characters.
  *Why:* AI is charged per **token** (about ¾ of a word), and raw HTML is mostly junk tags.
- `extract_links()` lists the links on a page so the agent can choose where to go next.

### `extract.py`: page to JSON
- You describe the data you want as a **Pydantic model**, for example `Book(title, price, in_stock, rating)`.
- `llm.with_structured_output(BookList)` forces GPT to answer in exactly that shape,
  and Pydantic **validates** it. A missing field or wrong type is an error, not silent junk.
- *Why it's better than CSS selectors:* if the site's layout changes, selectors break.
  The AI just reads the text.

### `agent.py`: the AI agent
- `@tool` turns a normal Python function into something GPT can call. **The
  docstring is the description GPT sees**, which is how it knows what each tool does.
- The 3 tools are `read_page` (page text), `list_links` (links on a page) and `pages_visited` (the budget so far).
- `create_agent(model, tools, system_prompt)` is LangChain's built-in agent loop.
- Tools return `"BLOCKED: ..."` as **text** instead of crashing, so GPT can react ("skip it, try another page").
- `max_pages` is a hard budget enforced in Python, not just asked for in the prompt.

### `cli.py`: the command line
Uses `argparse` to give two commands, `extract` and `agent`, plus options like `--delay` and `--pause-on-block`.

### `tests/`: proof it works
- `test_fetcher.py` covers text cleaning, link finding, CAPTCHA detection, robots.txt and *my page-limit test*.
- `test_agent.py` runs the **real** LangChain agent loop with a **fake, scripted AI**,
  so it needs no API key, no internet and no cost. It checks that tool calls work, that blocked pages come back as
  text, and that the page budget stops the agent.
- `.github/workflows/tests.yml` runs all tests automatically on GitHub on every push (the green badge).

---

## Interview questions you might get

**"Why not just put 'be polite' in the prompt?"**
Because a model can ignore or misread a prompt. Rules that matter (delays, page
limits, robots.txt) are enforced in Python code the model can't change. The prompt is only guidance.

**"What happens when it hits a CAPTCHA?"**
`looks_blocked()` spots it, the fetcher raises `BlockedError`, the tool turns that
into a `"BLOCKED:"` message, and the agent moves on. A CAPTCHA means the site doesn't
want bots, so the scraper respects that.

**"How do you test something that calls GPT?"**
I swap the real model for a fake one that returns scripted replies. That tests
*my* code (the tools, the loop, the error handling) for free and identically every time.

**"How do you keep costs down?"**
Strip HTML to text, cap the length, cache pages, limit pages per run, and default to a small model (`gpt-4o-mini`).

**"What would you add next?"**
Count tokens instead of characters, add an `extract_data` tool so the agent returns
validated objects, and use Playwright for sites that need JavaScript.

**"Did you write all of it?"**
Be honest: *"I built it with an AI pair-programmer. I wrote the page limit,
logging and tests myself, and I can walk you through every file."*

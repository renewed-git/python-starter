"""Command line entry point.

Examples:
    python -m scraper extract https://books.toscrape.com/ --schema books
    python -m scraper agent https://quotes.toscrape.com/ "Find 5 quotes by Albert Einstein"
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

from .fetcher import BlockedError, PoliteFetcher
from .html_utils import html_to_text


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(prog="scraper", description="Polite LLM-powered web scraper")
    parser.add_argument("--delay", type=float, default=3.0, help="min seconds between requests per host")
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--pause-on-block", action="store_true",
                        help="pause for you to look at a CAPTCHA page manually instead of just skipping")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ext = sub.add_parser("extract", help="extract structured data from one page")
    p_ext.add_argument("url")
    p_ext.add_argument("--schema", default="books")
    p_ext.add_argument("--out", help="write JSON to this file")

    p_agent = sub.add_parser("agent", help="let the agent pursue a goal across pages")
    p_agent.add_argument("url")
    p_agent.add_argument("goal")
    p_agent.add_argument("--max-pages", type=int, default=10)

    args = parser.parse_args(argv)
    fetcher = PoliteFetcher(
        min_delay=args.delay,
        cache_dir=None if args.no_cache else Path(".cache"),
        pause_on_block=args.pause_on_block,
    )

    if args.cmd == "extract":
        from .extract import SCHEMAS, extract

        if args.schema not in SCHEMAS:
            print(f"Unknown schema. Choose from: {', '.join(SCHEMAS)}", file=sys.stderr)
            return 2
        try:
            page = fetcher.get(args.url)
        except BlockedError as e:
            print(e, file=sys.stderr)
            return 1
        data = extract(html_to_text(page.html), SCHEMAS[args.schema]).model_dump()
        text = json.dumps(data, indent=2, ensure_ascii=False)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(text)
        print(text)
        return 0

    from .agent import run_goal

    print(run_goal(args.goal, args.url, fetcher, args.max_pages))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Structured extraction: page text in, validated Pydantic objects out.

This replaces hand-written CSS selectors. You describe the data you want as a
Pydantic model and the LLM fills it in. `with_structured_output` makes the
model return JSON that is validated against the schema.
"""

from __future__ import annotations

import os

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field


def get_llm(temperature: float = 0) -> ChatOpenAI:
    return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=temperature)


# ---- Example schemas. Add your own! ----
class Book(BaseModel):
    title: str
    price: str = Field(description="Price including currency symbol")
    in_stock: bool
    rating: int | None = Field(default=None, description="Star rating 1-5 if shown")


class BookList(BaseModel):
    books: list[Book]


class Quote(BaseModel):
    text: str
    author: str
    tags: list[str] = []


class QuoteList(BaseModel):
    quotes: list[Quote]


SCHEMAS: dict[str, type[BaseModel]] = {
    "books": BookList,
    "quotes": QuoteList,
}


def extract(page_text: str, schema: type[BaseModel], instructions: str = "") -> BaseModel:
    llm = get_llm().with_structured_output(schema)
    prompt = (
        "Extract data from the web page text below. Only use information that "
        "is actually present; do not invent values.\n"
        f"{instructions}\n\n---PAGE---\n{page_text}"
    )
    return llm.invoke(prompt)

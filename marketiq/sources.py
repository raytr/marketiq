"""Fetch bounded search results, preserving the excerpts behind each citation."""

import asyncio
import re
from dataclasses import dataclass

import httpx
from pydantic import ValidationError

from .config import Settings
from .models import ResearchError, SearchHit, Source


@dataclass(frozen=True)
class Evidence:
    sources: list[Source]
    empty_searches: int


async def _search(client: httpx.AsyncClient, settings: Settings, query: str) -> list[SearchHit]:
    try:
        response = await client.post(
            "https://api.tavily.com/search",
            headers={"Authorization": f"Bearer {settings.tavily_api_key.get_secret_value()}"},
            json={
                "query": query,
                "search_depth": settings.search_depth,
                "max_results": settings.results_per_search,
                "include_published_date": True,
                "include_answer": False,
            },
        )
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError):
        return []

    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        return []
    hits = []
    for row in data["results"][: settings.results_per_search]:
        try:
            hit = SearchHit.model_validate(row)
        except ValidationError:
            continue
        if hit.url.username or hit.url.password:
            continue
        # A clipped number (e.g. 12 from 12.57%) would become a different data point.
        limit = settings.source_chars
        if len(hit.content) > limit:
            excerpt = hit.content[:limit]
            if not hit.content[limit].isspace():
                excerpt = re.sub(r"\S+$", "", excerpt)
            hit.content = excerpt.rstrip()
        if hit.content:
            hits.append(hit)
    return hits


async def collect_sources(
    client: httpx.AsyncClient, settings: Settings, queries: list[str]
) -> Evidence:
    batches = await asyncio.gather(*(_search(client, settings, query) for query in queries))
    unique: dict[str, Source] = {}
    for batch in batches:
        for hit in batch:
            url = str(hit.url).split("#", 1)[0]
            if url in unique:
                continue
            unique[url] = Source(
                id=len(unique) + 1,
                url=url,
                title=hit.title[:240],
                excerpt=hit.content,
                published=hit.published_date[:64] if hit.published_date else None,
            )
    if not unique:
        raise ResearchError(
            "No usable sources were found. Check Tavily access or refine the ticker and period."
        )
    return Evidence(list(unique.values()), sum(not batch for batch in batches))

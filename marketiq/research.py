"""Run the planner, web searches, analyst and optional delivery in that order."""

import json
from collections.abc import AsyncIterator
from dataclasses import asdict
from datetime import datetime, timezone
from typing import TypeVar

import httpx
from openai import AsyncOpenAI, OpenAIError
from pydantic import BaseModel, ValidationError

from .config import Settings
from .delivery import send_email
from .models import EquityReport, ResearchError, SearchPlan
from .prompts import ANALYST, PLANNER
from .report import render_report
from .sources import collect_sources

Output = TypeVar("Output", bound=BaseModel)


def _queries(plan: SearchPlan, count: int) -> list[str]:
    if plan.status == "ambiguous":
        raise ResearchError("Specify the company, ticker and exchange to identify the listing.")
    if plan.status == "out_of_scope":
        raise ResearchError("Ask about a listed stock, equity fund, index or stock market sector.")

    queries = [" ".join(q.split()) for q in plan.queries]
    if (
        len(queries) != count
        or len({q.casefold() for q in queries}) != count
        or any(not q or len(q) > 300 for q in queries)
    ):
        raise ResearchError("The search plan was incomplete. Try a narrower research question.")
    return queries


class ResearchManager:
    def __init__(self, settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.transport = transport

    async def _generate(
        self, model: AsyncOpenAI, instructions: str, data: dict, schema: type[Output]
    ) -> Output:
        try:
            response = await model.responses.parse(
                model=self.settings.openai_model,
                instructions=instructions,
                input=json.dumps(data),
                text_format=schema,
                store=False,
            )
        except (OpenAIError, ValidationError, ValueError) as exc:
            raise ResearchError(
                "OpenAI could not complete the analysis. Check the model, API access and quota."
            ) from exc
        if response.status != "completed" or response.output_parsed is None:
            raise ResearchError("The model returned an incomplete response. Refine the question.")
        return response.output_parsed

    async def run(self, question: str) -> AsyncIterator[tuple[str, str]]:
        """Stream progress separately from the report so delivery cannot hide analysis."""
        question = (question or "").strip()
        if not question:
            raise ResearchError("Enter an equity research question to begin.")
        settings = self.settings
        if len(question) > settings.max_question_chars:
            raise ResearchError(f"Limit the question to {settings.max_question_chars} characters.")
        if settings.missing_keys:
            raise ResearchError("Configure " + " and ".join(settings.missing_keys) + " first.")

        as_of = datetime.now(timezone.utc).date()
        request = {"question": question, "research_date_utc": as_of.isoformat()}
        async with httpx.AsyncClient(
            timeout=settings.request_timeout_seconds, transport=self.transport
        ) as client:
            model = AsyncOpenAI(
                base_url="https://api.openai.com/v1",
                api_key=settings.openai_api_key.get_secret_value(),
                http_client=client,
                timeout=settings.request_timeout_seconds,
                max_retries=1,
            )
            yield "Planning the research…", ""
            plan = await self._generate(
                model, PLANNER.format(count=settings.search_count), request, SearchPlan
            )
            queries = _queries(plan, settings.search_count)
            yield f"Running {len(queries)} searches in parallel…", ""
            evidence = await collect_sources(client, settings, queries)

            yield f"Analyzing {len(evidence.sources)} distinct sources…", ""
            report = await self._generate(
                model, ANALYST, {**request, "evidence": asdict(evidence)}, EquityReport
            )
            markdown = render_report(report, evidence, as_of)
            if settings.email_enabled:
                yield "Report ready. Requesting email delivery…", markdown
            delivery = await send_email(client, settings, markdown)
            yield f"Report ready. {delivery}", markdown

"""Structured model responses and retrieved evidence."""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class SearchPlan(BaseModel):
    status: Literal["ready", "ambiguous", "out_of_scope"]
    queries: list[str]


@dataclass(frozen=True)
class Source:
    id: int
    url: str
    title: str
    excerpt: str
    published: str | None


class SearchHit(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    url: HttpUrl
    title: str
    content: str = Field(min_length=1)
    published_date: str | None = None


class Finding(BaseModel):
    text: str
    source_ids: list[int]


class Observation(BaseModel):
    period: str
    value: str = Field(description="Exact signed number in the excerpt, without units or symbols")
    source_id: int


class Comparison(BaseModel):
    metric: str
    unit: str = Field(description="Same unit and scale for both values, e.g. USD million, %, or x")
    previous: Observation
    latest: Observation


class EquityReport(BaseModel):
    subject: str
    thesis: Finding
    market_context: Finding | None
    fundamentals: Finding | None
    relative_performance: Finding | None
    valuation: Finding | None
    comparisons: list[Comparison]
    catalysts: Finding | None
    risks: Finding | None
    bear_case: Finding | None
    base_case: Finding | None
    bull_case: Finding | None
    limitations: str
    follow_up_questions: list[str]


class ResearchError(Exception):
    """A safe, actionable message that can be displayed to the researcher."""

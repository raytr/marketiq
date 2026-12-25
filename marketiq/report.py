"""Render a Markdown report with only retrieved links and reproducible comparisons."""

import re
from datetime import date
from decimal import Decimal
from html import escape

from .models import Comparison, EquityReport, Finding, Observation, ResearchError, Source
from .sources import Evidence

# Skip dates, ratios, times and ambiguous space-grouped digits as complete tokens.
_NON_AMOUNTS = re.compile(
    r"\d+(?:\s*/\s*\d+)+"
    r"|\b\d{1,2}:\d{2}(?::\d{2})?\b"
    r"|\d+(?:[ \u00a0\u202f]\d{3})+(?!\d)(?:[.,]\d+)?"
)
_NUMBER = re.compile(
    r"(?<![\w.])(?<!\d,)(?P<amount>\d+(?:,\d{3})*(?:\.\d+)?)"
    r"(?P<scale>bn|mn|[kmbt])?(?=x\b|[^\w]|$)(?![.,-]\d)",
    re.IGNORECASE,
)
_SCALES = {
    "k": {"k", "thousand", "thousands"},
    "m": {"m", "mn", "million", "millions"},
    "b": {"b", "bn", "billion", "billions"},
    "t": {"t", "trillion", "trillions"},
}
_CURRENCY = re.compile(r"(?:\b[A-Z]{3}\b|[A-Z]{0,2}[$€£¥₹₫₩])\s*$")
_PERCENT_UNITS = {"%", "percent", "percentage", "pct", "pct."}
_MULTIPLE_UNITS = {"x", "×", "times", "multiple", "turns"}


def _plain(value: str) -> str:
    """Keep untrusted prose on one line and out of Markdown syntax."""
    line = " ".join(value.split())
    return re.sub(r"([\\`*_{}\[\]()#!|~$])", r"\\\1", escape(line, quote=False))


def _quoted_value(
    observation: Observation, unit: str, sources: dict[int, Source]
) -> Decimal | None:
    raw = observation.value.strip()
    if observation.source_id not in sources or not re.fullmatch(r"-?\d{1,16}(?:\.\d{1,10})?", raw):
        return None
    excerpt = sources[observation.source_id].excerpt.replace("−", "-").replace("–", "-")
    # Replacing substrings could turn part of a decimal or grouped value into a new number.
    excluded = [token.span() for token in _NON_AMOUNTS.finditer(excerpt)]
    units = set(re.findall(r"[a-z]+", unit.casefold()))
    value = Decimal(raw)
    for match in _NUMBER.finditer(excerpt):
        if any(start < match.end() and match.start() < end for start, end in excluded):
            continue
        scale = match["scale"]
        if scale and units.isdisjoint(_SCALES[scale[0].lower()]):
            continue
        if Decimal(match["amount"].replace(",", "")) != abs(value):
            continue
        prefix = _CURRENCY.sub("", excerpt[: match.start()]).rstrip()
        if prefix.endswith("(") or re.search(r"\d[eE]?[-+]$", prefix):
            # Parentheses can indicate accounting losses. Skip ambiguous signs and ranges.
            continue
        negative = prefix.endswith("-")
        if negative == (value < 0):
            return value
    return None


def _comparison_row(pair: Comparison, sources: dict[int, Source]) -> str | None:
    old = _quoted_value(pair.previous, pair.unit, sources)
    new = _quoted_value(pair.latest, pair.unit, sources)
    if old is None or new is None or not pair.metric.strip() or not pair.unit.strip():
        return None
    if not pair.previous.period.strip() or not pair.latest.period.strip():
        return None
    if pair.previous.period.strip().casefold() == pair.latest.period.strip().casefold():
        return None

    unit = _plain(pair.unit)
    delta = new - old
    if unit.casefold() in _PERCENT_UNITS:
        change = f"{delta:+,.2f} pp"
    elif unit.casefold() in _MULTIPLE_UNITS:
        change = f"{delta:+,.2f}x"
    elif old > 0:
        change = f"{delta / old:+,.2%}"
    else:
        change = f"{delta:+,.2f} {unit}"
    return (
        f"| {_plain(pair.metric)} ({unit}) "
        f"| {_plain(pair.previous.period)} · {old:,} [{pair.previous.source_id}] "
        f"| {_plain(pair.latest.period)} · {new:,} [{pair.latest.source_id}] | {change} |"
    )


def render_report(report: EquityReport, evidence: Evidence, as_of: date) -> str:
    sources = {source.id: source for source in evidence.sources}
    cited: set[int] = set()

    def finding_text(finding: Finding | None) -> str:
        if not finding:
            return "Insufficient evidence for this section."
        ids = sorted(set(finding.source_ids))
        if not ids or not set(ids).issubset(sources) or not finding.text.strip():
            return "Omitted because the supporting references could not be verified."
        cited.update(ids)
        return _plain(finding.text) + " " + " ".join(f"[{i}]" for i in ids)

    thesis = finding_text(report.thesis)
    if not cited or not report.subject.strip():
        raise ResearchError("The analysis lacked a supported thesis. Try a more specific question.")

    parts = [
        f"# {_plain(report.subject)}",
        f"Research date (UTC) · {as_of.isoformat()} · Web research, no live quotes",
        "## Investment thesis",
        thesis,
    ]
    if evidence.empty_searches:
        noun = "search" if evidence.empty_searches == 1 else "searches"
        parts.append(
            f"**Coverage warning** · {evidence.empty_searches} {noun} returned no usable sources."
        )

    for title, finding in [
        ("Market and industry context", report.market_context),
        ("Fundamentals and earnings quality", report.fundamentals),
        ("Performance versus benchmark", report.relative_performance),
        ("Valuation and peers", report.valuation),
    ]:
        parts.extend([f"## {title}", finding_text(finding)])

    parts.append("## Financial comparisons")
    rows = []
    for pair in report.comparisons:
        row = _comparison_row(pair, sources)
        if row:
            rows.append(row)
            cited.update([pair.previous.source_id, pair.latest.source_id])
    if rows:
        parts.append("| Metric | Earlier | Later | Change |\n|---|---|---|---|\n" + "\n".join(rows))
        parts.append(
            "Changes use the earlier value as the base. Percentage levels use percentage "
            "points (pp). Multiples and nonpositive bases use absolute differences."
        )
    if not rows or len(rows) < len(report.comparisons):
        parts.append("Missing or unconfirmed comparison pairs were omitted.")

    for title, finding in [
        ("Catalysts to watch", report.catalysts),
        ("Risks and thesis invalidation", report.risks),
        ("Bear case", report.bear_case),
        ("Base case", report.base_case),
        ("Bull case", report.bull_case),
    ]:
        parts.extend([f"## {title}", finding_text(finding)])

    parts.extend(["## Evidence gaps", _plain(report.limitations) or "Verify source coverage."])
    questions = [_plain(q) for q in report.follow_up_questions if q.strip()]
    if questions:
        parts.extend(["## Further research", "\n".join(f"- {q}" for q in questions)])

    parts.append("## Sources")
    for i in sorted(cited):
        source = sources[i]
        title = _plain(source.title) or f"Source {i}"
        published = f" · {_plain(source.published)}" if source.published else ""
        url = source.url.replace("(", "%28").replace(")", "%29")
        parts.append(f"[{i}] [{title}]({url}){published}")
    parts.append(
        "*For research only. Scenarios are conditional, not personalized investment advice. "
        "Check material figures against the original disclosures before acting.*"
    )
    return "\n\n".join(parts)

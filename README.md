---
title: MarketIQ - Equity Research
emoji: 📊
colorFrom: blue
colorTo: indigo
sdk: gradio
sdk_version: 6.34.0
python_version: "3.10"
app_file: app.py
pinned: false
---

<div align="center">

<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/images/home-light.png">
  <img src="docs/images/home-dark.png" alt="MarketIQ home page with a research question box and suggested ideas" width="900">
</picture>

# MarketIQ

**Ask a stock market question. Get a structured research report with sources you can open.**

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI and Gradio](https://img.shields.io/badge/FastAPI_%2B_Gradio-0F766E?logo=fastapi&logoColor=white)
![No frontend build](https://img.shields.io/badge/frontend_build-none-111827)

[Quick start](#quick-start) · [How it works](#how-it-works) · [Settings](#settings) · [API](#use-it-from-code) · [Deploy](#deploy-to-hugging-face-spaces) · [Limitations](#known-limitations)

</div>

---

MarketIQ plans the research, searches the web in parallel and writes an English report on a listed
company, a group of peers, an equity fund, a sector or an index. Try a question like:

> How sensitive are Vietnamese bank stocks to credit growth and loan losses over the next year?

The language model writes the analysis. Ordinary Python code decides which links appear, drops
sections that cite unknown sources and calculates every change in the comparison table.

![A MarketIQ report with a table of contents and numbered citations](docs/images/report.png)

<sub>Screenshots of reports show a fictional company with synthetic figures.</sub>

## Highlights

- **Sources you can open.** Numbered citations link to pages that the search returned. The model cannot add its own links.
- **Arithmetic done in code.** A comparison appears only when both numbers occur in the cited excerpts.
- **Both sides of the argument.** Reports cover the thesis, its strongest counterargument, risks, and bear, base and bull cases.
- **Gaps stay visible.** Unsupported sections say so, and searches that found nothing trigger a coverage warning.
- **Live progress.** The page streams each step, then shows the report without waiting for email delivery.
- **A workspace you can keep using.** Save reports in the browser, download Markdown, and switch between dark and light themes.

## Quick start

You need Python 3.10 or newer, an [OpenAI API key](https://platform.openai.com/api-keys) and a
[Tavily API key](https://app.tavily.com/).

```sh
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
test -f .env || cp env_example .env
```

Add both keys to `.env`:

```ini
OPENAI_API_KEY=your-openai-key
TAVILY_API_KEY=your-tavily-key
```

Start the app and open <http://127.0.0.1:7860>:

```sh
python app.py
```

The interface also starts without keys, so you can look around first. Restart after changing settings.

## Using the workspace

| To do this | Use |
| --- | --- |
| Start a report | Press Enter or select **Run research**. Shift + Enter adds a line. |
| Borrow a question | Pick a research idea. It fills in the form and does not start a paid request. |
| See other ideas | **Shuffle** |
| Narrow the analysis | **Research focus** and **Time horizon** |
| Check a claim | Select its numbered citation to open the source |
| Move around | **In this report** |
| Keep a copy | **Save report** stores it in this browser. **Download** exports Markdown. |

Saved reports belong to one browser profile and one address, including the port. Clearing site data
removes them. Avoid saving private material on a shared device. The chart on the home page is
decorative and does not show quotes.

## How it works

```mermaid
flowchart TD
    Q["Your question<br/>+ focus and horizon"] --> P["Planner<br/>OpenAI"]
    P -->|unclear or unrelated| A["Asks you to clarify<br/>and stops"]
    P -->|ready| S["5 to 10 parallel searches<br/>Tavily"]
    S -->|no usable source| N["Stops with a message"]
    S --> E["Evidence<br/>unique, numbered excerpts"]
    E --> M["Analyst<br/>OpenAI, structured output"]
    M --> C{"Checks in Python"}
    C -->|thesis cites no valid source| X["Report blocked"]
    C -->|passed| R["Report on screen"]
    R -.->|if enabled| D["Email through Resend"]
```

1. **Plan.** The planner identifies the instrument, exchange and period, then writes a set of
   distinct queries. It favors company filings, regulators, exchanges and central banks.
2. **Search.** Queries run at the same time. Duplicate URLs are removed and long excerpts are cut
   between words, so a figure such as `12.57%` never becomes `12`.
3. **Analyze.** The analyst sees only the numbered excerpts. The question and the web text are
   passed as untrusted data, separate from the instructions.
4. **Check and render.** Python validates source IDs, recalculates comparisons and escapes the
   model's text before it becomes Markdown.
5. **Deliver.** The report appears first. An email failure never hides it.

With the default settings, one report uses two OpenAI requests and six Tavily searches. A failed
OpenAI request is retried once. These calls may incur charges.

### What a report contains

| Section | What it covers |
| --- | --- |
| Investment thesis | The answer, what drives returns and the strongest counterargument |
| Market and industry context | Rates, currency, inflation, demand and regulation |
| Fundamentals and earnings quality | Growth, margins, cash flow, debt and one-off items |
| Performance versus benchmark | Returns over matched dates and currencies |
| Valuation and peers | Suitable multiples, peer spreads and priced-in assumptions |
| Financial comparisons | Changes calculated from quoted figures |
| Catalysts and risks | Dated events and evidence that would invalidate the thesis |
| Bear, base and bull cases | Conditional scenarios, each with a trigger |
| Evidence gaps and further research | Missing data and questions to ask next |
| Sources | Every cited page, with its publication date when available |

### How comparisons are calculated

![Comparison table with changes in percent, percentage points and turns](docs/images/comparisons.png)

| Type of figure | Earlier → later | Shown as |
| --- | --- | --- |
| Amount with a positive base | 1,000 → 1,240 USD million | `+24.00%` |
| Percentage level | 8.2% → 8.1% | `-0.10 pp` |
| Multiple | 13x → 15x | `+2.00x` |
| Zero or negative base | -10 → 2 USD million | `+12.00 USD million` |

A pair is left out when a number is missing from its excerpt, its sign is ambiguous, as in `($10)`,
or an attached scale such as `10.26B` conflicts with the stated unit.

> [!IMPORTANT]
> A matching number does not prove that its meaning, period, unit or accounting basis is right.
> Open the original filing, including its footnotes, before relying on a figure.

## Settings

Set these in `.env` or as environment variables. Environment variables take priority.

| Variable | Default | Purpose |
| --- | --- | --- |
| `OPENAI_API_KEY` | none | Required for research |
| `TAVILY_API_KEY` | none | Required for research |
| `OPENAI_MODEL` | `gpt-4o-mini` | A model that supports structured output through OpenAI Responses |
| `MAX_QUESTION_CHARS` | `2000` | Question length limit, 100 to 10,000 |
| `SEARCH_COUNT` | `6` | Searches per report, 5 to 10 |
| `SEARCH_DEPTH` | `advanced` | Tavily depth, `basic` or `advanced` |
| `RESULTS_PER_SEARCH` | `4` | Results kept per search, 1 to 5 |
| `SOURCE_CHARS` | `1600` | Characters kept per excerpt, 500 to 2,500 |
| `REQUEST_TIMEOUT_SECONDS` | `120` | HTTP timeout per operation, 5 to 300 |
| `EMAIL_ENABLED` | `false` | Email every completed report |
| `RESEND_API_KEY` | none | Required for email |
| `EMAIL_FROM`, `EMAIL_TO` | none | One verified sender and one recipient, as plain addresses |
| `GRADIO_SERVER_NAME` | `127.0.0.1` | Address the server listens on |
| `GRADIO_SERVER_PORT` | `7860` | Server port |

The app refuses to start if a value is out of range, and names the setting to fix.
[env_example](env_example) lists every variable without credentials.

## Use it from code

The page uses a public Gradio endpoint that you can call yourself. Each update contains a status
and the report, which stays empty until it is ready.

```python
from gradio_client import Client

client = Client("http://127.0.0.1:7860")
job = client.submit("What are the biggest risks to Tesla's margins?", api_name="/submit")

for status, report in job:
    print(status)

print(report)
```

<details>
<summary><b>The same call with curl</b></summary>

```sh
URL=http://127.0.0.1:7860/gradio_api/call/submit

EVENT_ID=$(curl -s -X POST "$URL" \
  -H 'Content-Type: application/json' \
  -d '{"data": ["What are the biggest risks to Tesla margins?"]}' \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["event_id"])')

curl -N "$URL/$EVENT_ID"
```

</details>

## Deploy to Hugging Face Spaces

The block at the top of this file is the Space configuration, so keep it in place.

1. Create a Gradio Space and push this project to it, without `.env`.
2. Add `OPENAI_API_KEY` and `TAVILY_API_KEY` as secrets in the Space settings.
3. Add the variable `GRADIO_SERVER_NAME=0.0.0.0`.
4. Restrict access to the Space.

> [!WARNING]
> MarketIQ has no login or usage limit. Anyone who can open a deployed copy can spend your API credit.

## Privacy and security

| Service | Receives |
| --- | --- |
| OpenAI | The question, research date and retrieved excerpts. Requests set `store=False`. |
| Tavily | The generated search queries |
| Resend, only if enabled | The report and both email addresses |

- Keys are masked in settings output and never sent to the page.
- Provider addresses are fixed in code, so a setting cannot redirect your credentials.
- Raw HTML and images are disabled in reports. Only `http` and `https` links open.
- `.env` is ignored by Git and blocked from the file server. Never commit it.

Do not put private financial information in a question.

## Known limitations

- **Mixed scales can produce a wrong change.** If one source says "$950 million" and another says
  "$1.2 billion", the table can compare 950 with 1.2. Check both units in the sources.
- **A citation shows where a claim points, not that the page supports it.** Python confirms that the
  source was retrieved. It does not compare the wording or check numbers in the prose.
- **One excerpt per page.** If two searches return the same URL, only the first excerpt is used.
- **One report at a time.** Other requests wait in a queue.
- **No recovery after a lost connection.** Run the question again if the page disconnects before the report appears.
- **No live prices.** The research date is in UTC and is not a quote time. Web excerpts can be
  incomplete, conflicting or out of date.

## Troubleshooting

| Message | What to do |
| --- | --- |
| Configure OPENAI_API_KEY and TAVILY_API_KEY first. | Add the missing keys to `.env` and restart. |
| Check these environment settings: … | Correct the named values using the [settings table](#settings). |
| Specify the company, ticker and exchange… | Name the listing, for example "FPT on HOSE". |
| OpenAI could not complete the analysis. | Check the model name, API access and quota. |
| No usable sources were found. | Check the Tavily key and quota, or broaden the question. |
| The analysis lacked a supported thesis. | Ask about a specific company, metric or period. |
| Email skipped. | Check `RESEND_API_KEY`, `EMAIL_FROM` and `EMAIL_TO`. |

If you used `python marketiq.py` in an older version, run `python app.py` instead.

## Project structure

```text
app.py                  Validates settings and starts Uvicorn
marketiq/
├── config.py           Settings and their limits
├── prompts.py          Planner and analyst instructions
├── models.py           Structured output schemas
├── research.py         The workflow, from question to delivery
├── sources.py          Tavily search and evidence collection
├── report.py           Citation checks, arithmetic and Markdown
├── delivery.py         Optional email through Resend
├── ui.py               FastAPI page and Gradio queue
└── web/                HTML, CSS, JavaScript, fonts and icons
tests/                  Offline tests with a mocked HTTP transport
docs/images/            Screenshots used in this file
```

## Development

```sh
python -m unittest discover -s tests -v
python -m pip install ruff
ruff check .
ruff format --check .
```

Tests use synthetic figures and make no external requests, so they need no keys and cost nothing.
They cover the workflow, search failures, citation checks, arithmetic, email receipts and the page
endpoint. The JavaScript has no automated tests yet. Edit the files in `marketiq/web` directly;
there is no build step.

## Credits

- Fonts: [DM Sans](https://fontsource.org/fonts/dm-sans) and [Manrope](https://fontsource.org/fonts/manrope),
  distributed by Fontsource under the SIL Open Font License.
- Company marks: [Simple Icons](https://simpleicons.org/) 16.41.0, with a separate four-square
  Microsoft mark. All trademarks belong to their owners.
- Report reader: [markdown-it](https://github.com/markdown-it/markdown-it) 15.2.1.

License files are included next to these assets.

---

<div align="center">
<sub>MarketIQ provides general research, not personalized investment advice. Check material figures against original disclosures before acting.</sub>
</div>

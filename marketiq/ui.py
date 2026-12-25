"""Serve the research workspace with the existing Gradio queue and streaming API."""

import logging
from collections.abc import AsyncIterator
from pathlib import Path

import gradio as gr
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from .config import ENV_FILE, Settings
from .models import ResearchError
from .research import ResearchManager

WEB = Path(__file__).parent / "web"


async def run_research(manager: ResearchManager, question: str) -> AsyncIterator[tuple[str, str]]:
    report = ""
    try:
        async for status, report in manager.run(question):
            yield status, report
    except ResearchError as exc:
        yield str(exc), report
    except Exception as exc:
        logging.getLogger(__name__).error("Research failed (%s)", type(exc).__name__)
        message = (
            "Email delivery could not be confirmed."
            if report
            else "Research could not be completed. Please try again."
        )
        yield message, report


def build_ui(settings: Settings) -> gr.Blocks:
    manager = ResearchManager(settings)

    async def submit(question: str):
        async for update in run_research(manager, question):
            yield update

    with gr.Blocks(title="MarketIQ | Equity Research", analytics_enabled=False) as app:
        question = gr.Textbox(label="Research question")
        status = gr.Markdown()
        report = gr.Markdown(sanitize_html=True)
        question.submit(fn=submit, inputs=question, outputs=[status, report], api_name="submit")
    return app


def create_app(settings: Settings) -> FastAPI:
    """Serve the custom page first and delegate all Gradio API routes to Blocks."""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    # Gradio 4 exposes /call directly. Later versions namespace the same endpoint.
    prefix = getattr(gr.routes, "API_PREFIX", "").strip("/")
    endpoint = f"{prefix}/call/submit" if prefix else "call/submit"
    page = (
        (WEB / "index.html")
        .read_text(encoding="utf-8")
        .replace("{{endpoint}}", endpoint)
        .replace("{{question_limit}}", str(settings.max_question_chars))
        .replace("{{email_notice}}", "" if settings.email_enabled else "hidden")
    )

    @app.get("/", response_class=HTMLResponse)
    def home() -> str:
        return page

    app.mount("/workspace", StaticFiles(directory=WEB / "assets"), name="workspace")
    return gr.mount_gradio_app(
        app, build_ui(settings).queue(), path="/", blocked_paths=[str(ENV_FILE)], show_error=False
    )

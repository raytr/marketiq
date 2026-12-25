"""Send the same report shown in the UI, with no model-controlled delivery fields."""

import re

import httpx
from markdown_it import MarkdownIt

from .config import Settings

_ADDRESS = re.compile(r"[^@\s<>,;]+@[^@\s<>,;.]+(?:\.[^@\s<>,;.]+)+")
_REPORT_MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable("table")


async def send_email(client: httpx.AsyncClient, settings: Settings, report: str) -> str:
    if not settings.email_enabled:
        return "Email delivery is off."
    addresses = [settings.email_from, settings.email_to]
    if not settings.resend_api_key.get_secret_value().strip() or not all(
        _ADDRESS.fullmatch(address) for address in addresses
    ):
        return "Email skipped. Check RESEND_API_KEY, EMAIL_FROM and EMAIL_TO."

    body = _REPORT_MARKDOWN.render(report)
    try:
        response = await client.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.resend_api_key.get_secret_value()}"},
            json={
                "from": settings.email_from,
                "to": [settings.email_to],
                "subject": "MarketIQ equity research",
                "text": report,
                "html": f'<main style="max-width:680px;font:16px/1.6 sans-serif">{body}</main>',
            },
        )
        response.raise_for_status()
        receipt = response.json()
        if isinstance(receipt, dict) and receipt.get("id"):
            return "Resend accepted the email for delivery."
    except (httpx.HTTPError, ValueError):
        pass
    return "Email delivery could not be confirmed. Your report is available here."

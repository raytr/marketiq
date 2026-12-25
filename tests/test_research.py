"""Exercise the real OpenAI parser and the entire workflow with an offline HTTP transport."""

import asyncio
import json
import os
import unittest
from unittest.mock import patch

import httpx

from marketiq.config import Settings
from marketiq.research import ResearchManager
from marketiq.ui import run_research


def model_response(payload: dict) -> httpx.Response:
    message = {
        "id": "msg_test",
        "type": "message",
        "status": "completed",
        "role": "assistant",
        "content": [{"type": "output_text", "annotations": [], "text": json.dumps(payload)}],
    }
    return httpx.Response(
        200,
        json={
            "id": "resp_test",
            "object": "response",
            "status": "completed",
            "model": "test-model",
            "created_at": 1,
            "output": [message],
            "tools": [],
            "tool_choice": "auto",
            "parallel_tool_calls": False,
        },
    )


def sample_report() -> dict:
    finding = {"text": "Operating margins grew.", "source_ids": [1]}
    return {
        "subject": "Example Corp (TEST)",
        "thesis": finding,
        "market_context": None,
        "fundamentals": finding,
        "relative_performance": None,
        "valuation": None,
        "comparisons": [
            {
                "metric": "Operating margin",
                "unit": "%",
                "previous": {"period": "FY1", "value": "10", "source_id": 1},
                "latest": {"period": "FY2", "value": "12.5", "source_id": 1},
            }
        ],
        "catalysts": None,
        "risks": None,
        "bear_case": None,
        "base_case": None,
        "bull_case": None,
        "limitations": "No peer data.",
        "follow_up_questions": ["Did cash flow improve?"],
    }


@patch.dict(os.environ, clear=True)
class WorkflowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.settings = Settings(
            _env_file=None,
            openai_api_key="llm",
            openai_model="test-model",
            tavily_api_key="search",
            resend_api_key="mail",
            email_enabled=True,
            email_from="sender@example.test",
            email_to="reader@example.test",
            search_count=5,
            search_depth="basic",
            results_per_search=3,
        )
        self.plan = {"status": "ready", "queries": [f"query {i}" for i in range(5)]}
        self.report = sample_report()
        self.models = []
        self.searches = []
        self.mail = []
        self.mail_receipt = httpx.Response(200, json={"id": "accepted"})
        self.hit = {
            "title": "Annual results",
            "url": "https://issuer.example/results#p1",
            "content": "Operating margin in FY1 was 10% and in FY2 was 12.5%.",
            "published_date": "2025-01-01",
        }

    async def handle(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        auth = request.headers["authorization"]
        if request.url.host == "api.openai.com":
            self.models.append((body, auth))
            return model_response(self.plan if len(self.models) == 1 else self.report)
        if request.url.host == "api.tavily.com":
            self.searches.append((body, auth))
            await asyncio.sleep(0)
            if body["query"] == "query 0":
                return httpx.Response(503)
            return httpx.Response(200, json={"results": [self.hit, {"url": "bad"}]})
        if request.url.host == "api.resend.com":
            self.mail.append((body, auth))
            return self.mail_receipt
        raise AssertionError("Unexpected request")

    async def collect(self, question="Analyze TEST", **overrides):
        manager = ResearchManager(
            self.settings.model_copy(update=overrides), transport=httpx.MockTransport(self.handle)
        )
        return [update async for update in run_research(manager, question)]

    async def test_partial_search_and_delivery(self):
        updates = await self.collect()
        status, markdown = updates[-1]
        self.assertIn("accepted", status)
        self.assertEqual(markdown, updates[-2][1])
        self.assertIn("Coverage warning", markdown)
        self.assertIn("Operating margins grew. [1]", markdown)
        self.assertIn("+2.50 pp", markdown)
        self.assertIn("Did cash flow improve?", markdown)
        self.assertNotIn("#p1", markdown)
        self.assertEqual(len(self.models), 2)
        self.assertEqual(len(self.searches), 5)
        for body, auth in self.models:
            self.assertEqual(auth, "Bearer llm")
            self.assertEqual(body["model"], "test-model")
            self.assertFalse(body["store"])
            self.assertTrue(body["text"]["format"]["strict"])
            self.assertNotIn("reader@example.test", body["input"])
        analyst = json.loads(self.models[1][0]["input"])
        self.assertEqual(len(analyst["evidence"]["sources"]), 1)
        self.assertIn("research_date_utc", analyst)
        for body, auth in self.searches:
            self.assertEqual(auth, "Bearer search")
            self.assertEqual(body["search_depth"], "basic")
            self.assertEqual(body["max_results"], 3)
        self.assertEqual(len(self.mail), 1)
        body, auth = self.mail[0]
        self.assertEqual(auth, "Bearer mail")
        self.assertEqual(body["from"], self.settings.email_from)
        self.assertEqual(body["to"], [self.settings.email_to])
        self.assertEqual(body["text"], markdown)
        self.assertIn("<table>", body["html"])

    async def test_invalid_links_leave_no_evidence(self):
        self.hit["url"] = "javascript:alert(1)"
        status, markdown = (await self.collect())[-1]
        self.assertIn("No usable sources", status)
        self.assertFalse(markdown)
        self.assertEqual(len(self.models), 1)
        self.assertFalse(self.mail)

    async def test_unknown_thesis_reference_blocks_delivery(self):
        self.report["thesis"]["source_ids"] = [999]
        status, markdown = (await self.collect())[-1]
        self.assertIn("supported thesis", status)
        self.assertFalse(markdown)
        self.assertFalse(self.mail)

    async def test_invalid_section_and_untrusted_prose(self):
        self.report["valuation"] = {"text": "Unverified valuation", "source_ids": [12]}
        self.report["subject"] = '<img src="bad"> [trap](https://malicious.example)'
        self.hit["title"] = "[Trap](javascript:alert(1))"
        _, markdown = (await self.collect())[-1]
        self.assertNotIn("Unverified valuation", markdown)
        html = self.mail[0][0]["html"]
        self.assertNotIn("<img", html)
        self.assertNotIn('href="https://malicious.example', html)
        self.assertNotIn('href="javascript:', html)
        self.assertIn('href="https://issuer.example/results"', html)

    async def test_invalid_plan_is_bounded_before_search(self):
        self.plan["queries"] = ["duplicate"] * 5
        status, _ = (await self.collect())[-1]
        self.assertIn("plan was incomplete", status)
        self.assertFalse(self.searches)

    async def test_ambiguous_or_irrelevant_prompts_stop_before_search(self):
        for reason, expected in [("ambiguous", "exchange"), ("out_of_scope", "stock")]:
            self.models.clear()
            self.plan = {"status": reason, "queries": []}
            status, _ = (await self.collect())[-1]
            self.assertIn(expected, status)
            self.assertFalse(self.searches)

    async def test_optional_mail_skipped(self):
        status, markdown = (await self.collect(email_enabled=False))[-1]
        self.assertIn("delivery is off", status)
        self.assertTrue(markdown)
        self.models.clear()
        status, markdown = (await self.collect(email_to=""))[-1]
        self.assertIn("skipped", status)
        self.assertTrue(markdown)
        self.assertFalse(self.mail)

    async def test_unconfirmed_mail_does_not_hide_report_or_leak_errors(self):
        for receipt in [httpx.Response(403, text="private error"), httpx.Response(200, json={})]:
            self.models.clear()
            self.mail_receipt = receipt
            status, markdown = (await self.collect())[-1]
            self.assertIn("could not be confirmed", status)
            self.assertNotIn("private", status)
            self.assertIn("Investment thesis", markdown)

    async def test_blank_question_and_missing_keys_make_no_requests(self):
        status, _ = (await self.collect("   "))[-1]
        self.assertIn("Enter an equity", status)
        settings = Settings(_env_file=None)
        manager = ResearchManager(settings, transport=httpx.MockTransport(self.handle))
        status, _ = await anext(run_research(manager, "TEST"))
        self.assertIn("OPENAI_API_KEY", status)
        self.assertFalse(self.models)

    async def test_model_errors_do_not_reveal_secrets(self):
        def fail(request):
            return httpx.Response(401, json={"error": {"message": "private error"}})

        manager = ResearchManager(self.settings, transport=httpx.MockTransport(fail))
        updates = [item async for item in run_research(manager, "TEST")]
        self.assertIn("OpenAI", updates[-1][0])
        self.assertNotIn("private", str(updates))

    async def test_endpoint_override_cannot_redirect_credentials(self):
        os.environ["OPENAI_BASE_URL"] = "https://another-provider.example.test"
        status, report = (await self.collect())[-1]
        self.assertIn("accepted", status)
        self.assertTrue(report)
        self.assertEqual(len(self.models), 2)

    async def test_clip_does_not_create_false_numeric_matches(self):
        self.hit["content"] = "FY1: 10%. ".ljust(493) + "FY2: 12.57%"
        self.report["comparisons"][0]["latest"]["value"] = "12"
        _, markdown = (await self.collect(source_chars=500))[-1]
        self.assertIn("omitted", markdown)
        self.assertNotIn("+2.00 pp", markdown)
        evidence = json.loads(self.models[1][0]["input"])["evidence"]
        self.assertNotIn("12", evidence["sources"][0]["excerpt"])

    async def test_excessive_input_stops_before_api_calls(self):
        status, _ = (await self.collect("A" * 2001))[-1]
        self.assertIn("characters", status)
        self.assertFalse(self.models)

    async def test_malformed_email_addresses_are_skipped(self):
        for address in ["@", "x@y", "one@example.test\ttwo", "x@example.test,b@example.test"]:
            self.models.clear()
            status, markdown = (await self.collect(email_from=address))[-1]
            with self.subTest(address=address):
                self.assertIn("skipped", status)
                self.assertTrue(markdown)
        self.assertFalse(self.mail)

import json
import unittest
from types import SimpleNamespace as Obj
from unittest.mock import Mock, patch

import httpx
import openai

from engine import Engine, SYSTEM
from responses import (
    parse_output,
    TechnicalError,
    response_format,
    MAX_STEPS,
    api_error,
)

FINAL = dict(answer="Texte de test", status="answer", citations=["G1"])
SEARCH = {"tool": "search", "args": {"query": "alimentation"}}


def reply(raw, status="completed", refusal=False):
    return Obj(
        output_text=raw,
        status=status,
        output=[Obj(content=[Obj(type="refusal" if refusal else "output_text")])],
        usage=Obj(
            total_tokens=30,
            input_tokens=20,
            output_tokens=10,
            input_tokens_details=Obj(cached_tokens=4, cache_write_tokens=2),
        ),
    )


def http_error(cls, status, code="", message=""):
    req = httpx.Request("POST", "https://example.invalid")
    return cls(
        message, response=httpx.Response(status, request=req), body={"code": code}
    )


class TestEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = Engine(client=Mock())

    def setup_calls(self, *outputs):
        self.e.client = Mock()
        create = self.e.client.responses.create
        create.side_effect = list(outputs)
        return create

    def test_exact_fence(self):
        self.assertEqual(
            parse_output("  ```JSON\n" + json.dumps(FINAL) + "\n```  "), FINAL
        )

    def test_no_guessing(self):
        ok = json.dumps(FINAL)
        for raw in [
            ok + ok,
            ok + "...",
            "Préface " + ok,
            "[]",
            "null",
            "",
            '{"a":NaN}',
            '{"answer":"x",' + ok[1:],
            json.dumps(SEARCH),
            json.dumps(dict(FINAL, answer=2)),
            json.dumps(dict(FINAL, status="ok")),
            json.dumps(dict(FINAL, citations="G1")),
            json.dumps(dict(FINAL, citations=[1])),
            json.dumps(dict(FINAL, tool="search")),
            json.dumps(dict(FINAL, answer=" ")),
        ]:
            with self.subTest(raw=raw), self.assertRaises(TechnicalError):
                parse_output(raw)

    def test_tool_args(self):
        for tool, args in [
            ("unknown", {}),
            ("search", {"query": 7}),
            ("compare", {"ids": ["P1"], "nutrient": "sel"}),
            ("portion", {"id": "P1", "grams": True}),
            ("portion", {"id": "P1", "grams": -2}),
            ("filter", {"sort": "inconnu"}),
            ("filter", {"limit": 101}),
            ("alternatives", {}),
        ]:
            with self.subTest(tool=tool), self.assertRaises(TechnicalError):
                parse_output(json.dumps(dict(tool=tool, args=args)), True)

    def test_strict_contract(self):
        for agent in [False, True]:
            schema = response_format(agent)["schema"]
            self.assertNotIn("anyOf", schema)
            for obj in [schema, *schema.get("$defs", {}).values()]:
                self.assertEqual(set(obj["properties"]), set(obj["required"]))
                self.assertFalse(obj["additionalProperties"])

    def test_baseline_and_repair(self):
        ok = json.dumps(FINAL)
        create = self.setup_calls(reply(ok + ok), reply(ok))
        with patch.object(self.e, "search", side_effect=AssertionError):
            r = self.e.ask("Test", 0)
        self.assertEqual(r["tokens"], 60)
        self.assertEqual([x["outcome"] for x in r["attempts"]], ["parsing", "ok"])
        self.assertGreaterEqual(r["latency"], sum(x["latency"] for x in r["attempts"]))
        self.assertAlmostEqual(
            r["estimated_usd"], 2 * (14 * 0.10 + 4 * 0.01 + 2 * 0.125 + 10 * 0.50) / 1e6
        )
        kwargs = create.call_args_list[0].kwargs
        self.assertEqual(
            kwargs["input"],
            [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": "Test"},
            ],
        )
        self.assertEqual(kwargs["model"], "gpt-6-luna")
        self.assertFalse(kwargs["store"])

    def test_rag(self):
        create = self.setup_calls(reply(json.dumps(FINAL)))
        with patch.object(self.e, "search", return_value=[self.e.docmap["G1"]]):
            r = self.e.ask("Test", 1)
        self.assertEqual(r["retrieved"], ["G1"])
        self.assertEqual(create.call_args.kwargs["input"][0]["content"], SYSTEM)

    def test_agents_same_except_rerank(self):
        prompts = []
        for level in (2, 3):
            create = self.setup_calls(
                *[reply(json.dumps({"result": x})) for x in [SEARCH, FINAL]]
            )
            with patch.object(
                self.e, "search", return_value=[self.e.docmap["G1"]]
            ) as search:
                r = self.e.ask("Test", level)
            search.assert_called_once_with("alimentation", level == 3)
            self.assertEqual(r["tokens"], 60)
            self.assertEqual(r["trace"][0]["tool"], "search")
            prompts.append(create.call_args_list)
        self.assertEqual(*prompts)

    def test_never_invent_unknown(self):
        for responses, kind in [
            ([reply("{}"), reply("{}")], "schema"),
            ([reply("x"), reply("x")], "parsing"),
            ([reply("", refusal=True)], "refusal"),
            ([reply("", "incomplete")], "incomplete"),
            ([reply(json.dumps({"result": SEARCH}))] * MAX_STEPS, "step_limit"),
        ]:
            self.setup_calls(*responses)
            with (
                self.subTest(kind=kind),
                patch.object(self.e, "search", return_value=[]),
                self.assertRaises(TechnicalError) as err,
            ):
                self.e.ask("Test", 2)
            self.assertEqual(err.exception.kind, kind)
            self.assertEqual(err.exception.stats["tokens"], 30 * len(responses))
            self.assertNotIn("answer", err.exception.stats)

    def test_fallback_only_on_unsupported_format(self):
        error = http_error(
            openai.BadRequestError,
            400,
            message="json_schema not supported with this model",
        )
        create = self.setup_calls(error, reply(json.dumps(FINAL)))
        r = self.e.ask("Test", 2)
        self.assertEqual(
            [x["format"] for x in r["attempts"]], ["json_schema", "json_object"]
        )
        self.assertFalse(r["usage_complete"])
        self.setup_calls(
            http_error(
                openai.BadRequestError, 400, message="invalid schema: not supported"
            )
        )
        with self.assertRaisesRegex(TechnicalError, "bad_request"):
            self.e.ask("Test", 2)

    def test_api_errors(self):
        for exc, kind in [
            (http_error(openai.AuthenticationError, 401), "authentication"),
            (http_error(openai.RateLimitError, 429, "insufficient_quota"), "quota"),
            (
                http_error(openai.RateLimitError, 429, "rate_limit_exceeded"),
                "rate_limit",
            ),
            (
                openai.APIConnectionError(
                    request=httpx.Request("POST", "https://example.invalid")
                ),
                "network",
            ),
        ]:
            self.assertEqual(api_error(exc), kind)
            self.setup_calls(exc)
            with self.assertRaisesRegex(TechnicalError, kind):
                self.e.ask("Test", 0)

    def test_units_and_filter(self):
        p = self.e.products[0]
        liquid = next(x for x in self.e.products if x["base"] == "100ml")
        with self.assertRaises(ValueError):
            self.e.tool("portion", {"id": liquid["id"], "grams": 30})
        with self.assertRaises(ValueError):
            self.e.tool("compare", {"ids": [p["id"], liquid["id"]], "nutrient": "sel"})
        rows = self.e.tool(
            "filter", dict(categorie="breads", max_sucres=10, min_fibres=2, limit=3)
        )
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(x["sucres"] <= 10 and x["fibres"] >= 2 for x in rows))

    def test_strict_final_step(self):
        replies = [reply(json.dumps({"result": SEARCH})) for _ in range(MAX_STEPS - 1)]
        create = self.setup_calls(*replies, reply(json.dumps(FINAL)))
        with (
            patch.object(self.e, "mode", "strict"),
            patch.object(self.e, "search", return_value=[]),
        ):
            r = self.e.ask("Test", 3)
        self.assertEqual(len(r["trace"]), MAX_STEPS - 1)
        self.assertEqual(create.call_args.kwargs["text"]["format"]["name"], "answer")

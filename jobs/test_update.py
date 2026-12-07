import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

import httpx

from update import fetch, main, reconcile, request_completion, research_changes, search_venue


class CompletionTimeoutTests(unittest.TestCase):
    def setUp(self):
        self.stop_streams = threading.Event()
        self.requests = 0
        self.complete_second = False
        test = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers["Content-Length"])
                self.rfile.read(length)
                test.requests += 1
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                if test.complete_second and test.requests == 2:
                    content = json.dumps({"patches": [], "additions": [], "warnings": []})
                    self.wfile.write(json.dumps({"choices": [{"message": {"content": content}}]}).encode())
                    return
                try:
                    while not test.stop_streams.is_set():
                        self.wfile.write(b" ")
                        self.wfile.flush()
                        time.sleep(0.02)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass

            def log_message(self, format, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.settings = patch.multiple(
            "update", API_KEY="test-key", BASE_URL=f"http://127.0.0.1:{self.server.server_port}",
            OPENROUTER_ATTEMPT_TIMEOUT=0.15,
        )
        self.settings.start()

    def tearDown(self):
        self.settings.stop()
        self.stop_streams.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_keepalive_response_times_out_and_retries(self):
        self.complete_second = True
        self.assertEqual(
            request_completion("prompt", ("patches", "additions")),
            {"patches": [], "additions": [], "warnings": []},
        )
        self.assertEqual(self.requests, 2)

    def test_two_keepalive_timeouts_fail_explicitly(self):
        with self.assertRaisesRegex(RuntimeError, r"after two attempts:.*timed out.*retry:.*timed out"):
            request_completion("prompt", ("patches", "additions"))
        self.assertEqual(self.requests, 2)


class CompletionResponseTests(unittest.TestCase):
    def test_opt_in_prompt_log_preserves_messages_without_raw_workflow_commands(self):
        system = "Test system instructions"
        prompt = "Ελληνικά\n::warning::external text\n##[warning]more text\n" + "x" * 2100
        valid = {"confirmed": [], "warnings": []}
        response = httpx.Response(200, request=httpx.Request("POST", "https://example.test"), json={
            "choices": [{"message": {"content": json.dumps(valid)}}],
        })
        with (
            patch.multiple("update", API_KEY="test-key", SYSTEM_PROMPT=system),
            patch("update.post_completion", new_callable=AsyncMock) as post,
        ):
            post.side_effect = [response, httpx.ReadTimeout("timed out"), response]
            with patch("update.LOG_PROMPTS", False), self.assertNoLogs("update", level="INFO"):
                request_completion(prompt, ("confirmed",))
            with patch("update.LOG_PROMPTS", True), self.assertLogs("update", level="INFO") as logs:
                request_completion(prompt, ("confirmed",))

        messages = [record.getMessage() for record in logs.records]
        self.assertEqual(sum(message.startswith("OpenRouter prompt (") for message in messages), 1)
        self.assertIn("output=confirmed, warnings", messages[0])
        self.assertIn(f"OpenRouter system: {json.dumps(system)}", messages)
        chunks = [message.removeprefix("OpenRouter user: ") for message in messages
                  if message.startswith("OpenRouter user: ")]
        self.assertEqual("".join(map(json.loads, chunks)), prompt)
        self.assertTrue(all("::" not in chunk and "##[" not in chunk for chunk in chunks))
        self.assertNotIn("test-key", "\n".join(messages))

    def test_length_limited_response_is_retried_with_explicit_output_controls(self):
        valid = {"patches": [], "additions": [], "warnings": []}
        requests = []

        def complete(request):
            body = json.loads(request.content)
            requests.append(body)
            if len(requests) == 1:
                return httpx.Response(200, json={
                    "model": "liquid/lfm-3-1.7b:free",
                    "choices": [{"finish_reason": "length", "message": {"content": None}}],
                })
            return httpx.Response(200, json={
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(valid)}}],
            })

        client = httpx.AsyncClient(transport=httpx.MockTransport(complete))
        retry_client = httpx.AsyncClient(transport=httpx.MockTransport(complete))
        with patch.multiple("update", API_KEY="test-key", MODEL="openrouter/free"), patch(
            "update.httpx.AsyncClient", side_effect=[client, retry_client]
        ):
            self.assertEqual(request_completion("prompt", ("patches", "additions")), valid)

        self.assertEqual(len(requests), 2)
        for body in requests:
            self.assertEqual(body["model"], "openrouter/free")
            self.assertGreaterEqual(body["max_tokens"], 4096)
            self.assertEqual(body["reasoning"], {"enabled": False})

    def test_length_limit_then_timeout_reports_both_failures(self):
        request = httpx.Request("POST", "https://example.test")
        response = httpx.Response(200, request=request, json={
            "model": "liquid/lfm-3-1.7b:free",
            "choices": [{"finish_reason": "length", "message": {"content": ""}}],
        })
        with patch("update.API_KEY", "test-key"), patch("update.post_completion", new_callable=AsyncMock) as post:
            post.side_effect = [response, httpx.ReadTimeout("timed out")]
            with self.assertRaisesRegex(RuntimeError, r"finish_reason=length.*retry.*timed out"):
                request_completion("prompt", ("patches", "additions"))
            self.assertEqual(post.await_count, 2)

    def test_malformed_completion_is_retried(self):
        request = httpx.Request("POST", "https://example.test")
        valid = {"patches": [], "additions": [], "warnings": []}
        responses = [
            httpx.Response(200, request=request, json={"choices": []}),
            httpx.Response(200, request=request, json={"choices": [{"message": {"content": json.dumps(valid)}}]}),
        ]
        with patch("update.API_KEY", "test-key"), patch("update.post_completion", new_callable=AsyncMock) as post:
            post.side_effect = responses
            self.assertEqual(request_completion("prompt", ("patches", "additions")), valid)
            self.assertEqual(post.await_count, 2)

    def test_http_error_is_not_retried(self):
        response = httpx.Response(401, request=httpx.Request("POST", "https://example.test"))
        with patch("update.API_KEY", "test-key"), patch("update.post_completion", new_callable=AsyncMock) as post:
            post.return_value = response
            with self.assertRaises(httpx.HTTPStatusError):
                request_completion("prompt", ("patches", "additions"))
            self.assertEqual(post.await_count, 1)


class GreeceSourceTests(unittest.TestCase):
    def test_bouzoukia_discovers_athens_and_thessaloniki_in_one_run(self):
        def social_search(query):
            city = query.split()[0]
            return [{"url": f"https://example.test/{city}", "text": f"{city} social listing"}], {"query": query}

        with TemporaryDirectory() as directory:
            root = Path(directory)
            feed, report = root / "venues.json", root / "report.json"
            empty = {"patches": [], "additions": [], "warnings": []}
            with (
                patch.multiple("update", VENUES=feed, REPORT=report, TAVILY_KEY="test-key", TODAY="2026-12-07"),
                patch("update.load_directory", side_effect=[[], []]),
                patch("update.fetch", return_value="Directory listings") as fetch_page,
                patch("update.search_social", side_effect=social_search) as search,
                patch("update.call_llm", return_value=empty) as propose,
                patch("builtins.print"),
            ):
                main()
            result = json.loads(report.read_text(encoding="utf-8"))

        queries = [call.args[0] for call in search.call_args_list]
        self.assertEqual([query.split()[0] for query in queries], ["Αθήνα", "Θεσσαλονίκη"])
        self.assertEqual([entry["query"] for entry in result["socialSearches"]], queries)
        source_text = propose.call_args.args[1]
        for city in ("Αθήνα", "Θεσσαλονίκη"):
            self.assertIn(f"{city} social listing", source_text)
        fetch_page.assert_any_call("https://kleisetrapezi.gr/en/poli/thessaloniki/bouzoukia/")

    def test_public_social_results_reach_proposal_before_any_venue_checks(self):
        facebook_url = "https://m.facebook.com/venue/posts/123"
        snippet = "Test Hall announces a live show."
        with TemporaryDirectory() as directory:
            root = Path(directory)
            venues, tavernas, report = (root / name for name in (
                "venues.json", "greece-tavernas.json", "last-greece-tavernas-update.json"
            ))
            for feed in (venues, tavernas):
                feed.write_text('{"venues": []}', encoding="utf-8")
            empty = {"patches": [], "additions": [], "warnings": []}
            with (
                patch.multiple("update", ROOT=root, VENUES=venues, GREECE_TAVERNAS=tavernas, TAVILY_KEY="test-key"),
                patch("update.fetch", return_value="Directory text"),
                patch("update.requests.post") as post,
                patch("update.call_llm", return_value=empty) as propose,
                patch("builtins.print"),
            ):
                post.return_value.json.side_effect = [
                    {"results": [{"url": facebook_url, "content": snippet}]},
                    {"results": [{"url": "https://instagram.com.example.test/post", "content": snippet}]},
                ]
                main(greece_tavernas=True)
            payloads = [call.kwargs["json"] for call in post.call_args_list]
            self.assertEqual([body["include_domains"] for body in payloads], [["facebook.com"], ["instagram.com"]])
            self.assertTrue(all(body["search_depth"] == "basic" and not body["auto_parameters"] for body in payloads))
            source_text = propose.call_args.args[1]
            self.assertIn(f"SOURCE {facebook_url}\n{snippet}", source_text)
            self.assertNotIn("instagram.com.example.test", source_text)
            result = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(result["socialSearch"]["results"], {"facebook.com": [facebook_url], "instagram.com": []})
            self.assertEqual(result["research"], [])

    def test_fetch_keeps_venue_label_from_image_only_link(self):
        with patch("update.requests.get") as get:
            get.return_value.text = """
                <nav><a href="/"><img alt="Site logo">Home</a></nav>
                <article>
                    <a href="/venues/test-hall/"><img alt="Test Hall"><img alt="Test Hall"></a>
                    <p>Friday: Live band</p>
                </article>
                <a href="/unlabelled/"><img alt=""></a>
            """
            self.assertEqual(fetch("https://example.test"), "Home Test Hall Friday: Live band")

    def test_no_candidates_reports_that_independent_research_was_skipped(self):
        proposal = {"patches": [{"id": 2, "status": "Open"}], "additions": [], "warnings": []}
        with patch("update.search_venue") as search:
            result, checks = research_changes(
                [{"id": 2, "venue": "Test Hall", "status": "Open"}], proposal, "verify",
            )
        self.assertEqual(checks, [])
        self.assertIn("No actionable proposals; no independent venue checks were run.", result["warnings"])
        search.assert_not_called()


class GreeceTranslationTests(unittest.TestCase):
    def test_search_uses_greek_venue_and_neighborhood_when_available(self):
        with patch("update.TODAY", "2026-12-03"), patch("update.search_web") as search:
            search_venue("Spaggos", "Piraeus", {"search_name_el": "Σπάγγος", "search_location_el": "Μικρολίμανο"})
            query, excluded = search.call_args.args
            self.assertEqual(query, "Σπάγγος Μικρολίμανο ζωντανή μουσική πρόγραμμα εμφανίσεις 2026")
            self.assertEqual(excluded, ("outnow.gr", "kleisetrapezi.gr"))

    def test_only_confirmed_fresh_translations_are_published(self):
        existing = [{
            "id": 2, "venue": "Test Hall", "city": "Athens", "area": "Athens", "price": "€100",
            "translations": {"price": {"he": "100 אירו", "el": "100 ευρώ"}},
        }]
        proposal = {"patches": [{"id": 2, "area": "Piraeus", "price": "€120"}], "additions": [], "warnings": []}
        evidence = [
            {"host": host, "url": f"https://{host}/", "text": "Test Hall, Piraeus: €120 on 2026-12-19"}
            for host in ("venue.example", "guide.example")
        ]
        verdict = {
            "id": 0, "translations": {"area": {"he": "פיראוס", "el": "Πειραιάς"}, "price": {"he": "120 אירו"}},
            "citations": [{"source": i, "quote": item["text"]} for i, item in enumerate(evidence)],
        }
        with patch("update.search_venue", return_value=evidence), patch(
            "update.request_completion", return_value={"confirmed": [verdict], "warnings": []}
        ):
            result, _ = research_changes(existing, proposal, "verify")
        records, changed, _ = reconcile(existing, result, [])
        self.assertEqual(changed, [2])
        self.assertEqual(records[0]["price"], "€120")
        self.assertEqual(records[0]["translations"], {"area": {"he": "פיראוס", "el": "Πειραιάς"}})
        self.assertIn("incomplete Hebrew/Greek translations for price", result["warnings"][0])

import json
import unittest
from unittest.mock import patch

import requests
from click.testing import CliRunner

from ecrime import ecrime as client


class FakeResponse:
    status_code = 200
    ok = True
    reason = "OK"

    def __init__(self, body):
        self.body = body

    def json(self):
        return self.body


class EcrimeClientTests(unittest.TestCase):
    def setUp(self):
        self.api_key = patch.object(client, "API_KEY", "test-key")
        self.api_key.start()
        self.addCleanup(self.api_key.stop)

    def test_login_unpacks_api_result(self):
        with patch.object(client, "callAPI", return_value=(True, {"message": "OK"})):
            result = CliRunner().invoke(client.cli, ["login"])

        self.assertEqual(result.exit_code, 0)
        self.assertIn("[+] Login: OK", result.output)

    def test_failed_login_exits_nonzero(self):
        with patch.object(client, "callAPI", return_value=(False, {"message": "Unauthorized"})):
            result = CliRunner().invoke(client.cli, ["login"])

        self.assertEqual(result.exit_code, 1)
        self.assertIn("Error: Unauthorized", result.output)

    def test_failed_event_request_exits_nonzero(self):
        with patch.object(client, "callAPI", return_value=(False, {})):
            result = CliRunner().invoke(
                client.cli,
                ["events", "--updated-since", "2026-09-01T00:00:00Z"],
            )

        self.assertEqual(result.exit_code, 1)
        self.assertIn("Unable to list updated events", result.output)

    def test_incremental_events_pass_sync_parameters_and_emit_envelope(self):
        body = {
            "status": "200",
            "message": "OK",
            "results": 0,
            "sync": {"has_more": True, "next_cursor": "cursor-token"},
            "data": [],
        }
        with patch.object(client.requests, "get", return_value=FakeResponse(body)) as get:
            result = CliRunner().invoke(
                client.cli,
                [
                    "events",
                    "--updated-since",
                    "2026-09-01T00:00:00Z",
                    "--until",
                    "2026-09-24T12:34:56Z",
                    "--limit",
                    "200",
                    "--cursor",
                    "cursor-token",
                    "--outjson",
                ],
            )

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.output), body)
        self.assertEqual(get.call_args.args[0], f"{client.API_URL}/events/updated/")
        self.assertEqual(
            get.call_args.kwargs["params"],
            {
                "since": "2026-09-01T00:00:00Z",
                "until": "2026-09-24T12:34:56Z",
                "limit": 200,
                "cursor": "cursor-token",
            },
        )
        self.assertEqual(get.call_args.kwargs["timeout"], client.API_TIMEOUT)

    def test_event_filters_use_post_with_json_body(self):
        body = {"status": "200", "message": "OK", "data": []}
        with patch.object(client.requests, "post", return_value=FakeResponse(body)) as post:
            result = CliRunner().invoke(
                client.cli,
                ["events", "--sector", "Healthcare", "--country", "Canada", "--outjson"],
            )

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.output), [])
        self.assertEqual(post.call_args.kwargs["json"], {"sector": "Healthcare", "country": "Canada"})
        self.assertIn("/events/list/from/", post.call_args.args[0])

    def test_call_api_reports_request_errors_without_raising(self):
        with patch.object(client.requests, "get", side_effect=requests.Timeout("timed out")):
            success, response = client.callAPI("GET", f"{client.API_URL}/login/")

        self.assertFalse(success)
        self.assertEqual(response, {})

    def test_call_api_requires_a_json_object_with_success_status(self):
        with patch.object(client.requests, "get", return_value=FakeResponse(["unexpected"])):
            success, response = client.callAPI("GET", f"{client.API_URL}/login/")

        self.assertFalse(success)
        self.assertEqual(response, {})

    def test_search_terms_are_encoded_in_path_segments(self):
        body = {"status": "200", "message": "OK", "data": []}
        with patch.object(client.requests, "get", return_value=FakeResponse(body)) as get:
            result = CliRunner().invoke(client.cli, ["events", "--search", "alpha/beta", "--outjson"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("/events/search/alpha%2Fbeta/from/", get.call_args.args[0])

    def test_call_api_does_not_send_request_without_api_key(self):
        with patch.object(client, "API_KEY", None), patch.object(client.requests, "get") as get:
            success, response = client.callAPI("GET", f"{client.API_URL}/login/")

        self.assertFalse(success)
        self.assertEqual(response, {})
        get.assert_not_called()


if __name__ == "__main__":
    unittest.main()

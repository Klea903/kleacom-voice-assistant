"""
Tests for the tool server. Run with:   python -m unittest -v
They run on your own computer and cost no Vapi credits.
"""
import json
import unittest

import app as server


def call_tool(client, name, arguments, call_id="call_1"):
    """Send a request shaped like the ones Vapi sends."""
    body = {
        "message": {
            "type": "tool-calls",
            "toolCallList": [{"id": call_id, "name": name, "arguments": arguments}],
        }
    }
    response = client.post("/webhook", json=body)
    result = response.get_json()["results"][0]
    return result["toolCallId"], json.loads(result["result"])


class ToolTests(unittest.TestCase):
    def setUp(self):
        server.TICKETS.clear()
        self.client = server.app.test_client()

    def test_health_check(self):
        self.assertEqual(self.client.get("/").get_json()["status"], "ok")

    def test_outage_found(self):
        _, out = call_tool(self.client, "check_outage", {"area": "Tiranë"})
        self.assertTrue(out["outage"])  # accents and capitals are handled

    def test_english_spelling_and_country(self):
        for text in ["Tirana", "Tirana, Albania", "  TIRANA "]:
            _, out = call_tool(self.client, "check_outage", {"area": text})
            self.assertTrue(out["outage"], text)

    def test_no_outage(self):
        _, out = call_tool(self.client, "check_outage", {"area": "Durrës"})
        self.assertFalse(out["outage"])

    def test_unknown_area_is_not_invented(self):
        _, out = call_tool(self.client, "check_outage", {"area": "Mars"})
        self.assertFalse(out["outage"])
        self.assertIn("No outage information", out["message"])

    def test_missing_area(self):
        _, out = call_tool(self.client, "check_outage", {})
        self.assertIn("error", out)

    def test_ticket_created(self):
        args = {"name": "Ana", "phone": "0691234567", "issue_type": "wifi",
                "description": "Wi-Fi drops every evening"}
        _, out = call_tool(self.client, "create_ticket", args)
        self.assertEqual(out["ticket_id"], "KC-1001")
        self.assertEqual(len(self.client.get("/tickets").get_json()), 1)

    def test_ticket_numbers_increase(self):
        args = {"name": "Ana", "phone": "0691234567", "issue_type": "sim", "description": "x"}
        call_tool(self.client, "create_ticket", args)
        _, out = call_tool(self.client, "create_ticket", args)
        self.assertEqual(out["ticket_id"], "KC-1002")

    def test_ticket_missing_phone(self):
        args = {"name": "Ana", "issue_type": "wifi", "description": "slow"}
        _, out = call_tool(self.client, "create_ticket", args)
        self.assertIn("phone", out["error"])
        self.assertEqual(len(server.TICKETS), 0)  # nothing was created

    def test_phone_must_have_10_digits(self):
        args = {"name": "Ana", "phone": "069 396 25", "issue_type": "wifi",
                "description": "slow"}
        _, out = call_tool(self.client, "create_ticket", args)
        self.assertIn("10", out["error"])
        self.assertEqual(len(server.TICKETS), 0)

    def test_phone_with_spaces_is_accepted(self):
        args = {"name": "Ana", "phone": "069 396 2530", "issue_type": "wifi",
                "description": "slow"}
        _, out = call_tool(self.client, "create_ticket", args)
        self.assertEqual(out["ticket_id"], "KC-1001")
        self.assertEqual(server.TICKETS[0]["phone"], "0693962530")

    def test_unknown_tool(self):
        _, out = call_tool(self.client, "delete_everything", {})
        self.assertIn("Unknown tool", out["error"])

    def test_call_id_is_returned(self):
        call_id, _ = call_tool(self.client, "check_outage", {"area": "Durres"}, "abc-123")
        self.assertEqual(call_id, "abc-123")

    def test_arguments_as_json_text(self):
        body = {"message": {"type": "tool-calls", "toolCalls": [
            {"id": "x1", "function": {"name": "check_outage",
                                      "arguments": "{\"area\": \"Shkoder\"}"}}]}}
        result = self.client.post("/webhook", json=body).get_json()["results"][0]
        self.assertTrue(json.loads(result["result"])["outage"])

    def test_arguments_named_parameters(self):
        body = {"message": {"type": "tool-calls", "toolCallList": [
            {"id": "p1", "name": "check_outage", "parameters": {"area": "Tirana"}}]}}
        result = self.client.post("/webhook", json=body).get_json()["results"][0]
        self.assertTrue(json.loads(result["result"])["outage"])

    def test_arguments_inside_function(self):
        body = {"message": {"type": "tool-calls", "toolCallList": [
            {"id": "p2", "type": "function",
             "function": {"name": "check_outage", "parameters": {"area": "Tirana"}}}]}}
        result = self.client.post("/webhook", json=body).get_json()["results"][0]
        self.assertTrue(json.loads(result["result"])["outage"])

    def test_tool_with_tool_call_list_shape(self):
        body = {"message": {"type": "tool-calls", "toolWithToolCallList": [
            {"type": "function", "name": "check_outage",
             "toolCall": {"id": "w1", "parameters": {"area": "Tirana"}}}]}}
        result = self.client.post("/webhook", json=body).get_json()["results"][0]
        self.assertEqual(result["toolCallId"], "w1")
        self.assertTrue(json.loads(result["result"])["outage"])

    def test_other_events_are_ignored(self):
        body = {"message": {"type": "status-update"}}
        self.assertEqual(self.client.post("/webhook", json=body).get_json(),
                         {"received": True})


if __name__ == "__main__":
    unittest.main()
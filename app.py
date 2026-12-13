"""
KleaCom Support - tool server for a Vapi voice assistant.

What this file does, in simple words:
  1. The voice assistant (in Vapi) talks to the caller.
  2. When it needs real information (is there an outage? create a ticket?),
     Vapi sends a request to THIS server.
  3. This server does the work and sends back an answer.
  4. The assistant reads the answer and speaks it to the caller.

All data here is fake (no real customers) - it is a demo.
"""

import json
import unicodedata

from flask import Flask, jsonify, request

app = Flask(__name__)


# ---------------------------------------------------------------
# Fake "database" (in a real project this would be a CRM / API)
# ---------------------------------------------------------------
OUTAGES = {
    "tirane": {
        "outage": True,
        "message": "Internet outage in Tirane, caused by a fiber cut.",
        "estimated_fix": "today by 18:00",
    },
    "durres": {
        "outage": False,
        "message": "No known outage in Durres.",
        "estimated_fix": None,
    },
    "shkoder": {
        "outage": True,
        "message": "Mobile signal maintenance in Shkoder.",
        "estimated_fix": "tomorrow morning",
    },
}

# Callers say city names in different ways ("Tirana", "Tirane", "Tirana, Albania")
ALIASES = {
    "tirana": "tirane",
    "durres": "durres",
    "shkodra": "shkoder",
}

TICKETS = []  # tickets created while the server is running
ISSUE_TYPES = ["internet", "wifi", "mobile", "sim", "calling", "landline", "other"]


# ---------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------
def normalize(text):
    """'Tiranë ' -> 'tirane'. Callers say names in many ways."""
    text = unicodedata.normalize("NFKD", str(text or ""))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.strip().lower()


def clean_area(text):
    """'Tirana, Albania' -> 'tirane'. Keeps only the city and fixes spelling."""
    city = normalize(text).split(",")[0].strip()
    return ALIASES.get(city, city)


# ---------------------------------------------------------------
# The two tools the assistant can use
# ---------------------------------------------------------------
def check_outage(args):
    """Tool 1: is there a known outage in the caller's area?"""
    area = clean_area(args.get("area"))
    if not area:
        return {"error": "Missing 'area'. Ask the caller which city they are in."}

    info = OUTAGES.get(area)
    if info is None:
        # Unknown area: do NOT invent an answer.
        return {
            "outage": None,
            "known": False,
            "message": f"No outage information found for '{area}'. Do not say there is no outage.",
            "estimated_fix": None,
        }
    return info


def create_ticket(args):
    """Tool 2: create a support ticket and return its number."""
    required = ["name", "phone", "issue_type", "description"]
    missing = [f for f in required if not str(args.get(f, "")).strip()]
    if missing:
        return {"error": f"Missing fields: {', '.join(missing)}. Ask the caller for them."}

    # A phone number must have exactly 10 digits (spaces and dashes are ignored).
    digits = "".join(c for c in str(args["phone"]) if c.isdigit())
    if len(digits) != 10:
        return {
            "error": f"The phone number has {len(digits)} digits but needs 10. "
                     "Ask the caller to say the full number again, slowly."
        }

    issue_type = normalize(args["issue_type"])
    if issue_type not in ISSUE_TYPES:
        issue_type = "other"

    ticket = {
        "ticket_id": f"KC-{1001 + len(TICKETS)}",
        "name": str(args["name"]).strip(),
        "phone": digits,
        "issue_type": issue_type,
        "description": str(args["description"]).strip(),
        "status": "open",
    }
    TICKETS.append(ticket)
    return {
        "ticket_id": ticket["ticket_id"],
        "status": "open",
        "message": "Ticket created. A technician will call back within 24 hours.",
    }


# The "menu" of tools: tool name -> function
TOOLS = {
    "check_outage": check_outage,
    "create_ticket": create_ticket,
}


# ---------------------------------------------------------------
# The web address Vapi calls
# ---------------------------------------------------------------
def find_arguments(call):
    """Vapi may name the inputs 'arguments' or 'parameters', or nest them
    inside 'function'. Look in all the usual places."""
    function = call.get("function") or {}
    for source in (call, function):
        for key in ("arguments", "parameters", "args", "input"):
            value = source.get(key)
            if value:
                return value
    return {}


def read_tool_calls(message):
    """
    Pull the list of tool calls out of Vapi's request.
    Returns a list of (call_id, tool_name, arguments_dict).
    Vapi can send the calls in slightly different shapes, so we handle several.
    """
    calls = []

    for call in message.get("toolCallList", []) or []:
        function = call.get("function") or {}
        name = call.get("name") or function.get("name")
        calls.append((call.get("id"), name, find_arguments(call)))

    if not calls:  # alternative shape
        for call in message.get("toolCalls", []) or []:
            function = call.get("function") or {}
            calls.append((call.get("id"), function.get("name") or call.get("name"),
                          find_arguments(call)))

    if not calls:  # another alternative shape
        for item in message.get("toolWithToolCallList", []) or []:
            tool_call = item.get("toolCall") or {}
            function = item.get("function") or {}
            name = item.get("name") or function.get("name") or tool_call.get("name")
            arguments = find_arguments(tool_call) or find_arguments(item)
            calls.append((tool_call.get("id"), name, arguments))

    cleaned = []
    for call_id, name, arguments in calls:
        if isinstance(arguments, str):  # sometimes arguments arrive as JSON text
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError:
                arguments = {}
        cleaned.append((call_id, name, arguments or {}))
    return cleaned


@app.get("/")
def health():
    """Open this in the browser to check that the server is running."""
    return jsonify({"status": "ok", "tools": list(TOOLS)})


@app.get("/tickets")
def list_tickets():
    """Handy for demos: see the tickets the assistant created."""
    return jsonify(TICKETS)


@app.post("/webhook")
def webhook():
    body = request.get_json(silent=True) or {}
    message = body.get("message", {})
    print("Vapi sent an event of type:", message.get("type"))  # shows in your terminal

    # Vapi sends many event types; we only care about tool calls.
    if message.get("type") != "tool-calls":
        return jsonify({"received": True})

    results = []
    for call_id, name, arguments in read_tool_calls(message):
        tool = TOOLS.get(name)
        if tool is None:
            output = {"error": f"Unknown tool: {name}"}
        else:
            try:
                output = tool(arguments)
            except Exception as exc:  # never crash the call
                output = {"error": f"Tool failed: {exc}"}
        print("Tool call:", name, arguments, "->", output)  # shows in your terminal
        # Vapi expects the result as text, so we turn the dict into JSON text.
        results.append({"toolCallId": call_id, "result": json.dumps(output)})

    return jsonify({"results": results})


if __name__ == "__main__":
    app.run(port=3000, debug=False)
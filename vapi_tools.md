# Tool settings to enter in the Vapi dashboard

Create two custom (function) tools. Menu names can differ slightly in Vapi,
but the fields are the same. Server URL for both: https://<your-ngrok-url>/webhook

## Tool 1
Name: check_outage
Description: Checks whether there is a known outage in the caller's city. Use it after the caller tells you their city.
Parameters (JSON schema):
{
  "type": "object",
  "properties": {
    "area": { "type": "string", "description": "City name, e.g. Tirane, Durres, Shkoder" }
  },
  "required": ["area"]
}

## Tool 2
Name: create_ticket
Description: Creates a support ticket. Use only after you have the caller's name, phone number and a short description.
Parameters (JSON schema):
{
  "type": "object",
  "properties": {
    "name": { "type": "string", "description": "Caller's name" },
    "phone": { "type": "string", "description": "Caller's phone number" },
    "issue_type": { "type": "string", "enum": ["internet", "wifi", "mobile", "sim", "calling", "landline", "other"] },
    "description": { "type": "string", "description": "Short description of the problem" }
  },
  "required": ["name", "phone", "issue_type", "description"]
}

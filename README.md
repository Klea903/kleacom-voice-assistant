# Klea Com Support - AI Voice Assistant (demo)

A voice assistant for a fictional telecom company. It answers support calls
about internet, Wi-Fi, mobile and SIM problems, checks for outages, creates
support tickets and ends the call when it is done.

Built with **Vapi** (voice + LLM, GPT-4.1 Mini), **Python/Flask** (tool server)
and **JSON**. All data is fake. This is a learning project that shows how I
approach a voice assistant for a customer.

## What it does
1. Finds out the service and symptom, then asks the caller's city.
2. Checks for a known outage (tool `check_outage`).
3. If there is no outage, guides the caller through troubleshooting, one step at a time.
4. If the problem is not solved, creates a ticket (tool `create_ticket`):
   name, phone number in three short parts, then a confirmation.
5. Ends the call with `end_call`.

## Conversation flow
```
Service + symptom -> city -> check_outage
   |- outage?        -> explain + ETA -> offer ticket
   |- no data?       -> "I cannot confirm" -> troubleshoot
   |- no outage?     -> troubleshoot (one step at a time)
                          |- solved?     -> goodbye
                          |- not solved? -> name -> phone (3 parts) -> confirm
                                            -> create_ticket -> goodbye
Tool fails: say so honestly, keep troubleshooting (outage) or hand over (ticket)
```

## Files
| File | What it is |
|---|---|
| `system_prompt.md` | The assistant's instructions (pasted into Vapi) |
| `app.py` | Flask server with the two tools |
| `vapi_tools.md` | Settings used for the two tools in Vapi |
| `tests/test_tools.py` | 18 automatic tests for the tool server |
| `docs/` | Screenshots of calls, the ticket and the server log |

## Tools (integration)
Vapi calls `POST /webhook` for both tools.

`check_outage` - input `{"area": "Tirana"}` -
output `{"outage": true, "message": "...", "estimated_fix": "today by 18:00"}`.
For a city with no data it returns `{"outage": null, "known": false, ...}`, so the
assistant cannot claim there is no outage.

`create_ticket` - input `{"name", "phone", "issue_type", "description"}` -
output `{"ticket_id": "KC-1001", "status": "open", ...}`.
The server rejects phone numbers that do not have 10 digits, so a half-heard
number never becomes a ticket.

## Testing
I made several test calls in the Vapi web test, plus 18 automatic tests of the
tool server. Problems found and how I fixed them:

| # | Scenario | What happened | Fix |
|---|---|---|---|
| 1 | Caller says "Tirana" (my data had "Tirane") | The assistant said it had a problem checking the outage and asked for the city again | Matched city spellings and removed the country ("Tirana, Albania"); made the server read the tool inputs from several fields. I did not confirm which of the two was the cause |
| 2 | City with no data (Elbasan) | The assistant said "no outage reported", which was not true | Tool now returns `known: false`; prompt tells the assistant to say it cannot confirm. Retested with Korca: worked |
| 3 | Server unreachable (HTTP 502) | The assistant said it could not check and continued troubleshooting; it invented nothing | Prompt now says what to do when `check_outage` fails |
| 4 | Phone number said in several parts | The assistant interrupted ("please continue") and skipped the confirmation, even after I told it to wait | A "stay quiet" rule did not work, because the model replies after every pause. Redesigned the step: three short parts, a reply after each. Server also checks for 10 digits. Retested: worked |
| 5 | Caller asks for a faster callback | It did not promise anything | None needed |
| 6 | Outage in the caller's city (Tirana) | Explained the fibre cut and the ETA, then offered a ticket | None needed |

### Screenshots
Call transcripts from the Vapi web test:

![Call 1](docs/Call%20sc%201.png)
![Call 2](docs/Call%20sc%202.png)
![Call 3](docs/Call%20sc%203.png)
![Call 4](docs/call%20sc%204.png)
![Call 5](docs/Call%20sc%205.png)

The ticket the assistant created, and the server log showing the tool calls:

![Ticket created by the assistant](docs/ticket.png)
![Server log](docs/server-log.png)

## Not tested yet
- Handing over to a human (this demo ends the call; there is no real transfer).
- Off-topic questions, noisy audio, Albanian-speaking callers.
- The "wrong number of digits" error path was tested in unit tests, not on a call.

## Known limitations
- Fake data and tickets kept in memory (lost when the server restarts).
- No authentication on the webhook; the server was exposed only during tests.
- The assistant sometimes runs more than 3 troubleshooting steps, and sometimes
  groups the confirmed phone number as 3-3-3-1 instead of 3-3-4.
- Next steps: a real ticketing API, a webhook secret, a real call transfer,
  and call analytics.

## How to run
```bash
python -m venv .venv
source .venv/Scripts/activate      # Windows Git Bash (PowerShell: .venv\Scripts\activate)
pip install -r requirements.txt
python -m unittest                 # run the tests
python app.py                      # server on http://localhost:3000
```
Expose port 3000 (for example with the VS Code port forwarding, set to Public),
then point both Vapi tools to `https://<your-address>/webhook`.
Stop the forwarding when you are done.
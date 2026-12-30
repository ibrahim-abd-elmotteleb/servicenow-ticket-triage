# ServiceNow ticket triage

Reads each new ServiceNow incident, checks it against five knowledge base articles with Gemini, and
writes a decision back to the same ticket:

- **Respond:** an article solves the problem, so the ticket is resolved with the answer.
- **Ask:** the ticket is too vague, so the service asks the user for details.
- **Escalate:** the request needs a person.

[Watch the demo](https://drive.google.com/drive/folders/1DiJZmoPNCzCqLBVV-XG8ryvy4cmkIgzc?usp=sharing) ·
[What I learned](reflection.md)

![Terminal output: a printer ticket is answered and ServiceNow returns status 200](screenshots/respond.png)

More examples: [ask](screenshots/ask.png), [escalate](screenshots/escalate.png)

## How it works

```mermaid
flowchart LR
    A[New incident] -->|Business Rule| B[POST /webhook]
    B --> C[Gemini and the<br>knowledge base]
    C --> D[Decision checked<br>against a schema]
    D -->|REST Table API| E[Same incident updated]
```

- The webhook answers with `202` at once and does the slow work in the background.
- Gemini may only return `respond`, `ask` or `escalate`. Any other answer sends the ticket to a person.
- A repeated ticket is handled once. A ticket that fails can be sent again.
- A shared secret stops strangers from sending tickets to the public address.

## Set it up

You need Python 3.11 or newer, [ngrok](https://ngrok.com), a free
[Gemini API key](https://aistudio.google.com/apikey) and a free
[ServiceNow developer instance](https://developer.servicenow.com).

### 1. Install

```bash
git clone https://github.com/ibrahim-abd-elmotteleb/servicenow-ticket-triage.git
cd servicenow-ticket-triage
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
```

### 2. Add your settings

Copy `.env.example` to `.env` and fill it in. For `WEBHOOK_SECRET`, use any long random text.

### 3. Allow API logins in ServiceNow

New developer instances refuse basic API logins with a 401 error. To allow them, open
**User Administration > Users**, choose your user, and add the role `snc_basic_auth_api_access`.
Then check the login:

```bash
python check_servicenow.py
```

### 4. Start the service

```bash
uvicorn main:app --port 8080
```

In a second terminal, give it a public address:

```bash
ngrok http 8080
```

### 5. Connect ServiceNow

1. Go to **System Definition > Business Rules > New** and tick **Advanced**.
2. Set the table to `Incident [incident]`, **When** to `after`, and tick **Insert**.
3. Paste [`business_rule.js`](business_rule.js) into the **Advanced** tab.
4. Replace `YOUR_ENDPOINT` with your ngrok address and `YOUR_WEBHOOK_SECRET` with your secret.

Now create an incident such as "Printer not printing after office move". The decision should appear on
it within a few seconds.

## Test it

The tests use stand-ins for Gemini and ServiceNow, so they need no accounts or keys.

```bash
pip install -r requirements-dev.txt
pytest
```

## Files

| File | Contents |
| --- | --- |
| `main.py` | Webhook and the steps for each ticket |
| `gemini.py`, `prompts.py` | Gemini request, answer format and knowledge base |
| `servicenow.py` | Ticket updates |
| `config.py` | Settings from `.env` |
| `business_rule.js` | Script that runs inside ServiceNow |

## Limits

- The knowledge base is five short articles inside the prompt. A larger one would need search.
- Two of the example tickets also appear in the prompt as guidance, so they show the format rather
  than measure accuracy.
- The list of handled tickets is kept in memory, so it resets on restart.

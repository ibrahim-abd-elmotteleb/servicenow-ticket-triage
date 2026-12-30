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

1. A ServiceNow Business Rule fires whenever a new Incident is created and POSTs the
   ticket data to this service's `/webhook` endpoint.
2. FastAPI immediately accepts it (`202`) and processes the rest in the background.
3. The background task sends the ticket text plus the 5 knowledge-base articles to
   Gemini, asking for a JSON decision.
4. The service writes that decision back to the same incident via ServiceNow's REST
   Table API.

## Technologies

- Python 3.11+, FastAPI, Uvicorn
- Gemini API (`google-generativeai`)
- ServiceNow PDI (REST Table API, Basic Auth)
- ngrok (public tunnel to your local machine)

## Prerequisites

- Python 3.11+
- A free ServiceNow PDI (developer.servicenow.com)
- A free Gemini API key (aistudio.google.com)
- ngrok installed

## Setup

### 1. Clone this repository

```bash
git clone https://github.com/ibrahim-abd-elmotteleb/servicenow-ticket-triage.git
cd servicenow-ticket-triage
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Create your `.env` file

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Fill in the values:

```
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash
SERVICENOW_INSTANCE_URL=https://your-instance.service-now.com
SERVICENOW_USERNAME=admin
SERVICENOW_PASSWORD=your_admin_password
```

### 4. Grant your ServiceNow user API access

As of mid-2026, new ServiceNow PDIs block plain Basic Auth on the REST API by
default. Give your admin user the extra role:

1. In ServiceNow, go to **User Administration > Users** and open the `admin` user.
2. Open the **Roles** tab, click **Edit**, search for `snc_basic_auth_api_access`,
   add it, and save.

### 5. Start the FastAPI service

```bash
uvicorn main:app --port 8080 --reload
```

### 6. Expose it with ngrok

In a separate terminal:

```bash
ngrok http 8080
```

Copy the `https://....ngrok-free.dev` URL it gives you.

### 7. Create the ServiceNow Business Rule

1. In ServiceNow, go to **System Definition > Business Rules > New**.
2. Name: `Task0 - Send Incident to Agent`, Table: `Incident [incident]`, check
   **Advanced**.
3. **When to run** tab: When = `after`, check **Insert**.
4. **Advanced** tab: paste the script from `business_rule.js`, replacing
   `YOUR_ENDPOINT` with your ngrok URL (keep `/webhook` at the end).
5. Click **Submit**.

### 8. Test it

Create a new Incident in ServiceNow with a short description like "Printer not
printing after office move". Within a few seconds, refresh the ticket — you should
see a decision written back (Resolution notes, Comments, or Work notes, depending on
the decision).

## Notes

- Every time you restart ngrok, its URL changes — update the Business Rule script
  with the new URL each time.
- The Gemini prompt used by this service lives in `prompts.py`, committed exactly as
  sent to the API.
- `.env` is git-ignored; never commit real credentials. Use `.env.example` as the
  template.
- The list of handled tickets is kept in memory, so duplicate protection resets on restart.

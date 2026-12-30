"""Webhook service that triages new ServiceNow incidents with Gemini."""

import logging
import secrets
from contextlib import asynccontextmanager
from typing import Annotated

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from config import Settings
from gemini import ask_gemini
from servicenow import update_incident

logger = logging.getLogger("triage")
settings: Settings | None = None

# Tickets already accepted, so a repeated webhook is not handled twice.
# Kept in memory: it resets when the service restarts.
handled: set[str] = set()


class Ticket(BaseModel):
    incident_sys_id: str = Field(min_length=1, pattern=r"^[0-9a-zA-Z]+$")
    short_description: str | None = None
    description: str | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Stop at startup with a clear message if a setting is missing."""
    global settings
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    load_dotenv()
    settings = Settings.from_env()
    if not settings.webhook_secret:
        logger.warning("WEBHOOK_SECRET is not set, so anyone with the URL can send tickets.")
    yield


app = FastAPI(title="ServiceNow ticket triage", lifespan=lifespan)


def triage(ticket: Ticket) -> None:
    """Decide what to do with one ticket and write the decision back."""
    ticket_id = ticket.incident_sys_id
    try:
        decision = ask_gemini(settings, ticket.short_description or "", ticket.description or "")
        update_incident(settings, ticket_id, decision)
        logger.info("Ticket %s: %s", ticket_id, decision.decision)
    except Exception:
        handled.discard(ticket_id)  # so that ServiceNow can send it again
        logger.exception("Ticket %s failed", ticket_id)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/webhook", status_code=202)
async def receive_ticket(
    ticket: Ticket,
    background_tasks: BackgroundTasks,
    x_webhook_secret: Annotated[str, Header()] = "",
) -> dict[str, str]:
    expected = settings.webhook_secret
    if expected and not secrets.compare_digest(x_webhook_secret.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Wrong or missing X-Webhook-Secret header")
    if ticket.incident_sys_id in handled:
        return {"status": "already handled"}
    handled.add(ticket.incident_sys_id)
    background_tasks.add_task(triage, ticket)
    return {"status": "accepted"}

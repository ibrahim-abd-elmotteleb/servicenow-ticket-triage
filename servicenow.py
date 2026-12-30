"""Writes a decision back to a ServiceNow incident."""

import requests

from config import Settings
from gemini import Decision

RESOLVED = 6  # ServiceNow's number for the "Resolved" state
TIMEOUT_SECONDS = 30


def fields_for(decision: Decision) -> dict:
    """Translate a decision into ServiceNow incident fields."""
    if decision.decision == "respond":
        return {
            "state": RESOLVED,
            "close_code": "Solution provided",
            "close_notes": decision.message,
            "work_notes": decision.message,
        }
    if decision.decision == "ask":
        return {"comments": decision.message}  # the user can see comments
    return {"work_notes": f"Escalated: {decision.message}"}  # only staff see work notes


def update_incident(settings: Settings, incident_id: str, decision: Decision) -> None:
    response = requests.patch(
        f"{settings.servicenow_url}/api/now/table/incident/{incident_id}",
        auth=(settings.servicenow_username, settings.servicenow_password),
        json=fields_for(decision),
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()

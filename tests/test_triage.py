"""Tests with stand-ins for Gemini and ServiceNow, so no accounts or keys are needed."""

import pytest
import requests
from fastapi.testclient import TestClient

import gemini
import main
import servicenow
from config import Settings
from gemini import NEEDS_PERSON, Decision

TICKET = {"incident_sys_id": "abc123", "short_description": "Printer", "description": "Broken"}


@pytest.fixture
def updates(monkeypatch):
    """Start with working settings and record what would be sent to ServiceNow."""
    monkeypatch.setattr(main, "load_dotenv", lambda: None)
    for name in ("GEMINI_API_KEY", "SERVICENOW_USERNAME", "SERVICENOW_PASSWORD"):
        monkeypatch.setenv(name, "test")
    monkeypatch.setenv("SERVICENOW_INSTANCE_URL", "https://example.service-now.com/")
    monkeypatch.delenv("WEBHOOK_SECRET", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    main.handled.clear()

    sent = []

    def patch(url, **kwargs):
        sent.append((url, kwargs["json"]))
        response = requests.Response()
        response.status_code = 200
        return response

    monkeypatch.setattr(servicenow.requests, "patch", patch)
    return sent


def gemini_says(monkeypatch, decision, message="Hello"):
    answer = Decision(decision=decision, message=message)
    monkeypatch.setattr(main, "ask_gemini", lambda *args: answer)


@pytest.mark.parametrize(
    ("decision", "expected"),
    [
        (
            "respond",
            {
                "state": 6,
                "close_code": "Solution provided",
                "close_notes": "Hello",
                "work_notes": "Hello",
            },
        ),
        ("ask", {"comments": "Hello"}),
        ("escalate", {"work_notes": "Escalated: Hello"}),
    ],
)
def test_each_decision_updates_the_ticket(monkeypatch, updates, decision, expected):
    gemini_says(monkeypatch, decision)
    with TestClient(main.app) as client:
        assert client.post("/webhook", json=TICKET).status_code == 202
    url = "https://example.service-now.com/api/now/table/incident/abc123"
    assert updates == [(url, expected)]


def test_a_repeated_ticket_is_handled_once(monkeypatch, updates):
    gemini_says(monkeypatch, "ask")
    with TestClient(main.app) as client:
        client.post("/webhook", json=TICKET)
        assert client.post("/webhook", json=TICKET).json() == {"status": "already handled"}
    assert len(updates) == 1


def test_a_failed_ticket_can_be_sent_again(monkeypatch, updates):
    def fail(*args):
        raise ConnectionError("Gemini is down")

    with TestClient(main.app) as client:
        monkeypatch.setattr(main, "ask_gemini", fail)
        assert client.post("/webhook", json=TICKET).status_code == 202
        assert updates == []
        gemini_says(monkeypatch, "ask")
        client.post("/webhook", json=TICKET)
    assert len(updates) == 1


@pytest.mark.parametrize("ticket", [{}, {"incident_sys_id": ""}, {"incident_sys_id": "../user"}])
def test_an_invalid_ticket_is_refused(updates, ticket):
    with TestClient(main.app) as client:
        assert client.post("/webhook", json=ticket).status_code == 422
    assert updates == []


def test_the_secret_is_required_when_set(monkeypatch, updates):
    monkeypatch.setenv("WEBHOOK_SECRET", "right")
    gemini_says(monkeypatch, "ask")
    with TestClient(main.app) as client:
        assert client.post("/webhook", json=TICKET).status_code == 401
        wrong = {"X-Webhook-Secret": "wrong"}
        assert client.post("/webhook", json=TICKET, headers=wrong).status_code == 401
        right = {"X-Webhook-Secret": "right"}
        assert client.post("/webhook", json=TICKET, headers=right).status_code == 202
    assert len(updates) == 1


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('{"decision": "ask", "message": "Which printer?"}', "ask"),
        ('{"decision": "delete", "message": "x"}', "escalate"),
        ("not json", "escalate"),
        (None, "escalate"),
    ],
)
def test_an_unusable_answer_goes_to_a_person(monkeypatch, text, expected):
    class FakeClient:
        def __init__(self, **kwargs):
            self.models = self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def generate_content(self, **kwargs):
            return type("Response", (), {"text": text})

    monkeypatch.setattr(gemini.genai, "Client", FakeClient)
    settings = Settings("key", "https://example.service-now.com", "user", "password")
    result = gemini.ask_gemini(settings, "Printer", "Broken {today}")
    assert result.decision == expected
    if expected == "escalate":
        assert result == NEEDS_PERSON


def test_missing_settings_are_named(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        Settings.from_env()


def test_passwords_stay_out_of_logs():
    settings = Settings("key-1", "https://example.service-now.com", "user", "password-1")
    assert "key-1" not in repr(settings)
    assert "password-1" not in repr(settings)

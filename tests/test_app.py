import os
import sys
from datetime import datetime, timedelta

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app  # noqa: E402
from sla import sla_status  # noqa: E402

T0 = datetime(2026, 11, 1, 10, 0)


# ---------- SLA rule tests (no web app needed) ----------
def test_high_ticket_resolved_in_time_is_met():
    assert sla_status(T0, "High", T0 + timedelta(hours=2), T0 + timedelta(hours=20)) == "Met"


def test_late_resolution_is_breached():
    assert sla_status(T0, "High", T0 + timedelta(hours=2), T0 + timedelta(hours=30)) == "Breached"


def test_late_first_response_is_breached():
    assert sla_status(T0, "Critical", T0 + timedelta(hours=2), T0 + timedelta(hours=3)) == "Breached"


def test_open_ticket_close_to_deadline_is_at_risk():
    now = T0 + timedelta(hours=20)  # 4 of 24 hours left
    assert sla_status(T0, "High", T0 + timedelta(hours=1), None, now=now) == "At Risk"


def test_open_ticket_with_time_left_is_on_track():
    now = T0 + timedelta(hours=2)
    assert sla_status(T0, "Medium", T0 + timedelta(hours=1), None, now=now) == "On Track"


# ---------- Web app tests ----------
@pytest.fixture
def client():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    return app.test_client()


def login(client, username, password):
    return client.post("/login", data={"username": username, "password": password}, follow_redirects=True)


def test_agent_sees_dashboard(client):
    assert b"SLA Compliance" in login(client, "agent", "agent123").data


def test_user_cannot_open_dashboard(client):
    login(client, "user", "user123")
    assert b"do not have permission" in client.get("/dashboard", follow_redirects=True).data


def test_user_raises_ticket_and_agent_resolves_it(client):
    login(client, "user", "user123")
    r = client.post("/tickets/new", data={"title": "VPN not connecting", "description": "Error 809",
                                          "category": "Network", "priority": "High"}, follow_redirects=True)
    assert b"created" in r.data and b"On Track" in r.data
    ticket_url = r.request.path

    client.get("/logout")
    login(client, "agent", "agent123")
    r = client.post(ticket_url, data={"status": "Resolved", "assigned_to": "Agent Anusha"}, follow_redirects=True)
    assert b"Ticket updated" in r.data and b"Met" in r.data


def test_export_csv_has_all_tickets(client):
    login(client, "agent", "agent123")
    r = client.get("/export/tickets.csv")
    lines = r.data.decode().strip().splitlines()
    assert lines[0].startswith("ticket_id,title")
    assert len(lines) == 1001

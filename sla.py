"""
SLA (Service Level Agreement) rules for the helpdesk.

Each priority has two time limits, counted from the moment the ticket is created:
  response_hours   : an agent must reply or start work within this time
  resolution_hours : the issue must be fixed within this time

Example: a High priority ticket raised at 10:00 must get a first response by 14:00
and must be resolved by 10:00 the next day.
"""
from datetime import datetime, timedelta

SLA_RULES = {
    "Critical": {"response_hours": 1, "resolution_hours": 4},
    "High": {"response_hours": 4, "resolution_hours": 24},
    "Medium": {"response_hours": 8, "resolution_hours": 48},
    "Low": {"response_hours": 24, "resolution_hours": 72},
}

PRIORITIES = list(SLA_RULES)
CATEGORIES = ["Hardware", "Software", "Network", "Access and Login", "Email", "Printer"]
STATUSES = ["Open", "In Progress", "On Hold", "Resolved", "Closed"]


def response_due(created_at, priority):
    return created_at + timedelta(hours=SLA_RULES[priority]["response_hours"])


def resolution_due(created_at, priority):
    return created_at + timedelta(hours=SLA_RULES[priority]["resolution_hours"])


def sla_status(created_at, priority, first_response_at, resolved_at, now=None):
    """
    Returns one of:
      Met       : resolved within the resolution limit
      Breached  : the response or resolution limit was missed
      At Risk   : still open and less than 25% of the resolution time is left
      On Track  : still open and within time
    """
    now = now or datetime.now()
    resp_due = response_due(created_at, priority)
    res_due = resolution_due(created_at, priority)

    response_missed = (first_response_at or now) > resp_due
    if resolved_at:
        if resolved_at > res_due or response_missed:
            return "Breached"
        return "Met"
    if now > res_due or response_missed:
        return "Breached"
    total = (res_due - created_at).total_seconds()
    left = (res_due - now).total_seconds()
    return "At Risk" if left < total * 0.25 else "On Track"


def hours_between(start, end):
    if not start or not end:
        return None
    return round((end - start).total_seconds() / 3600, 2)

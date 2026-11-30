"""
Creates a realistic sample dataset of 1,000 IT helpdesk tickets in data/tickets.csv.
Run it once with:  python generate_data.py
The same seed always gives the same data, so your results are repeatable.
"""
import csv
import os
import random
from datetime import datetime, timedelta

from sla import CATEGORIES, SLA_RULES

random.seed(42)

ISSUES = {
    "Hardware": ["Laptop not starting", "Keyboard not working", "Monitor flickering", "Laptop battery draining fast"],
    "Software": ["MS Office not opening", "Need Python installed", "Application crashing on start", "Antivirus update failed"],
    "Network": ["Wi-Fi keeps disconnecting", "VPN not connecting", "Very slow internet", "Cannot reach shared drive"],
    "Access and Login": ["Password reset request", "Account locked", "Need access to project folder", "MFA not working"],
    "Email": ["Outlook not syncing", "Mailbox full", "Cannot send attachments", "Emails going to spam"],
    "Printer": ["Printer offline", "Paper jam on 2nd floor", "Cannot add network printer", "Print quality is poor"],
}
REQUESTERS = ["Ravi Kumar", "Priya Sharma", "Sneha Reddy", "Arjun Rao", "Divya Nair", "Kiran Patel",
              "Meena Iyer", "Rahul Gupta", "Pooja Varma", "Suresh Naidu", "Lakshmi Devi", "Vikram Singh"]
AGENTS = ["Agent Anusha", "Agent Harish", "Agent Keerthi", "Agent Manoj"]
PRIORITY_WEIGHTS = {"Critical": 8, "High": 22, "Medium": 45, "Low": 25}

START = datetime(2026, 5, 1, 9, 0)
NOW = datetime(2026, 11, 28, 18, 0)


def random_created_time():
    day = START + timedelta(days=random.randint(0, (NOW - START).days - 1))
    return day.replace(hour=random.randint(8, 19), minute=random.randint(0, 59))


def main():
    rows = []
    for i in range(1, 1001):
        category = random.choice(CATEGORIES)
        priority = random.choices(list(PRIORITY_WEIGHTS), weights=PRIORITY_WEIGHTS.values())[0]
        created = random_created_time()
        rule = SLA_RULES[priority]

        # Most tickets meet the SLA, about 15% miss it, which is realistic for a busy desk
        late = random.random() < 0.15
        resp_factor = random.uniform(1.05, 2.5) if late and random.random() < 0.5 else random.uniform(0.1, 0.95)
        first_response = created + timedelta(hours=rule["response_hours"] * resp_factor)
        res_factor = random.uniform(1.05, 2.0) if late else random.uniform(0.2, 0.95)
        resolved = created + timedelta(hours=rule["resolution_hours"] * res_factor)

        if resolved > NOW:  # recent tickets are still being worked on
            status, resolved_at = random.choice(["Open", "In Progress", "On Hold"]), ""
            if first_response > NOW:
                first_response = None
        else:
            status, resolved_at = random.choice(["Resolved", "Closed"]), resolved.strftime("%Y-%m-%d %H:%M")

        rows.append({
            "ticket_id": i,
            "title": random.choice(ISSUES[category]),
            "category": category,
            "priority": priority,
            "status": status,
            "requester": random.choice(REQUESTERS),
            "assigned_to": random.choice(AGENTS),
            "created_at": created.strftime("%Y-%m-%d %H:%M"),
            "first_response_at": first_response.strftime("%Y-%m-%d %H:%M") if first_response else "",
            "resolved_at": resolved_at,
        })

    os.makedirs("data", exist_ok=True)
    with open("data/tickets.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Created data/tickets.csv with {len(rows)} tickets")


if __name__ == "__main__":
    main()

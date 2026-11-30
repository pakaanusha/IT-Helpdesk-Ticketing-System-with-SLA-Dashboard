# IT Helpdesk Ticketing System with SLA Dashboard

A web application where employees raise IT support tickets and support agents resolve them.
Every ticket is tracked against SLA (Service Level Agreement) targets, and the data is
analysed in a live dashboard and in Power BI.

Live demo: (add your Render link here)

## Features
- Three roles: user (raises tickets), agent (works on tickets) and admin
- Ticket lifecycle: Open, In Progress, On Hold, Resolved, Closed
- SLA targets by priority with automatic status: On Track, At Risk, Met, Breached
- Filters by status, priority, category and SLA status, with pagination
- SLA dashboard: compliance %, average resolution time, monthly trend, breaches by category
- CSV export used to build a Power BI dashboard
- Sample dataset of 1,000 tickets created by generate_data.py
- Automated tests with PyTest

## SLA targets
| Priority | First response | Resolution |
| --- | --- | --- |
| Critical | 1 hour | 4 hours |
| High | 4 hours | 24 hours |
| Medium | 8 hours | 48 hours |
| Low | 24 hours | 72 hours |

## Tech Stack
Python, Flask, Flask-SQLAlchemy, SQL, HTML, Bootstrap, Chart.js, Power BI, PyTest, Git, Render

## Run on your computer
```bash
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Mac or Linux
pip install -r requirements.txt
python generate_data.py
python app.py
```
Open http://127.0.0.1:5000 and log in with admin / admin123, agent / agent123 or user / user123.

## Run the tests
```bash
pytest -v
```

## Power BI dashboard
Log in as an agent, click Export CSV, and load tickets_export.csv into Power BI Desktop.
The dashboard file is in powerbi/helpdesk_sla_dashboard.pbix.

## Screenshots
(add screenshots of the ticket list, SLA dashboard and Power BI report here)

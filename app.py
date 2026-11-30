"""
IT Helpdesk Ticketing System with SLA tracking.
Users raise IT tickets, agents work on them, and every ticket is checked
against SLA response and resolution targets. Data can be exported for Power BI.
"""
import csv
import io
import os
from collections import Counter
from datetime import datetime
from functools import wraps

from flask import (Flask, Response, flash, redirect, render_template, request,
                   session, url_for)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

from sla import (CATEGORIES, PRIORITIES, SLA_RULES, STATUSES, hours_between,
                 resolution_due, response_due, sla_status)

db = SQLAlchemy()
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TIME_FMT = "%Y-%m-%d %H:%M"


# ---------------- Database models ----------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # user, agent or admin

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Ticket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, default="")
    category = db.Column(db.String(50), nullable=False)
    priority = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Open")
    requester = db.Column(db.String(100), nullable=False)
    assigned_to = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    first_response_at = db.Column(db.DateTime)
    resolved_at = db.Column(db.DateTime)

    @property
    def response_due(self):
        return response_due(self.created_at, self.priority)

    @property
    def resolution_due(self):
        return resolution_due(self.created_at, self.priority)

    @property
    def sla(self):
        return sla_status(self.created_at, self.priority, self.first_response_at, self.resolved_at)

    def to_row(self):
        """One flat row for the CSV export used by Power BI."""
        def fmt(value):
            return value.strftime(TIME_FMT) if value else ""
        return {
            "ticket_id": self.id,
            "title": self.title,
            "category": self.category,
            "priority": self.priority,
            "status": self.status,
            "requester": self.requester,
            "assigned_to": self.assigned_to or "",
            "created_at": fmt(self.created_at),
            "first_response_at": fmt(self.first_response_at),
            "resolved_at": fmt(self.resolved_at),
            "response_due": fmt(self.response_due),
            "resolution_due": fmt(self.resolution_due),
            "response_hours": hours_between(self.created_at, self.first_response_at) or "",
            "resolution_hours": hours_between(self.created_at, self.resolved_at) or "",
            "sla_status": self.sla,
        }


def parse_time(value):
    return datetime.strptime(value, TIME_FMT) if value else None


# ---------------- Sample data ----------------
def seed_database():
    if User.query.first():
        return
    demo_users = [
        ("admin", "Helpdesk Admin", "admin123", "admin"),
        ("agent", "Agent Anusha", "agent123", "agent"),
        ("harish", "Agent Harish", "agent123", "agent"),
        ("keerthi", "Agent Keerthi", "agent123", "agent"),
        ("manoj", "Agent Manoj", "agent123", "agent"),
        ("user", "Ravi Kumar", "user123", "user"),
    ]
    for username, name, password, role in demo_users:
        u = User(username=username, full_name=name, role=role)
        u.set_password(password)
        db.session.add(u)

    csv_path = os.path.join(BASE_DIR, "data", "tickets.csv")
    if os.path.exists(csv_path):
        with open(csv_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                db.session.add(Ticket(
                    title=row["title"], description="Imported sample ticket.",
                    category=row["category"], priority=row["priority"], status=row["status"],
                    requester=row["requester"], assigned_to=row["assigned_to"],
                    created_at=parse_time(row["created_at"]),
                    first_response_at=parse_time(row["first_response_at"]),
                    resolved_at=parse_time(row["resolved_at"]),
                ))
    db.session.commit()


# ---------------- App factory ----------------
def create_app(test_config=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-in-production")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "helpdesk.db"))
    if test_config:
        app.config.update(test_config)
    db.init_app(app)
    with app.app_context():
        db.create_all()
        seed_database()
    register_routes(app)
    return app


def current_user():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None


def login_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("login"))
            if roles and user.role not in roles:
                flash("You do not have permission to open that page.", "danger")
                return redirect(url_for("ticket_list"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


def register_routes(app):

    @app.context_processor
    def inject_globals():
        return {"user": current_user(), "SLA_RULES": SLA_RULES}

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            user = User.query.filter_by(username=request.form["username"].strip()).first()
            if user and user.check_password(request.form["password"]):
                session["user_id"] = user.id
                return redirect(url_for("home"))
            flash("Invalid username or password.", "danger")
        return render_template("login.html")

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/")
    @login_required()
    def home():
        if current_user().role == "user":
            return redirect(url_for("ticket_list"))
        return redirect(url_for("dashboard"))

    # ----- Ticket list with filters -----
    @app.route("/tickets")
    @login_required()
    def ticket_list():
        user = current_user()
        query = Ticket.query
        if user.role == "user":
            query = query.filter_by(requester=user.full_name)
        filters = {k: request.args.get(k, "") for k in ["status", "priority", "category", "sla"]}
        for field in ["status", "priority", "category"]:
            if filters[field]:
                query = query.filter_by(**{field: filters[field]})
        tickets = query.order_by(Ticket.created_at.desc()).all()
        if filters["sla"]:
            tickets = [t for t in tickets if t.sla == filters["sla"]]
        page = max(int(request.args.get("page", 1)), 1)
        per_page = 25
        total_pages = max((len(tickets) + per_page - 1) // per_page, 1)
        shown = tickets[(page - 1) * per_page: page * per_page]
        return render_template("tickets.html", tickets=shown, filters=filters, page=page,
                               total_pages=total_pages, total=len(tickets),
                               statuses=STATUSES, priorities=PRIORITIES, categories=CATEGORIES)

    # ----- Raise a new ticket -----
    @app.route("/tickets/new", methods=["GET", "POST"])
    @login_required()
    def ticket_create():
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            category = request.form.get("category")
            priority = request.form.get("priority")
            if not title or category not in CATEGORIES or priority not in PRIORITIES:
                flash("Please fill in the title, category and priority.", "danger")
            else:
                ticket = Ticket(title=title, description=request.form.get("description", "").strip(),
                                category=category, priority=priority,
                                requester=current_user().full_name, created_at=datetime.now())
                db.session.add(ticket)
                db.session.commit()
                flash(f"Ticket #{ticket.id} created. Response due by "
                      f"{ticket.response_due.strftime(TIME_FMT)}.", "success")
                return redirect(url_for("ticket_detail", ticket_id=ticket.id))
        return render_template("ticket_form.html", categories=CATEGORIES, priorities=PRIORITIES)

    # ----- View and update a ticket -----
    @app.route("/tickets/<int:ticket_id>", methods=["GET", "POST"])
    @login_required()
    def ticket_detail(ticket_id):
        ticket = db.get_or_404(Ticket, ticket_id)
        user = current_user()
        if user.role == "user" and ticket.requester != user.full_name:
            flash("You can only view your own tickets.", "danger")
            return redirect(url_for("ticket_list"))

        if request.method == "POST":
            if user.role not in ("agent", "admin"):
                flash("Only agents can update tickets.", "danger")
                return redirect(url_for("ticket_detail", ticket_id=ticket.id))
            new_status = request.form.get("status", ticket.status)
            ticket.assigned_to = request.form.get("assigned_to") or ticket.assigned_to
            now = datetime.now()
            # The first time an agent touches the ticket counts as the first response
            if ticket.first_response_at is None:
                ticket.first_response_at = now
            if new_status in ("Resolved", "Closed") and ticket.resolved_at is None:
                ticket.resolved_at = now
            if new_status in ("Open", "In Progress", "On Hold"):
                ticket.resolved_at = None
            ticket.status = new_status
            db.session.commit()
            flash("Ticket updated.", "success")
            return redirect(url_for("ticket_detail", ticket_id=ticket.id))

        agents = User.query.filter_by(role="agent").order_by(User.full_name).all()
        return render_template("ticket_detail.html", t=ticket, statuses=STATUSES, agents=agents,
                               fmt=TIME_FMT)

    # ----- SLA dashboard -----
    @app.route("/dashboard")
    @login_required("agent", "admin")
    def dashboard():
        tickets = Ticket.query.all()
        sla_counts = Counter(t.sla for t in tickets)
        closed = [t for t in tickets if t.resolved_at]
        met = sum(1 for t in closed if t.sla == "Met")
        compliance = round(100 * met / len(closed), 1) if closed else 0
        avg_resolution = round(sum(hours_between(t.created_at, t.resolved_at) for t in closed)
                               / len(closed), 1) if closed else 0

        by_priority = []
        for p in PRIORITIES:
            group = [t for t in closed if t.priority == p]
            ok = sum(1 for t in group if t.sla == "Met")
            by_priority.append({"priority": p, "closed": len(group),
                                "compliance": round(100 * ok / len(group), 1) if group else 0})

        by_category = Counter(t.category for t in tickets)
        breaches_by_category = Counter(t.category for t in tickets if t.sla == "Breached")
        months = Counter(t.created_at.strftime("%Y-%m") for t in tickets)
        open_tickets = [t for t in tickets if not t.resolved_at]

        return render_template(
            "dashboard.html", total=len(tickets), open_count=len(open_tickets),
            compliance=compliance, avg_resolution=avg_resolution, sla_counts=sla_counts,
            by_priority=by_priority,
            categories=CATEGORIES,
            category_counts=[by_category.get(c, 0) for c in CATEGORIES],
            category_breaches=[breaches_by_category.get(c, 0) for c in CATEGORIES],
            month_labels=sorted(months), month_counts=[months[m] for m in sorted(months)],
            at_risk=[t for t in open_tickets if t.sla in ("At Risk", "Breached")][:10],
        )

    # ----- CSV export for Power BI -----
    @app.route("/export/tickets.csv")
    @login_required("agent", "admin")
    def export_csv():
        tickets = Ticket.query.order_by(Ticket.id).all()
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(tickets[0].to_row().keys()))
        writer.writeheader()
        for t in tickets:
            writer.writerow(t.to_row())
        return Response(buffer.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=tickets_export.csv"})


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)

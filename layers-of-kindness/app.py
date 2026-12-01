"""
app.py - the Layers of Kindness website (COMA 105 group project).

How it works, in plain terms:
  * Flask is a small Python library that turns Python functions into web pages.
    Each function marked with @app.route("/something") runs when someone
    visits that address, and returns the HTML to show.
  * The HTML lives in the templates/ folder. Flask fills in the blanks
    (things like {{ message }}) using a system called Jinja.
  * Pictures and styling (logo, CSS) live in the static/ folder.
  * Donation pledges and the personalized messages are saved in a small
    database file (kindness.db) using sqlite3, which comes with Python.

Run it:
    pip install flask
    python app.py
Then open http://127.0.0.1:5000 in your browser.
"""

import os
import sqlite3
from datetime import datetime
from pathlib import Path

from flask import Flask, g, redirect, render_template, request, url_for

BASE_DIR = Path(__file__).parent
# On Vercel the project folder is read-only; only /tmp can be written to.
# Vercel sets the VERCEL environment variable, so we use it to pick the path.
# NOTE: /tmp on Vercel is wiped whenever the server restarts, so pledges
# saved on the live site are temporary (fine for a class demo).
if os.environ.get("VERCEL"):
    DB_PATH = Path("/tmp/kindness.db")
else:
    DB_PATH = BASE_DIR / "kindness.db"
MESSAGE_LIMIT = 280  # max characters for a personalized note

app = Flask(__name__)

# Items people can give. Shown as checkboxes on the donate page and as the
# "What we need" list on the home page. Keep this list in one place so both
# pages always match.
ITEMS = [
    ("coats", "Winter coats", "Adult sizes M-3XL are needed most"),
    ("hats", "Hats & beanies", "Knit or fleece, any color"),
    ("gloves", "Gloves & mittens", "Insulated if possible"),
    ("scarves", "Scarves", "Hand-knit ones are extra special"),
    ("socks", "Warm socks", "New only, wool or thermal"),
    ("thermals", "Thermal underwear", "New only, all sizes"),
    ("boots", "Winter boots", "Waterproof, gently used is fine"),
    ("blankets", "Blankets", "Fleece or wool"),
]
ITEM_NAMES = {key: name for key, name, _ in ITEMS}

# Shelters we plan to deliver to. Bed counts come from the 2026 Detroit
# Housing Inventory Count spreadsheet (HAND), "EMERGENCY SHELTER" tab.
SHELTERS = [
    ("Detroit Rescue Mission Ministries", "569 emergency beds, 189 for families"),
    ("Cass Community Social Services", "309 emergency beds, 176 for families"),
    ("Neighborhood Service Organization (NSO)", "235 emergency beds"),
    ("COTS (Coalition on Temporary Shelter)", "107 beds, all for families"),
    ("Pope Francis Center", "67 beds"),
    ("The Salvation Army", "55 beds, 27 for families"),
    ("Covenant House Michigan", "45 beds for young people"),
    ("Michigan Veterans Foundation", "25 beds for veterans"),
]

TEAM = [
    ("Lenny Merro", "Project Overlook / Presentation Formatter"),
    ("Oliver Wiest", "Presentation Info / Compiling Sources"),
    ("Lamar Gentry Jr.", "Essay Writer"),
    ("Dario Brahimaj", "Website Development & Presentation Design"),
]

SOURCES = [
    ("Homeless Action Network of Detroit (HAND)", "https://www.handetroit.org"),
    ("Detroit Transparent Homeless Data", None),
    ("HAND 2026 Point-in-Time Count & Housing Inventory Count", "https://www.handetroit.org/reports"),
    ("ClickOnDetroit.com", "https://www.clickondetroit.com"),
    ("City of Detroit (detroitmi.gov)", "https://detroitmi.gov"),
    ("Planet Detroit (unhoused in Detroit)", "https://planetdetroit.org"),
    ("Volunteers of America - homelessness surge (voa.org)", "https://www.voa.org"),
    ("Nonprofit Apparel - guidelines for what's needed", None),
]


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
def get_db() -> sqlite3.Connection:
    """Open one database connection per web request (stored on Flask's `g`)."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row  # lets us use row["name"] instead of row[0]
    return g.db


@app.teardown_appcontext
def close_db(_error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    """Create the pledges table the first time the app runs."""
    with sqlite3.connect(DB_PATH) as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS pledges (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL,
                email       TEXT,
                items       TEXT NOT NULL,   -- comma-separated keys, e.g. "coats,hats"
                quantity    INTEGER NOT NULL,
                message     TEXT NOT NULL,   -- the personalized note
                show_public INTEGER NOT NULL DEFAULT 0,  -- 1 = OK to show on the wall
                created_at  TEXT NOT NULL
            )
            """
        )


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
@app.route("/")
def home():
    db = get_db()
    # Small live counters for the home page.
    totals = db.execute(
        "SELECT COUNT(*) AS pledges, COALESCE(SUM(quantity), 0) AS items FROM pledges"
    ).fetchone()
    recent = db.execute(
        "SELECT name, message FROM pledges WHERE show_public = 1 "
        "ORDER BY id DESC LIMIT 3"
    ).fetchall()
    return render_template(
        "index.html", items=ITEMS, team=TEAM, shelters=SHELTERS, sources=SOURCES,
        totals=totals, recent=recent,
    )


@app.route("/donate", methods=["GET", "POST"])
def donate():
    # GET = someone just opened the page -> show an empty form.
    # POST = they pressed "Send my layer" -> check the form and save it.
    errors = []
    form = request.form

    if request.method == "POST":
        name = form.get("name", "").strip()
        email = form.get("email", "").strip()
        chosen = [key for key in form.getlist("items") if key in ITEM_NAMES]
        message = form.get("message", "").strip()
        show_public = 1 if form.get("show_public") else 0
        try:
            quantity = int(form.get("quantity", "1"))
        except ValueError:
            quantity = 0

        # Basic checks so we don't save empty or silly entries.
        if not name:
            errors.append("Please tell us your first name (or a nickname).")
        if not chosen:
            errors.append("Pick at least one item you're donating.")
        if not 1 <= quantity <= 100:
            errors.append("Quantity should be between 1 and 100.")
        if not message:
            errors.append("Write a short note - it's the heart of what we do!")
        elif len(message) > MESSAGE_LIMIT:
            errors.append(f"Keep your note under {MESSAGE_LIMIT} characters.")

        if not errors:
            db = get_db()
            # The "?" placeholders let sqlite3 insert the values safely,
            # which protects us from SQL injection.
            db.execute(
                "INSERT INTO pledges (name, email, items, quantity, message, "
                "show_public, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (name, email, ",".join(chosen), quantity, message,
                 show_public, datetime.now().isoformat(timespec="seconds")),
            )
            db.commit()
            return redirect(url_for("thanks", name=name))

    return render_template(
        "donate.html", items=ITEMS, errors=errors, form=form, limit=MESSAGE_LIMIT
    )


@app.route("/thanks")
def thanks():
    return render_template("thanks.html", name=request.args.get("name", "friend"))


@app.route("/messages")
def messages():
    """The 'Wall of Warmth': every note the donor said we could share."""
    rows = get_db().execute(
        "SELECT name, items, message, created_at FROM pledges "
        "WHERE show_public = 1 ORDER BY id DESC"
    ).fetchall()
    notes = [
        {
            "name": row["name"],
            "message": row["message"],
            "items": [ITEM_NAMES.get(k, k) for k in row["items"].split(",")],
        }
        for row in rows
    ]
    return render_template("messages.html", notes=notes)


# Runs once when the app starts.
init_db()

if __name__ == "__main__":
    app.run(debug=True)

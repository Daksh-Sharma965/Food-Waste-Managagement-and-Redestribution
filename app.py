import os
import sqlite3
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, session, g
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "foodsave.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-development-secret-key")

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('donor','ngo','admin')),
        organization TEXT,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS food_listings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        donor_id INTEGER NOT NULL,
        food_type TEXT NOT NULL,
        description TEXT,
        quantity REAL NOT NULL,
        unit TEXT NOT NULL,
        prepared_time TEXT NOT NULL,
        expiry_time TEXT NOT NULL,
        location TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Available'
          CHECK(status IN ('Available','Requested','Accepted','Collected','Completed','Unavailable')),
        created_at TEXT NOT NULL,
        FOREIGN KEY(donor_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS donation_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        food_id INTEGER NOT NULL,
        ngo_id INTEGER NOT NULL,
        message TEXT,
        status TEXT NOT NULL DEFAULT 'Requested'
          CHECK(status IN ('Requested','Accepted','Rejected','Collected','Completed')),
        created_at TEXT NOT NULL,
        FOREIGN KEY(food_id) REFERENCES food_listings(id),
        FOREIGN KEY(ngo_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS collections (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        request_id INTEGER NOT NULL UNIQUE,
        collection_time TEXT,
        notes TEXT,
        FOREIGN KEY(request_id) REFERENCES donation_requests(id)
    );
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender_id INTEGER NOT NULL,
        receiver_id INTEGER NOT NULL,
        body TEXT NOT NULL,
        created_at TEXT NOT NULL,
        read_at TEXT,
        FOREIGN KEY(sender_id) REFERENCES users(id),
        FOREIGN KEY(receiver_id) REFERENCES users(id)
    );
    CREATE INDEX IF NOT EXISTS idx_messages_pair ON messages(sender_id, receiver_id, created_at);
    """)
    # Local demonstration admin account. Change its password before any real deployment.
    admin = db.execute("SELECT id FROM users WHERE email = ?", ("admin@foodsave.local",)).fetchone()
    if not admin:
        db.execute(
            "INSERT INTO users(name,email,password_hash,role,organization,created_at) VALUES(?,?,?,?,?,?)",
            ("FoodSave Admin", "admin@foodsave.local",
             generate_password_hash("Admin@123"), "admin", "FoodSave", datetime.now().isoformat(timespec="seconds"))
        )
    # Clearly fictional demo accounts and activity for classroom demonstrations.
    demo_people = [
        ("Aarav Mehta", "aarav@foodsave.demo", "donor", "Green Bowl Cafe"),
        ("Meera Sharma", "meera@foodsave.demo", "donor", "Meera's Kitchen"),
        ("Kabir Foods", "kabir@foodsave.demo", "donor", "Kabir Community Kitchen"),
        ("Ananya Rao", "ananya@foodsave.demo", "ngo", "Helping Hands Foundation"),
        ("Rohan Verma", "rohan@foodsave.demo", "ngo", "Jaipur Food Collective"),
        ("Sana Khan", "sana@foodsave.demo", "ngo", "Udaan Volunteers"),
    ]
    for name, email, role, org in demo_people:
        db.execute("INSERT OR IGNORE INTO users(name,email,password_hash,role,organization,created_at) VALUES(?,?,?,?,?,?)",
                   (name, email, generate_password_hash("Demo@123"), role, org, datetime.now().isoformat(timespec="seconds")))
    # Add sample listings only once. They are visibly labelled as demo data in the UI.
    if not db.execute("SELECT id FROM food_listings WHERE description LIKE '%[DEMO DATA]%' LIMIT 1").fetchone():
        demo_ids = {row[1]: row[0] for row in db.execute("SELECT id,email FROM users WHERE email LIKE '%@foodsave.demo'").fetchall()}
        now = datetime.now()
        samples = [
            ("Fresh vegetable pulao", "[DEMO DATA] 35 freshly packed meal portions.", 35, "meals", "Jaipur, Vaishali Nagar", "Available", "aarav@foodsave.demo", 2),
            ("Assorted bakery packs", "[DEMO DATA] Bread, buns and pastries packed safely.", 24, "packs", "Jaipur, C-Scheme", "Available", "meera@foodsave.demo", 5),
            ("Dal, rice and chapati", "[DEMO DATA] Community dinner surplus, vegetarian.", 50, "servings", "Jaipur, Malviya Nagar", "Available", "kabir@foodsave.demo", 8),
            ("Seasonal fruit boxes", "[DEMO DATA] Mixed fruit boxes for distribution.", 18, "boxes", "Jaipur, Mansarovar", "Available", "aarav@foodsave.demo", 12),
            ("Packed sandwich meals", "[DEMO DATA] Individually packed sandwiches.", 16, "meals", "Jaipur, Bani Park", "Available", "meera@foodsave.demo", 18),
        ]
        for food, desc, qty, unit, loc, status, email, hours in samples:
            prepared=(now.replace(minute=0, second=0, microsecond=0)).isoformat(timespec="minutes")
            expiry=(now + __import__('datetime').timedelta(hours=hours)).isoformat(timespec="minutes")
            db.execute("""INSERT INTO food_listings(donor_id,food_type,description,quantity,unit,prepared_time,expiry_time,location,status,created_at)
                          VALUES(?,?,?,?,?,?,?,?,?,?)""",
                       (demo_ids[email], food, desc, qty, unit, prepared, expiry, loc, status, (now-__import__('datetime').timedelta(days=1)).isoformat(timespec="seconds")))
        # One illustrative completed request and one pending request.
        food1 = db.execute("SELECT id FROM food_listings WHERE food_type='Fresh vegetable pulao' ORDER BY id DESC LIMIT 1").fetchone()[0]
        food2 = db.execute("SELECT id FROM food_listings WHERE food_type='Assorted bakery packs' ORDER BY id DESC LIMIT 1").fetchone()[0]
        db.execute("INSERT INTO donation_requests(food_id,ngo_id,message,status,created_at) VALUES(?,?,?,'Completed',?)",
                   (food1, demo_ids['ananya@foodsave.demo'], ' [DEMO DATA] We can distribute these meals this evening.', (now-__import__('datetime').timedelta(days=1)).isoformat(timespec="seconds")))
        db.execute("INSERT INTO donation_requests(food_id,ngo_id,message,status,created_at) VALUES(?,?,?,'Requested',?)",
                   (food2, demo_ids['rohan@foodsave.demo'], '[DEMO DATA] We can collect these packs today.', now.isoformat(timespec="seconds")))
        db.execute("UPDATE food_listings SET status='Completed' WHERE id=?", (food1,))
    db.commit()
    db.close()

@app.before_request
def load_user():
    g.user = None
    if session.get("user_id"):
        g.user = get_db().execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.user["role"] not in roles:
                flash("You do not have permission to access that page.", "error")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapped
    return decorator

def platform_chart_data(db):
    months = db.execute("""SELECT strftime('%Y-%m', created_at) AS month, COUNT(*) AS total
                           FROM food_listings GROUP BY month ORDER BY month DESC LIMIT 6""").fetchall()
    months = list(reversed(months))
    categories = db.execute("SELECT food_type, COUNT(*) AS total FROM food_listings GROUP BY food_type ORDER BY total DESC LIMIT 6").fetchall()
    statuses = db.execute("SELECT status, COUNT(*) AS total FROM donation_requests GROUP BY status").fetchall()
    return {"months": [r["month"] for r in months], "monthly": [r["total"] for r in months],
            "categories": [r["food_type"] for r in categories], "category_counts": [r["total"] for r in categories],
            "statuses": [r["status"] for r in statuses], "status_counts": [r["total"] for r in statuses]}

@app.route("/")
def index():
    db = get_db()
    stats = {
        "available": db.execute("SELECT COUNT(*) FROM food_listings WHERE status IN ('Available','Requested')").fetchone()[0],
        "completed": db.execute("SELECT COUNT(*) FROM donation_requests WHERE status='Completed'").fetchone()[0],
        "donors": db.execute("SELECT COUNT(*) FROM users WHERE role='donor'").fetchone()[0],
        "ngos": db.execute("SELECT COUNT(*) FROM users WHERE role='ngo'").fetchone()[0],
        "requested": db.execute("SELECT COUNT(*) FROM donation_requests").fetchone()[0],
        "total": db.execute("SELECT COUNT(*) FROM food_listings").fetchone()[0],
    }
    listings = db.execute("""
        SELECT f.*, u.name AS donor_name FROM food_listings f
        JOIN users u ON u.id=f.donor_id
        WHERE f.status IN ('Available','Requested') AND f.expiry_time > ?
        ORDER BY f.created_at DESC LIMIT 3
    """, (datetime.now().isoformat(timespec="minutes"),)).fetchall()
    return render_template("index.html", stats=stats, listings=listings, chart_data=platform_chart_data(db))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "")
        organization = request.form.get("organization", "").strip()
        if not name or not email or len(password) < 8 or role not in ("donor", "ngo"):
            flash("Enter all required details. Password must be at least 8 characters.", "error")
            return render_template("register.html")
        try:
            db = get_db()
            db.execute("""INSERT INTO users(name,email,password_hash,role,organization,created_at)
                          VALUES(?,?,?,?,?,?)""",
                       (name, email, generate_password_hash(password), role, organization,
                        datetime.now().isoformat(timespec="seconds")))
            db.commit()
            flash("Account created. You can now log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("An account with that email already exists.", "error")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    if g.user["role"] == "donor":
        listings = db.execute("""
            SELECT f.*,
              (SELECT COUNT(*) FROM donation_requests r WHERE r.food_id=f.id AND r.status='Requested') AS pending_count
            FROM food_listings f WHERE f.donor_id=? ORDER BY f.created_at DESC
        """, (g.user["id"],)).fetchall()
        requests = db.execute("""
            SELECT r.*, f.food_type, f.quantity, f.unit, u.name AS ngo_name
            FROM donation_requests r JOIN food_listings f ON f.id=r.food_id
            JOIN users u ON u.id=r.ngo_id WHERE f.donor_id=? ORDER BY r.created_at DESC
        """, (g.user["id"],)).fetchall()
        donor_stats = {
            "listings": len(listings),
            "available": sum(1 for item in listings if item["status"] in ("Available", "Requested")),
            "pending": sum(1 for item in requests if item["status"] == "Requested"),
            "completed": sum(1 for item in requests if item["status"] == "Completed"),
        }
        return render_template("donor_dashboard.html", listings=listings, requests=requests, donor_stats=donor_stats,
                               chart_data={"labels": ["Open", "Pending", "Accepted", "Completed", "Rejected"],
                                           "values": [donor_stats["available"], donor_stats["pending"],
                                                      sum(1 for x in requests if x["status"] == "Accepted"),
                                                      donor_stats["completed"], sum(1 for x in requests if x["status"] == "Rejected")]})
    if g.user["role"] == "ngo":
        requests = db.execute("""
            SELECT r.*, f.food_type, f.quantity, f.unit, f.location, f.expiry_time, f.donor_id, u.name AS donor_name
            FROM donation_requests r JOIN food_listings f ON f.id=r.food_id
            JOIN users u ON u.id=f.donor_id WHERE r.ngo_id=? ORDER BY r.created_at DESC
        """, (g.user["id"],)).fetchall()
        available = db.execute("""
            SELECT f.*, u.name AS donor_name FROM food_listings f JOIN users u ON u.id=f.donor_id
            WHERE f.status IN ('Available','Requested') AND f.expiry_time > ? ORDER BY f.expiry_time ASC
        """, (datetime.now().isoformat(timespec="minutes"),)).fetchall()
        ngo_stats = {
            "available": len(available),
            "requested": sum(1 for item in requests if item["status"] == "Requested"),
            "accepted": sum(1 for item in requests if item["status"] == "Accepted"),
            "completed": sum(1 for item in requests if item["status"] == "Completed"),
        }
        return render_template("ngo_dashboard.html", requests=requests, available=available, ngo_stats=ngo_stats,
                               chart_data={"labels": ["Pending", "Accepted", "Collected", "Completed", "Rejected"],
                                           "values": [sum(1 for x in requests if x["status"] == "Requested"),
                                                      sum(1 for x in requests if x["status"] == "Accepted"),
                                                      sum(1 for x in requests if x["status"] == "Collected"),
                                                      ngo_stats["completed"], sum(1 for x in requests if x["status"] == "Rejected")]})
    counts = {
        "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "donations": db.execute("SELECT COUNT(*) FROM food_listings").fetchone()[0],
        "requests": db.execute("SELECT COUNT(*) FROM donation_requests").fetchone()[0],
        "completed": db.execute("SELECT COUNT(*) FROM donation_requests WHERE status='Completed'").fetchone()[0],
        "pending": db.execute("SELECT COUNT(*) FROM donation_requests WHERE status='Requested'").fetchone()[0],
        "accepted": db.execute("SELECT COUNT(*) FROM donation_requests WHERE status='Accepted'").fetchone()[0],
    }
    users = db.execute("SELECT id,name,email,role,organization,created_at FROM users ORDER BY created_at DESC").fetchall()
    listings = db.execute("""
        SELECT f.*,u.name AS donor_name FROM food_listings f JOIN users u ON u.id=f.donor_id
        ORDER BY f.created_at DESC LIMIT 12
    """).fetchall()
    return render_template("admin_dashboard.html", counts=counts, users=users, listings=listings, chart_data=platform_chart_data(db))

@app.route("/food/new", methods=["GET", "POST"])
@role_required("donor")
def new_food():
    if request.method == "POST":
        food_type = request.form.get("food_type", "").strip()
        description = request.form.get("description", "").strip()
        location = request.form.get("location", "").strip()
        unit = request.form.get("unit", "servings")
        try:
            quantity = float(request.form.get("quantity", "0"))
        except ValueError:
            quantity = 0
        prepared = request.form.get("prepared_time", "")
        expiry = request.form.get("expiry_time", "")
        if not food_type or not location or quantity <= 0 or not prepared or not expiry or expiry <= prepared:
            flash("Please provide valid food details. Expiry must be later than preparation time.", "error")
            return render_template("food_form.html")
        get_db().execute("""INSERT INTO food_listings
            (donor_id,food_type,description,quantity,unit,prepared_time,expiry_time,location,status,created_at)
            VALUES(?,?,?,?,?,?,?,?,'Available',?)""",
            (g.user["id"], food_type, description, quantity, unit, prepared, expiry, location,
             datetime.now().isoformat(timespec="seconds")))
        get_db().commit()
        flash("Your food donation is now listed.", "success")
        return redirect(url_for("dashboard"))
    return render_template("food_form.html")

@app.route("/food/<int:food_id>/request", methods=["POST"])
@role_required("ngo")
def request_food(food_id):
    db = get_db()
    food = db.execute("SELECT * FROM food_listings WHERE id=?", (food_id,)).fetchone()
    # A listing stays visible while requests are pending. Older app versions marked
    # it Requested after the first request, so accept both states here.
    if not food or food["status"] not in ("Available", "Requested") or food["expiry_time"] <= datetime.now().isoformat(timespec="minutes"):
        flash("This donation is no longer available.", "error")
        return redirect(url_for("dashboard"))
    existing = db.execute("SELECT id FROM donation_requests WHERE food_id=? AND ngo_id=? AND status IN ('Requested','Accepted')",
                          (food_id, g.user["id"])).fetchone()
    if existing:
        flash("You already have an active request for this donation.", "warning")
        return redirect(url_for("dashboard"))
    db.execute("""INSERT INTO donation_requests(food_id,ngo_id,message,status,created_at)
                  VALUES(?,?,?,'Requested',?)""",
               (food_id, g.user["id"], request.form.get("message", "").strip(),
                datetime.now().isoformat(timespec="seconds")))
    # Do not hide the listing from other NGOs while the donor reviews requests.
    db.commit()
    flash("Request sent to the donor.", "success")
    return redirect(url_for("dashboard"))

@app.route("/request/<int:request_id>/<decision>", methods=["POST"])
@role_required("donor")
def decide_request(request_id, decision):
    if decision not in ("accept", "reject"):
        return redirect(url_for("dashboard"))
    db = get_db()
    row = db.execute("""SELECT r.*, f.donor_id, f.id AS food_id FROM donation_requests r
                        JOIN food_listings f ON f.id=r.food_id WHERE r.id=?""", (request_id,)).fetchone()
    if not row or row["donor_id"] != g.user["id"] or row["status"] != "Requested":
        flash("That request cannot be updated.", "error")
        return redirect(url_for("dashboard"))
    if decision == "accept":
        db.execute("UPDATE donation_requests SET status='Accepted' WHERE id=?", (request_id,))
        db.execute("UPDATE food_listings SET status='Accepted' WHERE id=?", (row["food_id"],))
        db.execute("INSERT OR IGNORE INTO collections(request_id) VALUES(?)", (request_id,))
        # Reject other pending requests for the same food after one request is accepted.
        db.execute("""UPDATE donation_requests SET status='Rejected'
                      WHERE food_id=? AND id<>? AND status='Requested'""", (row["food_id"], request_id))
        flash("Request accepted. Coordinate collection with the NGO.", "success")
    else:
        db.execute("UPDATE donation_requests SET status='Rejected' WHERE id=?", (request_id,))
        remaining = db.execute("SELECT COUNT(*) FROM donation_requests WHERE food_id=? AND status='Requested'",
                               (row["food_id"],)).fetchone()[0]
        if remaining == 0:
            db.execute("UPDATE food_listings SET status='Available' WHERE id=?", (row["food_id"],))
        flash("Request rejected.", "success")
    db.commit()
    return redirect(url_for("dashboard"))

@app.route("/request/<int:request_id>/collected", methods=["POST"])
@role_required("donor", "ngo")
def mark_collected(request_id):
    db = get_db()
    row = db.execute("""SELECT r.*, f.donor_id FROM donation_requests r
                        JOIN food_listings f ON f.id=r.food_id WHERE r.id=?""", (request_id,)).fetchone()
    if not row or (g.user["role"] == "donor" and row["donor_id"] != g.user["id"]) or (g.user["role"] == "ngo" and row["ngo_id"] != g.user["id"]) or row["status"] != "Accepted":
        flash("This collection cannot be updated.", "error")
        return redirect(url_for("dashboard"))
    db.execute("UPDATE donation_requests SET status='Collected' WHERE id=?", (request_id,))
    db.execute("UPDATE food_listings SET status='Collected' WHERE id=?", (row["food_id"],))
    db.execute("UPDATE collections SET collection_time=?, notes=? WHERE request_id=?",
               (datetime.now().isoformat(timespec="minutes"), request.form.get("notes", "").strip(), request_id))
    db.commit()
    flash("Collection marked as collected.", "success")
    return redirect(url_for("dashboard"))

@app.route("/request/<int:request_id>/complete", methods=["POST"])
@role_required("donor", "ngo")
def complete_request(request_id):
    db = get_db()
    row = db.execute("""SELECT r.*, f.donor_id FROM donation_requests r
                        JOIN food_listings f ON f.id=r.food_id WHERE r.id=?""", (request_id,)).fetchone()
    if not row or (g.user["role"] == "donor" and row["donor_id"] != g.user["id"]) or (g.user["role"] == "ngo" and row["ngo_id"] != g.user["id"]) or row["status"] != "Collected":
        flash("This donation cannot be completed yet.", "error")
        return redirect(url_for("dashboard"))
    db.execute("UPDATE donation_requests SET status='Completed' WHERE id=?", (request_id,))
    db.execute("UPDATE food_listings SET status='Completed' WHERE id=?", (row["food_id"],))
    db.commit()
    flash("Donation marked as completed. Thank you for helping reduce food waste!", "success")
    return redirect(url_for("dashboard"))

@app.route("/admin/user/<int:user_id>/delete", methods=["POST"])
@role_required("admin")
def delete_user(user_id):
    if user_id == g.user["id"]:
        flash("You cannot delete your own admin account.", "error")
        return redirect(url_for("dashboard"))
    db = get_db()
    user = db.execute("SELECT role FROM users WHERE id=?", (user_id,)).fetchone()
    if not user:
        flash("User not found.", "error")
        return redirect(url_for("dashboard"))
    if user["role"] == "donor":
        food_ids = [r["id"] for r in db.execute("SELECT id FROM food_listings WHERE donor_id=?", (user_id,)).fetchall()]
        for food_id in food_ids:
            db.execute("DELETE FROM collections WHERE request_id IN (SELECT id FROM donation_requests WHERE food_id=?)", (food_id,))
            db.execute("DELETE FROM donation_requests WHERE food_id=?", (food_id,))
        db.execute("DELETE FROM food_listings WHERE donor_id=?", (user_id,))
    elif user["role"] == "ngo":
        db.execute("DELETE FROM collections WHERE request_id IN (SELECT id FROM donation_requests WHERE ngo_id=?)", (user_id,))
        db.execute("DELETE FROM donation_requests WHERE ngo_id=?", (user_id,))
    db.execute("DELETE FROM messages WHERE sender_id=? OR receiver_id=?", (user_id, user_id))
    db.execute("DELETE FROM users WHERE id=?", (user_id,))
    db.commit()
    flash("User deleted.", "success")
    return redirect(url_for("dashboard"))


@app.route("/directory")
@login_required
def directory():
    db = get_db()
    if g.user["role"] == "admin":
        people = db.execute("SELECT id,name,email,role,organization,created_at FROM users WHERE role IN ('donor','ngo') ORDER BY role,name").fetchall()
    elif g.user["role"] == "donor":
        people = db.execute("SELECT id,name,email,role,organization,created_at FROM users WHERE role='ngo' ORDER BY name").fetchall()
    else:
        people = db.execute("SELECT id,name,email,role,organization,created_at FROM users WHERE role='donor' ORDER BY name").fetchall()
    return render_template("directory.html", people=people)

@app.route("/messages", methods=["GET", "POST"])
@app.route("/messages/<int:other_id>", methods=["GET", "POST"])
@role_required("donor", "ngo")
def messages(other_id=None):
    db = get_db()
    partners = db.execute("""SELECT DISTINCT u.id,u.name,u.role,u.organization,
        (SELECT body FROM messages m WHERE (m.sender_id=u.id AND m.receiver_id=?) OR (m.sender_id=? AND m.receiver_id=u.id) ORDER BY created_at DESC LIMIT 1) AS last_message
        FROM users u WHERE u.role IN ('donor','ngo') AND u.id<>? AND (
          EXISTS(SELECT 1 FROM messages m WHERE (m.sender_id=u.id AND m.receiver_id=?) OR (m.sender_id=? AND m.receiver_id=u.id))
          OR EXISTS(SELECT 1 FROM donation_requests r JOIN food_listings f ON f.id=r.food_id WHERE (r.ngo_id=u.id AND f.donor_id=?) OR (f.donor_id=u.id AND r.ngo_id=?))
        ) ORDER BY u.name""", (g.user['id'],g.user['id'],g.user['id'],g.user['id'],g.user['id'],g.user['id'],g.user['id'])).fetchall()
    # Allow starting a conversation with any counterpart from the directory.
    if other_id:
        other = db.execute("SELECT id,name,role,organization FROM users WHERE id=? AND role IN ('donor','ngo')", (other_id,)).fetchone()
        if not other or other['id'] == g.user['id'] or other['role'] == g.user['role']:
            flash("You can message accounts with the opposite role.", "error")
            return redirect(url_for('directory'))
        db.execute("UPDATE messages SET read_at=? WHERE sender_id=? AND receiver_id=? AND read_at IS NULL",
                   (datetime.now().isoformat(timespec='seconds'), other_id, g.user['id']))
        thread = db.execute("""SELECT m.*,s.name AS sender_name FROM messages m JOIN users s ON s.id=m.sender_id
                              WHERE (m.sender_id=? AND m.receiver_id=?) OR (m.sender_id=? AND m.receiver_id=?) ORDER BY m.created_at""",
                            (g.user['id'],other_id,other_id,g.user['id'])).fetchall()
    else:
        other = None
        thread = []
    if request.method == 'POST' and other:
        body = request.form.get('body','').strip()
        if body and len(body) <= 2000:
            db.execute("INSERT INTO messages(sender_id,receiver_id,body,created_at) VALUES(?,?,?,?)",
                       (g.user['id'],other_id,body,datetime.now().isoformat(timespec='seconds')))
            db.commit()
            return redirect(url_for('messages', other_id=other_id))
        flash("Write a message (up to 2,000 characters).", "warning")
    db.commit()
    return render_template('messages.html', partners=partners, other=other, thread=thread)

@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404

if __name__ == "__main__":
    init_db()
    app.run(debug=True)

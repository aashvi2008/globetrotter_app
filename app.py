"""
GlobeTrotter — Personalized Travel Planning
Flask + SQLite reference implementation of the hackathon problem statement.

Run:
    pip install -r requirements.txt
    python seed.py        # creates & populates globetrotter.db (run once)
    python app.py         # starts the dev server on http://127.0.0.1:5000
"""
import os
import secrets
import sqlite3
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, g, redirect, render_template, request, session,
                    url_for, flash, abort)
from werkzeug.security import check_password_hash, generate_password_hash

DB_PATH = os.path.join(os.path.dirname(__file__), "globetrotter.db")
TRANSPORT_COST_PER_HOP = 60  # flat estimate ($) for each inter-city leg

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")


# ---------------------------------------------------------------- database --
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    last_id = cur.lastrowid
    cur.close()
    return last_id


# -------------------------------------------------------------------- auth --
def current_user():
    if "user_id" not in session:
        return None
    return query("SELECT * FROM users WHERE id = ?", (session["user_id"],), one=True)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None or not user["is_admin"]:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


@app.context_processor
def inject_user():
    return {"current_user": current_user()}


# ------------------------------------------------------------ small helpers --
def nights_between(start, end):
    try:
        d1 = datetime.strptime(start, "%Y-%m-%d")
        d2 = datetime.strptime(end, "%Y-%m-%d")
        return max((d2 - d1).days, 0)
    except (ValueError, TypeError):
        return 0


def trip_owned_or_404(trip_id, user_id):
    trip = query("SELECT * FROM trips WHERE id = ? AND user_id = ?", (trip_id, user_id), one=True)
    if trip is None:
        abort(404)
    return trip


def get_stops(trip_id):
    return query(
        """SELECT trip_stops.*, cities.name AS city_name, cities.country,
                  cities.cost_index, cities.image_url
           FROM trip_stops JOIN cities ON cities.id = trip_stops.city_id
           WHERE trip_id = ? ORDER BY order_index ASC, start_date ASC""",
        (trip_id,),
    )


def get_stop_activities(stop_id):
    return query(
        """SELECT stop_activities.*, activities.name, activities.type,
                  activities.cost, activities.duration_hours
           FROM stop_activities JOIN activities ON activities.id = stop_activities.activity_id
           WHERE stop_id = ? ORDER BY scheduled_date ASC""",
        (stop_id,),
    )


def compute_budget(trip_id):
    stops = get_stops(trip_id)
    accommodation = 0
    activities_cost = 0
    breakdown_by_city = []
    for stop in stops:
        nights = nights_between(stop["start_date"], stop["end_date"]) or 1
        stay_cost = nights * stop["cost_index"]
        acts = get_stop_activities(stop["id"])
        act_cost = sum(a["cost"] for a in acts)
        accommodation += stay_cost
        activities_cost += act_cost
        breakdown_by_city.append({
            "city": stop["city_name"], "nights": nights,
            "stay_cost": stay_cost, "activities_cost": act_cost,
            "activities": acts,
        })
    transport = max(len(stops) - 1, 0) * TRANSPORT_COST_PER_HOP
    total = accommodation + activities_cost + transport
    days = max(sum(b["nights"] for b in breakdown_by_city), 1)
    return {
        "accommodation": accommodation,
        "activities": activities_cost,
        "transport": transport,
        "total": total,
        "avg_per_day": round(total / days, 2),
        "by_city": breakdown_by_city,
    }


# ---------------------------------------------------------------- auth routes --
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        error = None
        if not name or not email or not password:
            error = "All fields are required."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."
        elif query("SELECT id FROM users WHERE email = ?", (email,), one=True):
            error = "An account with that email already exists."

        if error:
            flash(error, "error")
            return render_template("signup.html", name=name, email=email)

        user_id = execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?,?,?)",
            (name, email, generate_password_hash(password)),
        )
        session["user_id"] = user_id
        flash("Welcome to GlobeTrotter! Your account is ready.", "success")
        return redirect(url_for("dashboard"))
    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = query("SELECT * FROM users WHERE email = ?", (email,), one=True)
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Incorrect email or password.", "error")
            return render_template("login.html", email=email)
        session["user_id"] = user["id"]
        flash(f"Welcome back, {user['name']}!", "success")
        return redirect(request.args.get("next") or url_for("dashboard"))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You've been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        flash("If that email exists, we've sent a password reset link. "
              "(Demo mode — email sending isn't wired up.)", "success")
        return redirect(url_for("login"))
    return render_template("forgot_password.html")


# ------------------------------------------------------------------ dashboard --
@app.route("/")
def root():
    return redirect(url_for("dashboard") if current_user() else url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    trips = query(
        """SELECT trips.*,
                  (SELECT COUNT(*) FROM trip_stops WHERE trip_stops.trip_id = trips.id) AS stop_count
           FROM trips WHERE user_id = ? ORDER BY start_date ASC LIMIT 5""",
        (user["id"],),
    )
    recommended = query("SELECT * FROM cities ORDER BY popularity DESC LIMIT 6")
    budgets = [compute_budget(t["id"])["total"] for t in trips]
    total_planned = sum(budgets)
    return render_template("dashboard.html", trips=trips, recommended=recommended,
                            total_planned=total_planned)


# ---------------------------------------------------------------------- trips --
@app.route("/trips")
@login_required
def my_trips():
    user = current_user()
    trips = query(
        """SELECT trips.*,
                  (SELECT COUNT(*) FROM trip_stops WHERE trip_stops.trip_id = trips.id) AS stop_count
           FROM trips WHERE user_id = ? ORDER BY start_date ASC""",
        (user["id"],),
    )
    return render_template("my_trips.html", trips=trips)


@app.route("/trips/new", methods=["GET", "POST"])
@login_required
def new_trip():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        start = request.form.get("start_date", "")
        end = request.form.get("end_date", "")
        description = request.form.get("description", "").strip()
        cover_photo = request.form.get("cover_photo", "").strip()

        error = None
        if not name:
            error = "Trip name is required."
        elif not start or not end or end < start:
            error = "Please provide a valid date range."

        if error:
            flash(error, "error")
            return render_template("trip_form.html", trip=request.form, mode="new")

        trip_id = execute(
            """INSERT INTO trips (user_id, name, start_date, end_date, description, cover_photo)
               VALUES (?,?,?,?,?,?)""",
            (current_user()["id"], name, start, end, description, cover_photo),
        )
        flash("Trip created — now build the itinerary.", "success")
        return redirect(url_for("itinerary_builder", trip_id=trip_id))
    return render_template("trip_form.html", trip=None, mode="new")


@app.route("/trips/<int:trip_id>/edit", methods=["GET", "POST"])
@login_required
def edit_trip(trip_id):
    trip = trip_owned_or_404(trip_id, current_user()["id"])
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        start = request.form.get("start_date", "")
        end = request.form.get("end_date", "")
        description = request.form.get("description", "").strip()
        cover_photo = request.form.get("cover_photo", "").strip()

        error = None
        if not name:
            error = "Trip name is required."
        elif not start or not end or end < start:
            error = "Please provide a valid date range."
        if error:
            flash(error, "error")
            return render_template("trip_form.html", trip=request.form, mode="edit", trip_id=trip_id)

        execute(
            """UPDATE trips SET name=?, start_date=?, end_date=?, description=?, cover_photo=?
               WHERE id = ?""",
            (name, start, end, description, cover_photo, trip_id),
        )
        flash("Trip updated.", "success")
        return redirect(url_for("my_trips"))
    return render_template("trip_form.html", trip=trip, mode="edit", trip_id=trip_id)


@app.route("/trips/<int:trip_id>/delete", methods=["POST"])
@login_required
def delete_trip(trip_id):
    trip_owned_or_404(trip_id, current_user()["id"])
    execute("DELETE FROM trips WHERE id = ?", (trip_id,))
    flash("Trip deleted.", "success")
    return redirect(url_for("my_trips"))


# ------------------------------------------------------------- itinerary builder --
@app.route("/trips/<int:trip_id>")
@login_required
def itinerary_builder(trip_id):
    trip = trip_owned_or_404(trip_id, current_user()["id"])
    stops = get_stops(trip_id)
    stops_with_activities = [(s, get_stop_activities(s["id"])) for s in stops]
    cities = query("SELECT * FROM cities ORDER BY name ASC")
    return render_template("itinerary_builder.html", trip=trip,
                            stops_with_activities=stops_with_activities, cities=cities)


@app.route("/trips/<int:trip_id>/stops/add", methods=["POST"])
@login_required
def add_stop(trip_id):
    trip_owned_or_404(trip_id, current_user()["id"])
    city_id = request.form.get("city_id")
    start = request.form.get("start_date", "")
    end = request.form.get("end_date", "") or start
    if not city_id or not start:
        flash("Choose a city and an arrival date.", "error")
        return redirect(url_for("itinerary_builder", trip_id=trip_id))
    max_order = query("SELECT MAX(order_index) AS m FROM trip_stops WHERE trip_id = ?",
                       (trip_id,), one=True)["m"]
    next_order = (max_order or 0) + 1
    execute(
        "INSERT INTO trip_stops (trip_id, city_id, start_date, end_date, order_index) VALUES (?,?,?,?,?)",
        (trip_id, city_id, start, end, next_order),
    )
    flash("Stop added to the itinerary.", "success")
    return redirect(url_for("itinerary_builder", trip_id=trip_id))


@app.route("/trips/<int:trip_id>/stops/<int:stop_id>/delete", methods=["POST"])
@login_required
def delete_stop(trip_id, stop_id):
    trip_owned_or_404(trip_id, current_user()["id"])
    execute("DELETE FROM trip_stops WHERE id = ? AND trip_id = ?", (stop_id, trip_id))
    flash("Stop removed.", "success")
    return redirect(url_for("itinerary_builder", trip_id=trip_id))


@app.route("/trips/<int:trip_id>/stops/<int:stop_id>/move", methods=["POST"])
@login_required
def move_stop(trip_id, stop_id):
    trip_owned_or_404(trip_id, current_user()["id"])
    direction = request.form.get("direction")
    stops = get_stops(trip_id)
    ids = [s["id"] for s in stops]
    if stop_id not in ids:
        abort(404)
    idx = ids.index(stop_id)
    swap_idx = idx - 1 if direction == "up" else idx + 1
    if 0 <= swap_idx < len(ids):
        a, b = stops[idx], stops[swap_idx]
        execute("UPDATE trip_stops SET order_index = ? WHERE id = ?", (b["order_index"], a["id"]))
        execute("UPDATE trip_stops SET order_index = ? WHERE id = ?", (a["order_index"], b["id"]))
    return redirect(url_for("itinerary_builder", trip_id=trip_id))


@app.route("/trips/<int:trip_id>/stops/<int:stop_id>/activities/add", methods=["POST"])
@login_required
def add_stop_activity(trip_id, stop_id):
    trip_owned_or_404(trip_id, current_user()["id"])
    activity_id = request.form.get("activity_id")
    scheduled_date = request.form.get("scheduled_date", "")
    if not activity_id:
        flash("Choose an activity to add.", "error")
    else:
        execute(
            "INSERT INTO stop_activities (stop_id, activity_id, scheduled_date) VALUES (?,?,?)",
            (stop_id, activity_id, scheduled_date),
        )
        flash("Activity added.", "success")
    return redirect(request.referrer or url_for("itinerary_builder", trip_id=trip_id))


@app.route("/trips/<int:trip_id>/activities/<int:sa_id>/delete", methods=["POST"])
@login_required
def delete_stop_activity(trip_id, sa_id):
    trip_owned_or_404(trip_id, current_user()["id"])
    execute("DELETE FROM stop_activities WHERE id = ?", (sa_id,))
    flash("Activity removed.", "success")
    return redirect(request.referrer or url_for("itinerary_builder", trip_id=trip_id))


# ------------------------------------------------------------------- itinerary view --
@app.route("/trips/<int:trip_id>/view")
@login_required
def itinerary_view(trip_id):
    trip = trip_owned_or_404(trip_id, current_user()["id"])
    stops = get_stops(trip_id)
    stops_with_activities = [(s, get_stop_activities(s["id"])) for s in stops]
    mode = request.args.get("mode", "list")  # list | calendar
    return render_template("itinerary_view.html", trip=trip,
                            stops_with_activities=stops_with_activities, mode=mode)


@app.route("/trips/<int:trip_id>/calendar")
@login_required
def trip_calendar(trip_id):
    trip = trip_owned_or_404(trip_id, current_user()["id"])
    stops = get_stops(trip_id)
    # Build a day-by-day list across the whole trip
    days = []
    try:
        d = datetime.strptime(trip["start_date"], "%Y-%m-%d")
        end = datetime.strptime(trip["end_date"], "%Y-%m-%d")
    except ValueError:
        d = end = None
    while d and d <= end:
        day_str = d.strftime("%Y-%m-%d")
        day_stops = [s for s in stops if s["start_date"] <= day_str <= s["end_date"]]
        day_activities = []
        for s in day_stops:
            for a in get_stop_activities(s["id"]):
                if a["scheduled_date"] == day_str:
                    day_activities.append({"city": s["city_name"], **dict(a)})
        days.append({"date": day_str, "label": d.strftime("%a, %b %d"),
                     "cities": [s["city_name"] for s in day_stops], "activities": day_activities})
        d += timedelta(days=1)
    return render_template("calendar.html", trip=trip, days=days)


@app.route("/trips/<int:trip_id>/budget")
@login_required
def trip_budget(trip_id):
    trip = trip_owned_or_404(trip_id, current_user()["id"])
    budget = compute_budget(trip_id)
    return render_template("budget.html", trip=trip, budget=budget)


@app.route("/trips/<int:trip_id>/share", methods=["GET", "POST"])
@login_required
def share_trip(trip_id):
    trip = trip_owned_or_404(trip_id, current_user()["id"])
    if request.method == "POST":
        if not trip["share_slug"]:
            slug = secrets.token_urlsafe(6)
            execute("UPDATE trips SET share_slug = ?, is_public = 1 WHERE id = ?", (slug, trip_id))
        else:
            execute("UPDATE trips SET is_public = 1 WHERE id = ?", (trip_id,))
        trip = trip_owned_or_404(trip_id, current_user()["id"])
        flash("Your trip is now shareable.", "success")
    return render_template("share.html", trip=trip)


@app.route("/trips/<int:trip_id>/unshare", methods=["POST"])
@login_required
def unshare_trip(trip_id):
    trip_owned_or_404(trip_id, current_user()["id"])
    execute("UPDATE trips SET is_public = 0 WHERE id = ?", (trip_id,))
    flash("Trip is now private.", "success")
    return redirect(url_for("share_trip", trip_id=trip_id))


@app.route("/shared/<slug>")
def public_itinerary(slug):
    trip = query("SELECT * FROM trips WHERE share_slug = ? AND is_public = 1", (slug,), one=True)
    if trip is None:
        abort(404)
    owner = query("SELECT name FROM users WHERE id = ?", (trip["user_id"],), one=True)
    stops = get_stops(trip["id"])
    stops_with_activities = [(s, get_stop_activities(s["id"])) for s in stops]
    return render_template("public_itinerary.html", trip=trip, owner=owner,
                            stops_with_activities=stops_with_activities)


@app.route("/shared/<slug>/copy", methods=["POST"])
@login_required
def copy_shared_trip(slug):
    trip = query("SELECT * FROM trips WHERE share_slug = ? AND is_public = 1", (slug,), one=True)
    if trip is None:
        abort(404)
    new_trip_id = execute(
        """INSERT INTO trips (user_id, name, start_date, end_date, description, cover_photo)
           VALUES (?,?,?,?,?,?)""",
        (current_user()["id"], trip["name"] + " (copy)", trip["start_date"], trip["end_date"],
         trip["description"], trip["cover_photo"]),
    )
    for stop in get_stops(trip["id"]):
        new_stop_id = execute(
            "INSERT INTO trip_stops (trip_id, city_id, start_date, end_date, order_index) VALUES (?,?,?,?,?)",
            (new_trip_id, stop["city_id"], stop["start_date"], stop["end_date"], stop["order_index"]),
        )
        for act in get_stop_activities(stop["id"]):
            execute(
                "INSERT INTO stop_activities (stop_id, activity_id, scheduled_date) VALUES (?,?,?)",
                (new_stop_id, act["activity_id"], act["scheduled_date"]),
            )
    flash("Trip copied to your account — customize it however you like.", "success")
    return redirect(url_for("itinerary_builder", trip_id=new_trip_id))


# ------------------------------------------------------------- city / activity search --
@app.route("/cities")
@login_required
def city_search():
    q = request.args.get("q", "").strip()
    region = request.args.get("region", "")
    sql = "SELECT * FROM cities WHERE 1=1"
    args = []
    if q:
        sql += " AND (name LIKE ? OR country LIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    if region:
        sql += " AND region = ?"
        args.append(region)
    sql += " ORDER BY popularity DESC"
    cities = query(sql, args)
    regions = [r["region"] for r in query("SELECT DISTINCT region FROM cities ORDER BY region")]
    user_trips = query("SELECT id, name FROM trips WHERE user_id = ? ORDER BY start_date DESC",
                        (current_user()["id"],))
    return render_template("city_search.html", cities=cities, regions=regions,
                            q=q, region=region, user_trips=user_trips)


@app.route("/trips/<int:trip_id>/activities")
@login_required
def activity_search(trip_id):
    trip = trip_owned_or_404(trip_id, current_user()["id"])
    stops = get_stops(trip_id)
    stop_id = request.args.get("stop_id", type=int)
    act_type = request.args.get("type", "")
    max_cost = request.args.get("max_cost", type=int)

    activities = []
    if stop_id:
        stop = next((s for s in stops if s["id"] == stop_id), None)
        if stop:
            sql = "SELECT * FROM activities WHERE city_id = ?"
            args = [stop["city_id"]]
            if act_type:
                sql += " AND type = ?"
                args.append(act_type)
            if max_cost is not None:
                sql += " AND cost <= ?"
                args.append(max_cost)
            sql += " ORDER BY cost ASC"
            activities = query(sql, args)
    types = [r["type"] for r in query("SELECT DISTINCT type FROM activities ORDER BY type")]
    return render_template("activity_search.html", trip=trip, stops=stops, activities=activities,
                            stop_id=stop_id, act_type=act_type, max_cost=max_cost, types=types)


# ----------------------------------------------------------------------- profile --
@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = current_user()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        new_password = request.form.get("new_password", "")

        error = None
        if not name or not email:
            error = "Name and email are required."
        else:
            existing = query("SELECT id FROM users WHERE email = ? AND id != ?", (email, user["id"]), one=True)
            if existing:
                error = "That email is already in use."

        if error:
            flash(error, "error")
            return render_template("profile.html", user=user)

        if new_password:
            if len(new_password) < 6:
                flash("New password must be at least 6 characters.", "error")
                return render_template("profile.html", user=user)
            execute("UPDATE users SET name=?, email=?, password_hash=? WHERE id=?",
                    (name, email, generate_password_hash(new_password), user["id"]))
        else:
            execute("UPDATE users SET name=?, email=? WHERE id=?", (name, email, user["id"]))

        flash("Profile updated.", "success")
        return redirect(url_for("profile"))
    return render_template("profile.html", user=user)


@app.route("/profile/delete", methods=["POST"])
@login_required
def delete_account():
    execute("DELETE FROM users WHERE id = ?", (current_user()["id"],))
    session.clear()
    flash("Your account has been deleted.", "success")
    return redirect(url_for("login"))


# ------------------------------------------------------------------------- admin --
@app.route("/admin")
@admin_required
def admin_dashboard():
    total_users = query("SELECT COUNT(*) AS c FROM users", one=True)["c"]
    total_trips = query("SELECT COUNT(*) AS c FROM trips", one=True)["c"]
    top_cities = query(
        """SELECT cities.name, cities.country, COUNT(trip_stops.id) AS uses
           FROM trip_stops JOIN cities ON cities.id = trip_stops.city_id
           GROUP BY cities.id ORDER BY uses DESC LIMIT 8"""
    )
    top_activities = query(
        """SELECT activities.name, COUNT(stop_activities.id) AS uses
           FROM stop_activities JOIN activities ON activities.id = stop_activities.activity_id
           GROUP BY activities.id ORDER BY uses DESC LIMIT 8"""
    )
    recent_users = query("SELECT name, email, created_at FROM users ORDER BY created_at DESC LIMIT 8")
    return render_template("admin.html", total_users=total_users, total_trips=total_trips,
                            top_cities=top_cities, top_activities=top_activities,
                            recent_users=recent_users)


# ---------------------------------------------------------------- error pages --
@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, message="That page doesn't exist."), 404


@app.errorhandler(403)
def forbidden(e):
    return render_template("error.html", code=403, message="You don't have access to that page."), 403


if __name__ == "__main__":
    if not os.path.exists(DB_PATH):
        print("No database found — run `python seed.py` first.")
    app.run(debug=True)

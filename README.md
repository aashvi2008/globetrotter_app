# GlobeTrotter — Personalized Travel Planning

A Flask + SQLite implementation of the GlobeTrotter hackathon problem statement:
create multi-city trips, build day-wise itineraries, discover cities and activities,
see automatic budget breakdowns, view a calendar/timeline, and share trips publicly.

## Stack
- **Backend:** Python 3, Flask (server-rendered, no JS framework required)
- **Database:** SQLite (relational schema in `schema.sql`)
- **Auth:** Session-based, salted password hashes (Werkzeug)
- **Frontend:** Jinja2 templates + a single stylesheet (`static/style.css`)

## Setup

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

python seed.py                  # creates globetrotter.db with demo cities/activities/users
python app.py                   # runs on http://127.0.0.1:5000
```

Demo logins (created by `seed.py`):
| Role  | Email                       | Password  |
|-------|------------------------------|-----------|
| User  | demo@globetrotter.app        | demo1234  |
| Admin | admin@globetrotter.app       | admin123  |

## Screens implemented (maps to the problem statement)

1. **Login / Signup** — `/login`, `/signup`, `/forgot-password`
2. **Dashboard** — `/dashboard`: recent trips, recommended cities, budget highlight
3. **Create Trip** — `/trips/new`: name, dates, description, cover photo URL
4. **My Trips** — `/trips`: cards with date range, stop count, edit/view/delete
5. **Itinerary Builder** — `/trips/<id>`: add stops (city + dates), reorder, add/remove activities
6. **Itinerary View** — `/trips/<id>/view`: grouped-by-city read view
7. **City Search** — `/cities`: search + filter by region, add city straight to a trip
8. **Activity Search** — `/trips/<id>/activities`: filter by type/cost per stop, add to itinerary
9. **Trip Budget & Cost Breakdown** — `/trips/<id>/budget`: accommodation/activities/transport
   split, per-city table, average cost/day, over-budget flag
10. **Trip Calendar / Timeline** — `/trips/<id>/calendar`: day-by-day view of cities + activities
11. **Shared/Public Itinerary** — `/trips/<id>/share` to generate a link, `/shared/<slug>` public
    read-only page with a "Copy Trip" action
12. **Profile / Settings** — `/profile`: edit name/email/password, delete account
13. **Admin / Analytics** — `/admin` (admin-only): user & trip counts, top cities/activities,
    recent signups

## Data model

```
users(id, name, email, password_hash, is_admin, created_at)
cities(id, name, country, region, cost_index, popularity, image_url)
activities(id, city_id, name, type, cost, duration_hours, description)
trips(id, user_id, name, start_date, end_date, description, cover_photo, share_slug, is_public, created_at)
trip_stops(id, trip_id, city_id, start_date, end_date, order_index)
stop_activities(id, stop_id, activity_id, scheduled_date, notes)
```

Budget is computed on the fly from `trip_stops` (nights × city cost index for accommodation),
`stop_activities` (summed activity cost), and a flat per-hop transport estimate — no separate
budget table needed.

## Notes / next steps for a production version
- Cover photos are stored as a URL string for simplicity; swap in real file upload +
  object storage (S3, etc.) for production.
- Transport cost is a flat per-hop placeholder — a real version would call a flights/train API.
- Add rate limiting and CSRF tokens (Flask-WTF) before deploying publicly.

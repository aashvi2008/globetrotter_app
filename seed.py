"""Seeds the database with demo cities, activities, and an admin user."""
import sqlite3
from werkzeug.security import generate_password_hash

DB_PATH = "globetrotter.db"

CITIES = [
    # name, country, region, cost_index($/day), popularity(1-100), image_url
    ("Paris", "France", "Europe", 140, 95, "https://images.unsplash.com/photo-1502602898output=paris"),
    ("Rome", "Italy", "Europe", 120, 90, ""),
    ("Barcelona", "Spain", "Europe", 110, 88, ""),
    ("Amsterdam", "Netherlands", "Europe", 130, 82, ""),
    ("Tokyo", "Japan", "Asia", 150, 92, ""),
    ("Bangkok", "Thailand", "Asia", 55, 85, ""),
    ("Bali", "Indonesia", "Asia", 60, 89, ""),
    ("Goa", "India", "Asia", 40, 78, ""),
    ("Jaipur", "India", "Asia", 35, 74, ""),
    ("Dubai", "UAE", "Middle East", 160, 87, ""),
    ("New York", "USA", "North America", 210, 93, ""),
    ("Mexico City", "Mexico", "North America", 70, 76, ""),
    ("Cape Town", "South Africa", "Africa", 65, 72, ""),
    ("Marrakech", "Morocco", "Africa", 50, 70, ""),
    ("Sydney", "Australia", "Oceania", 180, 80, ""),
    ("Queenstown", "New Zealand", "Oceania", 150, 68, ""),
    ("Rio de Janeiro", "Brazil", "South America", 75, 77, ""),
    ("Reykjavik", "Iceland", "Europe", 170, 66, ""),
    ("Prague", "Czech Republic", "Europe", 80, 79, ""),
    ("Istanbul", "Turkey", "Europe", 65, 83, ""),
]

# (city_name, activity_name, type, cost, duration_hours, description)
ACTIVITIES = [
    ("Paris", "Louvre Museum Tour", "culture", 25, 3, "Guided walk through the world's largest art museum."),
    ("Paris", "Seine River Dinner Cruise", "food", 90, 2.5, "Evening cruise past the Eiffel Tower with a 3-course meal."),
    ("Paris", "Montmartre Walking Tour", "sightseeing", 20, 2, "Explore the artist quarter and Sacre-Coeur."),
    ("Rome", "Colosseum & Forum Tour", "culture", 35, 3, "Skip-the-line tour of ancient Rome's icons."),
    ("Rome", "Pasta Making Class", "food", 60, 3, "Hands-on pasta and tiramisu class with a local chef."),
    ("Rome", "Vatican Museums Tour", "culture", 40, 4, "See the Sistine Chapel and St. Peter's Basilica."),
    ("Barcelona", "Sagrada Familia Visit", "sightseeing", 30, 2, "Timed entry to Gaudi's unfinished masterpiece."),
    ("Barcelona", "Tapas Crawl", "food", 55, 3, "Sample tapas and wine across the Gothic Quarter."),
    ("Amsterdam", "Canal Boat Tour", "sightseeing", 20, 1.5, "See the city's canal ring from the water."),
    ("Amsterdam", "Van Gogh Museum", "culture", 22, 2, "The world's largest Van Gogh collection."),
    ("Tokyo", "Tsukiji Outer Market Food Tour", "food", 70, 3, "Street-food tasting tour with a local guide."),
    ("Tokyo", "TeamLab Planets", "sightseeing", 35, 2, "Immersive digital art museum."),
    ("Tokyo", "Mt. Fuji Day Trip", "adventure", 110, 9, "Full-day trip to the Fuji Five Lakes region."),
    ("Bangkok", "Grand Palace Tour", "culture", 25, 3, "Guided tour of Thailand's royal complex."),
    ("Bangkok", "Street Food Night Tour", "food", 35, 3, "Tuk-tuk food crawl through local markets."),
    ("Bali", "Ubud Rice Terrace Trek", "adventure", 20, 3, "Guided walk through the Tegalalang terraces."),
    ("Bali", "Surf Lesson at Kuta Beach", "adventure", 30, 2, "Beginner-friendly surf lesson with equipment."),
    ("Goa", "Spice Plantation Tour", "sightseeing", 15, 3, "Walk through a working spice farm with lunch."),
    ("Goa", "Sunset Beach Cruise", "relaxation", 25, 2, "Catamaran cruise along the Goan coastline."),
    ("Jaipur", "Amber Fort Tour", "culture", 18, 3, "Explore the hilltop fort with a local historian."),
    ("Jaipur", "Old City Bazaar Walk", "sightseeing", 12, 2, "Wander the Pink City's markets and gates."),
    ("Dubai", "Desert Safari & BBQ", "adventure", 80, 5, "Dune bashing, camel ride, and a desert dinner."),
    ("Dubai", "Burj Khalifa Observation Deck", "sightseeing", 45, 1.5, "Views from the world's tallest building."),
    ("New York", "Broadway Show", "culture", 130, 2.5, "Ticket to a top-rated Broadway production."),
    ("New York", "Statue of Liberty & Ellis Island", "sightseeing", 30, 4, "Ferry tour of NYC harbor's iconic sites."),
    ("Mexico City", "Teotihuacan Pyramids Trip", "sightseeing", 45, 6, "Day trip to the ancient pyramid complex."),
    ("Cape Town", "Table Mountain Cable Car", "sightseeing", 25, 2, "Ride to the summit for panoramic views."),
    ("Marrakech", "Medina & Souks Tour", "culture", 20, 3, "Guided walk through the old city markets."),
    ("Sydney", "Bondi to Coogee Coastal Walk", "relaxation", 0, 3, "Scenic free walk along Sydney's coastline."),
    ("Reykjavik", "Golden Circle Tour", "sightseeing", 90, 8, "Geysers, waterfalls, and Thingvellir National Park."),
    ("Prague", "Old Town Walking Tour", "sightseeing", 15, 2, "Astronomical Clock, Charles Bridge, and more."),
    ("Istanbul", "Bosphorus Sunset Cruise", "relaxation", 30, 2, "Cruise between Europe and Asia at sunset."),
]


def seed():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(open("schema.sql").read())
    cur = conn.cursor()

    cur.execute(
        "INSERT INTO users (name, email, password_hash, is_admin) VALUES (?,?,?,1)",
        ("Admin", "admin@globetrotter.app", generate_password_hash("admin123")),
    )
    cur.execute(
        "INSERT INTO users (name, email, password_hash, is_admin) VALUES (?,?,?,0)",
        ("Demo Traveler", "demo@globetrotter.app", generate_password_hash("demo1234")),
    )

    city_ids = {}
    for name, country, region, cost_index, popularity, image_url in CITIES:
        cur.execute(
            "INSERT INTO cities (name,country,region,cost_index,popularity,image_url) VALUES (?,?,?,?,?,?)",
            (name, country, region, cost_index, popularity, image_url),
        )
        city_ids[name] = cur.lastrowid

    for city_name, act_name, act_type, cost, duration, desc in ACTIVITIES:
        cur.execute(
            "INSERT INTO activities (city_id,name,type,cost,duration_hours,description) VALUES (?,?,?,?,?,?)",
            (city_ids[city_name], act_name, act_type, cost, duration, desc),
        )

    conn.commit()
    conn.close()
    print(f"Seeded {len(CITIES)} cities and {len(ACTIVITIES)} activities.")
    print("Admin login: admin@globetrotter.app / admin123")
    print("Demo login:  demo@globetrotter.app / demo1234")


if __name__ == "__main__":
    seed()

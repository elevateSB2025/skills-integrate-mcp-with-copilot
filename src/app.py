"""
High School Management System API

A super simple FastAPI application that allows students to view and sign up
for extracurricular activities at Mergington High School.
"""

import sqlite3
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
import os

app = FastAPI(title="Mergington High School API",
              description="API for viewing and signing up for extracurricular activities")

# Mount the static files directory
current_dir = Path(__file__).parent
app.mount("/static", StaticFiles(directory=os.path.join(current_dir, "static")), name="static")

DB_PATH = current_dir / "activities.db"

INITIAL_ACTIVITIES = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"]
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"]
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"]
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"]
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"]
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"]
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"]
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"]
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"]
    }
}


def get_db_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_db_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS activities (
                name TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                schedule TEXT NOT NULL,
                max_participants INTEGER NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS participants (
                activity_name TEXT NOT NULL,
                email TEXT NOT NULL,
                PRIMARY KEY (activity_name, email),
                FOREIGN KEY (activity_name) REFERENCES activities(name) ON DELETE CASCADE
            )
            """
        )

        existing = connection.execute("SELECT COUNT(*) FROM activities").fetchone()[0]
        if existing == 0:
            for name, details in INITIAL_ACTIVITIES.items():
                connection.execute(
                    "INSERT INTO activities (name, description, schedule, max_participants) VALUES (?, ?, ?, ?)",
                    (name, details["description"], details["schedule"], details["max_participants"]),
                )
                for email in details["participants"]:
                    connection.execute(
                        "INSERT INTO participants (activity_name, email) VALUES (?, ?)",
                        (name, email),
                    )


def load_activity_row(activity_row):
    with get_db_connection() as connection:
        participants = connection.execute(
            "SELECT email FROM participants WHERE activity_name = ? ORDER BY email",
            (activity_row["name"],),
        ).fetchall()

    return {
        "description": activity_row["description"],
        "schedule": activity_row["schedule"],
        "max_participants": activity_row["max_participants"],
        "participants": [participant["email"] for participant in participants],
    }


def get_activity(activity_name: str):
    with get_db_connection() as connection:
        row = connection.execute(
            "SELECT * FROM activities WHERE name = ?",
            (activity_name,),
        ).fetchone()

    return row


@app.on_event("startup")
def startup_event():
    initialize_database()


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities():
    activities = {}
    with get_db_connection() as connection:
        rows = connection.execute("SELECT * FROM activities ORDER BY name").fetchall()
        for row in rows:
            activities[row["name"]] = load_activity_row(row)

    return activities


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(activity_name: str, email: str):
    """Sign up a student for an activity"""
    row = get_activity(activity_name)
    if row is None:
        raise HTTPException(status_code=404, detail="Activity not found")

    participants = []
    with get_db_connection() as connection:
        participants = [p["email"] for p in connection.execute(
            "SELECT email FROM participants WHERE activity_name = ? ORDER BY email",
            (activity_name,),
        ).fetchall()]

    if email in participants:
        raise HTTPException(
            status_code=400,
            detail="Student is already signed up"
        )

    if len(participants) >= row["max_participants"]:
        raise HTTPException(
            status_code=400,
            detail="Activity is already at maximum capacity"
        )

    with get_db_connection() as connection:
        connection.execute(
            "INSERT INTO participants (activity_name, email) VALUES (?, ?)",
            (activity_name, email),
        )

    return {"message": f"Signed up {email} for {activity_name}"}


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(activity_name: str, email: str):
    """Unregister a student from an activity"""
    row = get_activity(activity_name)
    if row is None:
        raise HTTPException(status_code=404, detail="Activity not found")

    with get_db_connection() as connection:
        participant = connection.execute(
            "SELECT email FROM participants WHERE activity_name = ? AND email = ?",
            (activity_name, email),
        ).fetchone()

        if participant is None:
            raise HTTPException(
                status_code=400,
                detail="Student is not signed up for this activity"
            )

        connection.execute(
            "DELETE FROM participants WHERE activity_name = ? AND email = ?",
            (activity_name, email),
        )

    return {"message": f"Unregistered {email} from {activity_name}"}

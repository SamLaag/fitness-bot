import sqlite3
from datetime import datetime, date
from contextlib import contextmanager

DB_PATH = "fitness.db"

@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def init_db():
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS meals (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL,
                logged_at   TEXT    NOT NULL,
                description TEXT    NOT NULL,
                calories    INTEGER,
                protein_g   REAL,
                carbs_g     REAL,
                fat_g       REAL,
                raw_message TEXT
            );

            CREATE TABLE IF NOT EXISTS workouts (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL,
                logged_at   TEXT    NOT NULL,
                description TEXT    NOT NULL,
                duration_min INTEGER,
                muscle_groups TEXT,
                exercises   TEXT,
                raw_message TEXT
            );

            CREATE TABLE IF NOT EXISTS body_stats (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL,
                logged_at  TEXT    NOT NULL,
                weight_kg  REAL,
                notes      TEXT
            );

            CREATE TABLE IF NOT EXISTS users (
                user_id    INTEGER PRIMARY KEY,
                username   TEXT,
                first_name TEXT,
                reminders  INTEGER DEFAULT 1,
                created_at TEXT    NOT NULL
            );
        """)
    print("✅ Database initialised")

# ── Users ──────────────────────────────────────────────────────────────────

def upsert_user(user_id: int, username: str, first_name: str):
    with get_db() as conn:
        conn.execute("""
            INSERT INTO users (user_id, username, first_name, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, first_name=excluded.first_name
        """, (user_id, username, first_name, datetime.now().isoformat()))

def get_user(user_id: int):
    with get_db() as conn:
        return conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()

def get_all_users_with_reminders():
    with get_db() as conn:
        return conn.execute("SELECT user_id, first_name FROM users WHERE reminders = 1").fetchall()

# ── Meals ──────────────────────────────────────────────────────────────────

def log_meal(user_id: int, description: str, calories: int, protein: float,
             carbs: float, fat: float, raw_message: str):
    with get_db() as conn:
        conn.execute("""
            INSERT INTO meals (user_id, logged_at, description, calories, protein_g, carbs_g, fat_g, raw_message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, datetime.now().isoformat(), description, calories, protein, carbs, fat, raw_message))

def get_meals_today(user_id: int):
    today = date.today().isoformat()
    with get_db() as conn:
        return conn.execute("""
            SELECT * FROM meals WHERE user_id = ? AND date(logged_at) = ?
            ORDER BY logged_at ASC
        """, (user_id, today)).fetchall()

def get_meals_this_week(user_id: int):
    with get_db() as conn:
        return conn.execute("""
            SELECT * FROM meals WHERE user_id = ?
            AND date(logged_at) >= date('now', '-6 days')
            ORDER BY logged_at DESC
        """, (user_id,)).fetchall()

# ── Workouts ───────────────────────────────────────────────────────────────

def log_workout(user_id: int, description: str, duration_min: int,
                muscle_groups: str, exercises: str, raw_message: str):
    with get_db() as conn:
        conn.execute("""
            INSERT INTO workouts (user_id, logged_at, description, duration_min, muscle_groups, exercises, raw_message)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, datetime.now().isoformat(), description, duration_min, muscle_groups, exercises, raw_message))

def get_workouts_this_week(user_id: int):
    with get_db() as conn:
        return conn.execute("""
            SELECT * FROM workouts WHERE user_id = ?
            AND date(logged_at) >= date('now', '-6 days')
            ORDER BY logged_at DESC
        """, (user_id,)).fetchall()

def get_workouts_today(user_id: int):
    today = date.today().isoformat()
    with get_db() as conn:
        return conn.execute("""
            SELECT * FROM workouts WHERE user_id = ? AND date(logged_at) = ?
        """, (user_id, today)).fetchall()

# ── Body stats ─────────────────────────────────────────────────────────────

def log_weight(user_id: int, weight_kg: float, notes: str = ""):
    with get_db() as conn:
        conn.execute("""
            INSERT INTO body_stats (user_id, logged_at, weight_kg, notes)
            VALUES (?, ?, ?, ?)
        """, (user_id, datetime.now().isoformat(), weight_kg, notes))

def get_weight_history(user_id: int, days: int = 30):
    with get_db() as conn:
        return conn.execute("""
            SELECT * FROM body_stats WHERE user_id = ?
            AND date(logged_at) >= date('now', ? || ' days')
            ORDER BY logged_at ASC
        """, (user_id, f"-{days}")).fetchall()

# ── Summary helpers ────────────────────────────────────────────────────────

def get_daily_totals(user_id: int, target_date: str = None):
    """Returns calorie + macro totals for a given date (defaults to today)."""
    if not target_date:
        target_date = date.today().isoformat()
    with get_db() as conn:
        row = conn.execute("""
            SELECT
                COUNT(*)        AS meal_count,
                SUM(calories)   AS total_calories,
                SUM(protein_g)  AS total_protein,
                SUM(carbs_g)    AS total_carbs,
                SUM(fat_g)      AS total_fat
            FROM meals WHERE user_id = ? AND date(logged_at) = ?
        """, (user_id, target_date)).fetchone()
    return dict(row) if row else {}

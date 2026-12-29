
import sqlite3
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_PATH = os.environ.get(
    "DATABASE_PATH",
    os.path.join(os.path.dirname(__file__), "database.db")
)

USE_SQLITE = os.environ.get("USE_SQLITE", "").lower() == "true"


class CursorAdapter:
    def __init__(self, cursor):
        self.cursor = cursor

    def execute(self, query, params=()):
        # Convert SQLite table-existence query to PostgreSQL
        if "sqlite_master" in query:
            query = """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                AND table_name = LOWER(%s)
            """
            params = (params[0],)

        # Convert SQLite placeholders to PostgreSQL placeholders
        query = query.replace("?", "%s")

        self.cursor.execute(query, params)
        return self

    def fetchone(self):
        return self.cursor.fetchone()

    def fetchall(self):
        return self.cursor.fetchall()

    def close(self):
        self.cursor.close()


class ConnectionAdapter:
    def __init__(self, connection):
        self.connection = connection

    def cursor(self):
        return CursorAdapter(self.connection.cursor())

    def execute(self, query, params=()):
        if query.strip().upper().startswith("PRAGMA"):
            return self.cursor()

        cursor = self.connection.cursor()
        cursor.execute(query.replace("?", "%s"), params)
        return CursorAdapter(cursor)

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()


def get_db_connection():

    if USE_SQLITE or not os.environ.get("DATABASE_URL"):
        return sqlite3.connect(DATABASE_PATH)

    import psycopg

    connection = psycopg.connect(
        os.environ["DATABASE_URL"]
    )

    return ConnectionAdapter(connection)


def create_database():

    # Neon tables have already been created.
    # Do not recreate them during deployment.
    if not USE_SQLITE and os.environ.get("DATABASE_URL"):
        print("Using existing Neon PostgreSQL database.")
        return

    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Admin (
        admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Website (
        website_id INTEGER PRIMARY KEY AUTOINCREMENT,
        website_name TEXT NOT NULL,
        website_url TEXT NOT NULL,
        added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        admin_id INTEGER,
        FOREIGN KEY (admin_id) REFERENCES Admin(admin_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Assessment (
        assessment_id INTEGER PRIMARY KEY AUTOINCREMENT,
        website_id INTEGER,
        status_code INTEGER,
        availability TEXT,
        response_time REAL,
        broken_links INTEGER DEFAULT 0,
        functional_result TEXT,
        quality_score REAL,
        assessment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (website_id) REFERENCES Website(website_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Monitoring (
        monitoring_id INTEGER PRIMARY KEY AUTOINCREMENT,
        website_id INTEGER,
        status TEXT,
        response_time REAL,
        checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (website_id) REFERENCES Website(website_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Notification (
        notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
        admin_id INTEGER,
        website_id INTEGER,
        message TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        is_read INTEGER DEFAULT 0,
        FOREIGN KEY (admin_id) REFERENCES Admin(admin_id),
        FOREIGN KEY (website_id) REFERENCES Website(website_id)
    )
    """)

    connection.commit()
    connection.close()

    print("SQLite database and tables created successfully!")


if __name__ == "__main__":
    create_database()

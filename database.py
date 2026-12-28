
import sqlite3
import os

# Database path
DATABASE_PATH = os.environ.get(
    "DATABASE_PATH",
    os.path.join(os.path.dirname(__file__), "database.db")
)


def get_db_connection():
    return sqlite3.connect(DATABASE_PATH)


def create_database():

    connection = get_db_connection()
    cursor = connection.cursor()

    # Admin Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Admin (
        admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Website Table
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

    # Assessment Table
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

    # Monitoring Table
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

    # Notification Table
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

    print("Database and tables created successfully!")


if __name__ == "__main__":
    create_database()

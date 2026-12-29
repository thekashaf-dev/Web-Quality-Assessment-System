
import os
import sqlite3

import psycopg
from psycopg import sql
from dotenv import load_dotenv

load_dotenv()

DATABASE_PATH = os.environ.get(
    "DATABASE_PATH",
    os.path.join(os.path.dirname(__file__), "database.db")
)

DATABASE_URL = os.environ.get("DATABASE_URL")

# Parent tables must be migrated before dependent tables.
TABLES = {
    "admin": [
        "admin_id",
        "username",
        "email",
        "password_hash",
        "created_at"
    ],
    "website": [
        "website_id",
        "website_name",
        "website_url",
        "added_at",
        "admin_id"
    ],
    "assessment": [
        "assessment_id",
        "website_id",
        "status_code",
        "availability",
        "response_time",
        "broken_links",
        "functional_result",
        "quality_score",
        "assessment_date"
    ],
    "monitoring": [
        "monitoring_id",
        "website_id",
        "status",
        "response_time",
        "checked_at"
    ],
    "notification": [
        "notification_id",
        "admin_id",
        "website_id",
        "message",
        "created_at",
        "is_read"
    ]
}


def migrate_data():

    if not DATABASE_URL:
        raise ValueError(
            "DATABASE_URL missing. Check your .env file."
        )

    if not os.path.exists(DATABASE_PATH):
        raise FileNotFoundError(
            f"SQLite database not found: {DATABASE_PATH}"
        )

    source = sqlite3.connect(DATABASE_PATH)
    source.row_factory = sqlite3.Row

    try:
        with psycopg.connect(DATABASE_URL) as target:

            # Safety check: refuse to overwrite existing data.
            for table in TABLES:
                result = target.execute(
                    sql.SQL("SELECT COUNT(*) FROM {}").format(
                        sql.Identifier(table)
                    )
                ).fetchone()

                if result[0] > 0:
                    raise RuntimeError(
                        f"Neon table '{table}' already contains data. "
                        "Migration stopped to prevent duplicates."
                    )

            migrated_counts = {}

            # Copy records in foreign-key order.
            for table, columns in TABLES.items():

                rows = source.execute(
                    f"SELECT * FROM {table}"
                ).fetchall()

                if not rows:
                    migrated_counts[table] = 0
                    continue

                insert_query = sql.SQL(
                    "INSERT INTO {} ({}) VALUES ({})"
                ).format(
                    sql.Identifier(table),
                    sql.SQL(", ").join(
                        sql.Identifier(column)
                        for column in columns
                    ),
                    sql.SQL(", ").join(
                        sql.Placeholder() for _ in columns
                    )
                )

                values = [
                    tuple(row[column] for column in columns)
                    for row in rows
                ]

                target.cursor().executemany(
                    insert_query,
                    values
                )

                migrated_counts[table] = len(rows)

            # Reset generated ID sequences after preserving IDs.
            for table, columns in TABLES.items():

                id_column = columns[0]

                target.execute(
                    """
                    SELECT setval(
                        pg_get_serial_sequence(%s, %s),
                        COALESCE(
                            (SELECT MAX(id_value)
                             FROM (
                                 SELECT {id_column} AS id_value
                                 FROM {table_name}
                             ) AS ids),
                            1
                        ),
                        EXISTS(
                            SELECT 1 FROM {table_name}
                        )
                    )
                    """.format(
                        id_column=id_column,
                        table_name=table
                    ),
                    (table, id_column)
                )

        print("\nMigration completed successfully!")
        print("--------------------------------")

        for table, count in migrated_counts.items():
            print(f"{table}: {count} records copied")

        print("--------------------------------")
        print("Your original SQLite database remains unchanged.")

    finally:
        source.close()


if __name__ == "__main__":

    try:
        migrate_data()

    except Exception as error:
        print("\nMigration stopped!")
        print("Reason:", error)

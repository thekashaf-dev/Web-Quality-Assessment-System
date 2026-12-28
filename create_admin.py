
import sqlite3
from getpass import getpass
from werkzeug.security import generate_password_hash

def create_admin():

    username = input("Enter admin username: ")
    email = input("Enter admin email: ")
    password = getpass("Create admin password: ")

    if not username.strip() or not email.strip() or len(password) < 8:
        print("Enter valid details. Password must have at least 8 characters.")
        return

    hashed_password = generate_password_hash(password)

    connection = sqlite3.connect("database.db")
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO Admin (username, email, password_hash)
            VALUES (?, ?, ?)
        """, (username, email, hashed_password))

        connection.commit()
        print("Admin account created successfully!")

    except sqlite3.IntegrityError:
        print("This email is already registered.")

    finally:
        connection.close()


if __name__ == "__main__":
    create_admin()

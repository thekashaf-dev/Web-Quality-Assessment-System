
import sqlite3
from getpass import getpass
from werkzeug.security import generate_password_hash

email = input("Enter your admin email: ")
new_password = getpass("Enter your new password: ")

if len(new_password) < 8:
    print("Password must be at least 8 characters.")
else:
    connection = sqlite3.connect("database.db")
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE Admin
        SET password_hash = ?
        WHERE email = ?
    """, (generate_password_hash(new_password), email))

    connection.commit()

    if cursor.rowcount == 1:
        print("Admin password changed successfully!")
    else:
        print("Admin email not found.")

    connection.close()

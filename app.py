
from flask import Flask, render_template, request, redirect, session, url_for
from database import create_database, get_db_connection
import sqlite3
import requests
import time

from werkzeug.security import check_password_hash
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse


app = Flask(__name__)
app.secret_key = "change-this-to-a-random-secret-key"

create_database()


# Database connection
def get_connection():
    connection = get_db_connection()
    connection.execute("PRAGMA foreign_keys = ON")
    return connection

# Check whether a database table exists
def table_exists(cursor, table_name):
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type = 'table' AND name = ?
    """, (table_name,))
    return cursor.fetchone() is not None


# Validate website URL
def valid_url(website_url):
    try:
        parsed_url = urlparse(website_url)

        return (
            parsed_url.scheme in ("http", "https")
            and bool(parsed_url.netloc)
            and bool(parsed_url.hostname)
        )
    except ValueError:
        return False


# Check Broken Links
def check_broken_links(website_url):
    broken_links = []

    try:
        response = requests.get(website_url, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        links = soup.find_all("a", href=True)

        for link in links[:30]:
            href = link.get("href", "").strip()

            if not href:
                continue

            target_url = urljoin(website_url, href)

            # Check only links from the same website
            if urlparse(target_url).netloc != urlparse(website_url).netloc:
                continue

            try:
                result = requests.get(target_url, timeout=5)

                if result.status_code >= 400:
                    broken_links.append(target_url)

            except requests.RequestException:
                broken_links.append(target_url)

    except requests.RequestException:
        return broken_links

    return broken_links


# Basic Functional Testing
def check_functionality(website_url):
    try:
        response = requests.get(website_url, timeout=10)

        if response.status_code == 200:
            soup = BeautifulSoup(response.text, "html.parser")
            title = soup.find("title")

            if title and title.get_text(strip=True):
                return "Passed"

            return "Failed: Page title missing"

        return "Failed: Website not responding correctly"

    except requests.RequestException:
        return "Failed: Connection error"


# Home Page
@app.route("/")
def home():
    return render_template("index.html")


# Admin Login
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"].strip()
        password = request.form["password"]

        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT * FROM Admin
            WHERE email = ?
        """, (email,))

        admin = cursor.fetchone()
        connection.close()

        if admin and check_password_hash(admin[3], password):
            session.clear()
            session["admin_id"] = admin[0]

            return redirect(url_for("dashboard"))

        return render_template(
            "login.html",
            error="Invalid email or password"
        )

    return render_template("login.html")


# Dashboard
@app.route("/dashboard")
def dashboard():

    if "admin_id" not in session:
        return redirect(url_for("login"))

    connection = get_connection()
    cursor = connection.cursor()

    admin_id = session["admin_id"]

    # Total Websites
    cursor.execute("""
        SELECT COUNT(*)
        FROM Website
        WHERE admin_id = ?
    """, (admin_id,))

    total_websites = cursor.fetchone()[0]

    # Total Assessments
    cursor.execute("""
        SELECT COUNT(*)
        FROM Assessment
        JOIN Website
        ON Assessment.website_id = Website.website_id
        WHERE Website.admin_id = ?
    """, (admin_id,))

    total_assessments = cursor.fetchone()[0]

    # Latest Assessment for Each Website
    cursor.execute("""
        SELECT
            Website.website_name,
            Assessment.availability,
            Assessment.status_code,
            Assessment.response_time,
            Assessment.broken_links,
            Assessment.functional_result,
            Assessment.quality_score,
            Assessment.assessment_date

        FROM Website

        LEFT JOIN Assessment
        ON Assessment.assessment_id = (
            SELECT MAX(A.assessment_id)
            FROM Assessment AS A
            WHERE A.website_id = Website.website_id
        )

        WHERE Website.admin_id = ?

        ORDER BY Assessment.assessment_id DESC
    """, (admin_id,))

    latest_assessments = cursor.fetchall()

    # Only websites having assessment records
    assessed_websites = [
        item for item in latest_assessments
        if item[1] is not None
    ]

    # Available Websites
    available_websites = sum(
        1 for item in assessed_websites
        if item[1] == "Available"
    )

    # Unavailable Websites
    unavailable_websites = sum(
        1 for item in assessed_websites
        if item[1] == "Unavailable"
    )

    # Total Broken Links
    total_broken_links = sum(
        item[4] or 0 for item in assessed_websites
    )

    # Average Quality Score
    scores = [
        item[6] for item in assessed_websites
        if item[6] is not None
    ]

    average_quality_score = (
        round(sum(scores) / len(scores), 1)
        if scores else 0
    )

    # Successful and Failed Checks
    successful_checks = available_websites
    failed_checks = unavailable_websites

    # Average Response Time
    response_times = [
        item[3] for item in assessed_websites
        if item[3] is not None
    ]

    avg_response_time = (
        round(sum(response_times) / len(response_times), 2)
        if response_times else 0
    )

    # Recent Assessments
    recent_assessments = [
        (
            item[0],
            item[1],
            item[3],
            item[6],
            item[4],
            item[5]
        )
        for item in assessed_websites[:5]
    ]

    # Monitoring Records (if table exists)
    monitored_websites = 0

    if table_exists(cursor, "Monitoring"):

        cursor.execute("""
            SELECT COUNT(DISTINCT Monitoring.website_id)
            FROM Monitoring
            JOIN Website
            ON Monitoring.website_id = Website.website_id
            WHERE Website.admin_id = ?
        """, (admin_id,))

        monitored_websites = cursor.fetchone()[0]

    connection.close()

    monitoring_status = (
        "Records Available"
        if monitored_websites > 0
        else "Not Started"
    )

    return render_template(
        "dashboard.html",

        total_websites=total_websites,
        total_assessments=total_assessments,

        total_broken_links=total_broken_links,

        available_websites=available_websites,
        unavailable_websites=unavailable_websites,

        average_quality_score=average_quality_score,
        avg_quality_score=average_quality_score,

        successful_checks=successful_checks,
        failed_checks=failed_checks,

        avg_response_time=avg_response_time,

        monitored_websites=monitored_websites,
        monitoring_status=monitoring_status,

        latest_assessments=latest_assessments,
        recent_assessments=recent_assessments
    )


# Logout
@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# Add and View Websites
@app.route("/websites", methods=["GET", "POST"])
def websites():

    if "admin_id" not in session:
        return redirect(url_for("login"))

    message = ""

    connection = get_connection()
    cursor = connection.cursor()

    if request.method == "POST":

        website_name = request.form["website_name"].strip()
        website_url = request.form["website_url"].strip()

        if not website_name:
            message = "Please enter a website name."

        elif not valid_url(website_url):
            message = "Please enter a valid website URL."

        else:
            cursor.execute("""
                INSERT INTO Website
                (website_name, website_url, added_at, admin_id)
                VALUES (?, ?, CURRENT_TIMESTAMP, ?)
            """, (
                website_name,
                website_url,
                session["admin_id"]
            ))

            connection.commit()
            message = "Website added successfully!"

    # Fetch websites and latest assessments
    cursor.execute("""
        SELECT
            Website.website_id,
            Website.website_name,
            Website.website_url,
            Assessment.availability,
            Assessment.status_code,
            Assessment.response_time,
            Assessment.broken_links,
            Assessment.quality_score

        FROM Website

        LEFT JOIN Assessment
        ON Website.website_id = Assessment.website_id
        AND Assessment.assessment_id = (
            SELECT MAX(A.assessment_id)
            FROM Assessment AS A
            WHERE A.website_id = Website.website_id
        )

        WHERE Website.admin_id = ?
    """, (session["admin_id"],))

    websites_list = cursor.fetchall()

    connection.close()

    return render_template(
        "websites.html",
        websites=websites_list,
        message=message
    )


# Check Website
@app.route("/check-website/<int:website_id>", methods=["POST"])
def check_website(website_id):

    if "admin_id" not in session:
        return redirect(url_for("login"))

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT website_url
        FROM Website
        WHERE website_id = ? AND admin_id = ?
    """, (website_id, session["admin_id"]))

    website = cursor.fetchone()

    if not website:
        connection.close()
        return "Website not found.", 404

    website_url = website[0]

    if not valid_url(website_url):
        connection.close()
        return "Invalid website URL.", 400

    # Website Availability and Response Time
    try:

        start_time = time.time()

        response = requests.get(
            website_url,
            timeout=10,
            allow_redirects=True
        )

        response_time = round(time.time() - start_time, 2)

        status_code = response.status_code

        availability = (
            "Available" if response.ok
            else "Unavailable"
        )

    except requests.RequestException:

        response_time = 0
        status_code = 0
        availability = "Unavailable"

    # Broken Links
    broken_links_list = check_broken_links(website_url)

    broken_links_count = len(broken_links_list)

    # Functional Testing
    functional_result = check_functionality(website_url)

    # Quality Score Calculation
    if availability == "Unavailable":

        quality_score = 0

    else:

        quality_score = 100

        quality_score -= min(broken_links_count * 5, 50)

        if response_time > 3:
            quality_score -= 20

        if functional_result != "Passed":
            quality_score -= 20

    quality_score = max(0, quality_score)

    # Save Assessment
    cursor.execute("""
        INSERT INTO Assessment
        (
            website_id,
            status_code,
            availability,
            response_time,
            broken_links,
            functional_result,
            quality_score,
            assessment_date
        )

        VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
    """, (
        website_id,
        status_code,
        availability,
        response_time,
        broken_links_count,
        functional_result,
        quality_score
    ))

    connection.commit()
    connection.close()

    return redirect(url_for("websites"))


# Delete Website
@app.route("/delete-website/<int:website_id>", methods=["POST"])
def delete_website(website_id):

    if "admin_id" not in session:
        return redirect(url_for("login"))

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT website_id
        FROM Website
        WHERE website_id = ? AND admin_id = ?
    """, (website_id, session["admin_id"]))

    website = cursor.fetchone()

    if not website:
        connection.close()
        return "Website not found.", 404

    # Delete related assessment records
    cursor.execute("""
        DELETE FROM Assessment
        WHERE website_id = ?
    """, (website_id,))

    # Delete monitoring records if table exists
    if table_exists(cursor, "Monitoring"):

        cursor.execute("""
            DELETE FROM Monitoring
            WHERE website_id = ?
        """, (website_id,))

    # Delete notification records if table exists
    if table_exists(cursor, "Notification"):

        cursor.execute("""
            DELETE FROM Notification
            WHERE website_id = ?
        """, (website_id,))

    # Delete website
    cursor.execute("""
        DELETE FROM Website
        WHERE website_id = ? AND admin_id = ?
    """, (website_id, session["admin_id"]))

    connection.commit()
    connection.close()

    return redirect(url_for("websites"))


# Edit / Update Website
@app.route("/edit-website/<int:website_id>", methods=["GET", "POST"])
def edit_website(website_id):

    if "admin_id" not in session:
        return redirect(url_for("login"))

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT *
        FROM Website
        WHERE website_id = ? AND admin_id = ?
    """, (website_id, session["admin_id"]))

    website = cursor.fetchone()

    if website is None:
        connection.close()
        return redirect(url_for("websites"))

    if request.method == "POST":

        website_name = request.form["website_name"].strip()
        website_url = request.form["website_url"].strip()

        if not website_name or not valid_url(website_url):

            connection.close()

            return render_template(
                "edit_website.html",
                website=website,
                message="Please enter a valid name and website URL."
            )

        cursor.execute("""
            UPDATE Website
            SET website_name = ?, website_url = ?
            WHERE website_id = ? AND admin_id = ?
        """, (
            website_name,
            website_url,
            website_id,
            session["admin_id"]
        ))

        connection.commit()
        connection.close()

        return redirect(url_for("websites"))

    connection.close()

    return render_template(
        "edit_website.html",
        website=website
    )


# Reports
@app.route("/reports")
def reports():

    if "admin_id" not in session:
        return redirect(url_for("login"))

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            Website.website_name,
            Assessment.availability,
            Assessment.status_code,
            Assessment.response_time,
            Assessment.broken_links,
            Assessment.quality_score,
            Assessment.assessment_date,
            Assessment.functional_result

        FROM Assessment

        JOIN Website
        ON Assessment.website_id = Website.website_id

        WHERE Website.admin_id = ?

        ORDER BY Assessment.assessment_id DESC
    """, (session["admin_id"],))

    reports_list = cursor.fetchall()

    connection.close()

    return render_template(
        "reports.html",
        reports=reports_list
    )


# Run Application
if __name__ == "__main__":
    app.run(debug=False)

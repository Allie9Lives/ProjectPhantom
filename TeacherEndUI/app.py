import hashlib
import json
import re
import sqlite3
from datetime import date
from pathlib import Path

from flask import Flask, Response, abort, jsonify, redirect, render_template, request, url_for
from werkzeug.exceptions import RequestEntityTooLarge

app = Flask(__name__)
app.config["DATABASE"] = str(Path(app.instance_path) / "applications.sqlite3")
MAX_PDF_SIZE = 10 * 1024 * 1024
app.config["MAX_CONTENT_LENGTH"] = MAX_PDF_SIZE + 65536
STUDENT_ORIGINS = ("http://127.0.0.1:3000", "http://localhost:3000")


def database():

    database_path = Path(app.config["DATABASE"])
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row

    connection.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY,
            student_name TEXT NOT NULL,
            student_email TEXT NOT NULL,
            student_id TEXT NOT NULL,
            transfer_institution TEXT NOT NULL,
            equivalent_course TEXT NOT NULL,
            request_date TEXT NOT NULL,
            match_score INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            comments TEXT NOT NULL DEFAULT ''
        )
    """)

    # Add the original sample application if it does not exist yet.
    connection.execute("""
        INSERT OR IGNORE INTO applications (
            id,
            student_name,
            student_email,
            student_id,
            transfer_institution,
            equivalent_course,
            request_date,
            match_score
        )
        VALUES (
            1,
            'John Doe',
            'john@email.com',
            '123456',
            'Example College',
            'MAT 272',
            '09/17/2026',
            100
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS application_syllabi (
            application_id INTEGER PRIMARY KEY REFERENCES applications(id),
            current_course TEXT NOT NULL,
            pdf BLOB NOT NULL
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS transient_submissions (
            submission_key TEXT PRIMARY KEY,
            application_id INTEGER NOT NULL REFERENCES applications(id)
        )
    """)

    connection.commit()

    return connection


@app.route("/")
def dashboard():

    folder = request.args.get("folder", "all")

    if folder not in ("all", "pending", "reviewed"):
        abort(400)

    connection = database()

    try:
        application_rows = connection.execute(
            "SELECT * FROM applications ORDER BY id DESC"
        ).fetchall()

    finally:
        connection.close()

    applications = []
    visible_applications = []
    pending_count = 0
    reviewed_count = 0

    for row in application_rows:
        application = dict(row)
        applications.append(application)

        if application["status"] == "pending":
            pending_count += 1

        else:
            reviewed_count += 1

        if folder == "all":
            visible_applications.append(application)

        elif folder == "pending":
            if application["status"] == "pending":
                visible_applications.append(application)

        elif folder == "reviewed":
            if application["status"] != "pending":
                visible_applications.append(application)

    return render_template(
        "dashboard.html",
        applications=visible_applications,
        folder=folder,
        total_count=len(applications),
        pending_count=pending_count,
        reviewed_count=reviewed_count
    )


@app.route("/review", methods=["GET", "POST"])
def reviewer():

    return review_application(1)


@app.route("/applications/<int:application_id>", methods=["GET", "POST"])
def review_application(application_id):

    message = None
    connection = database()

    try:
        application = connection.execute(
            """
            SELECT applications.*, application_syllabi.current_course
            FROM applications
            LEFT JOIN application_syllabi ON application_syllabi.application_id = applications.id
            WHERE applications.id = ?
            """,
            (application_id,)
        ).fetchone()

        if application is None:
            abort(404)

        if request.method == "POST":
            decision = request.form.get("decision")
            comments = request.form.get("comments", "").strip()

            if decision not in ("accepted", "declined"):
                abort(400)

            connection.execute(
                "UPDATE applications SET status = ?, comments = ? WHERE id = ?",
                (decision, comments, application_id)
            )

            connection.commit()

            return redirect(
                url_for("review_application", application_id=application_id)
            )

        application = dict(application)

    finally:
        connection.close()

    match_score = application["match_score"]

    if match_score < 25:
        active_bars = 1
        bar_color = "red"

    elif match_score < 50:
        active_bars = 2
        bar_color = "orange"

    elif match_score < 75:
        active_bars = 3
        bar_color = "yellow"

    else:
        active_bars = 4
        bar_color = "green"

    if application["status"] == "accepted":
        message = "Transfer request accepted."

    elif application["status"] == "declined":
        message = "Transfer request declined."

    return render_template(
        "reviewer.html",
        application_id=application_id,
        current_course=application["current_course"],
        student_name=application["student_name"],
        student_email=application["student_email"],
        student_id=application["student_id"],
        transfer_institution=application["transfer_institution"],
        equivalent_course=application["equivalent_course"],
        request_date=application["request_date"],
        comments=application["comments"],
        message=message,
        match_score=match_score,
        active_bars=active_bars,
        bar_color=bar_color
    )
#.

@app.after_request
def allow_student_upload(response):

    origin = request.headers.get("Origin")

    if request.endpoint == "submit_application":
        response.vary.add("Origin")

        if origin in STUDENT_ORIGINS:
            response.headers["Access-Control-Allow-Origin"] = origin

    return response


@app.route("/applications", methods=["POST"])
def submit_application():

    if request.headers.get("Origin") not in STUDENT_ORIGINS:
        return jsonify(error="Open the Transient Application page through port 3000."), 403

    try:
        student_name = request.form.get("student_name", "").strip()
        student_id = request.form.get("student_id", "").strip()
        school = request.form.get("school", "").strip()
        target_course = request.form.get("targetCourse", "").strip()
        transient_form = request.files.get("transient_form")
        form_key = request.form.get("submission_key", "")

    except RequestEntityTooLarge:
        return jsonify(error="The transient form must be 10 MB or smaller."), 413

    fields = (student_name, student_id, school, target_course)

    if any(not value or len(value) > 500 for value in fields):
        return jsonify(error="Complete the student and course fields."), 400

    if form_key and not re.fullmatch(r"[0-9a-f]{64}", form_key):
        return jsonify(error="Invalid submission key."), 400

    if transient_form is None or not transient_form.filename:
        return jsonify(error="Choose your completed transient form PDF."), 400

    pdf = transient_form.read(MAX_PDF_SIZE + 1)

    if len(pdf) > MAX_PDF_SIZE:
        return jsonify(error="The transient form must be 10 MB or smaller."), 413

    if not transient_form.filename.lower().endswith(".pdf") or not pdf.startswith(b"%PDF-"):
        return jsonify(error="Choose a transient form PDF to send to your teacher."), 400

    if not form_key:
        form_key = hashlib.sha256(pdf).hexdigest()

    submission_key = hashlib.sha256(
        json.dumps([*fields, form_key]).encode("utf-8")
    ).hexdigest()

    connection = database()

    try:
        with connection:
            # Lock the check and insert together so simultaneous requests cannot both win.
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT application_id FROM transient_submissions WHERE submission_key = ?",
                (submission_key,)
            ).fetchone()

            if existing:
                return jsonify(application_id=existing["application_id"], duplicate=True), 200

            # Recognize exact retries of PDFs saved before submission keys existed.
            existing = connection.execute("""
                SELECT applications.id
                FROM applications
                JOIN application_syllabi ON application_syllabi.application_id = applications.id
                WHERE student_name = ? AND student_id = ?
                  AND transfer_institution = ? AND equivalent_course = ?
                  AND current_course = '' AND pdf = ?
                ORDER BY applications.id
                LIMIT 1
            """, (*fields, pdf)).fetchone()

            if existing:
                connection.execute(
                    "INSERT INTO transient_submissions VALUES (?, ?)",
                    (submission_key, existing["id"])
                )
                return jsonify(application_id=existing["id"], duplicate=True), 200

            cursor = connection.execute("""
                INSERT INTO applications (
                    student_name, student_email, student_id,
                    transfer_institution, equivalent_course,
                    request_date, match_score, status
                )
                VALUES (?, ?, ?, ?, ?, ?, -1, 'pending')
            """, (
                student_name, "", student_id,
                school, target_course, date.today().strftime("%m/%d/%Y")
            ))

            application_id = cursor.lastrowid

            # An empty course marks a transient form in the existing PDF store.
            connection.execute("""
                INSERT INTO application_syllabi (application_id, current_course, pdf)
                VALUES (?, ?, ?)
            """, (application_id, "", pdf))

            connection.execute(
                "INSERT INTO transient_submissions VALUES (?, ?)",
                (submission_key, application_id)
            )

    finally:
        connection.close()

    return jsonify(application_id=application_id), 201


@app.route("/applications/<int:application_id>/syllabus")
def application_syllabus(application_id):

    connection = database()

    try:
        syllabus = connection.execute(
            "SELECT pdf FROM application_syllabi WHERE application_id = ?",
            (application_id,)
        ).fetchone()

    finally:
        connection.close()

    if syllabus is None:
        abort(404)

    return Response(
        syllabus["pdf"],
        mimetype="application/pdf",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
    )


if __name__ == "__main__":
    app.run(debug=True)

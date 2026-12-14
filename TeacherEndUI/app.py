import hashlib
import json
import os
import re
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path

# PHANTOM_DATA_DIR keeps every database and the session key in one folder, such as a
# hosting provider's persistent volume. Set it before the modules below read their paths.
DATA_DIR = os.environ.get("PHANTOM_DATA_DIR", "").strip()
if DATA_DIR:
    os.environ.setdefault("PHANTOM_MESSAGE_DIR", str(Path(DATA_DIR) / "private"))
    os.environ.setdefault("PHANTOM_ACCOUNT_DB", str(Path(DATA_DIR) / "accounts.sqlite3"))

from flask import Flask, Response, abort, jsonify, redirect, render_template, request, session, url_for
from werkzeug.exceptions import RequestEntityTooLarge
import course_uploads
from messaging import STUDENT_ORIGINS, setup as setup_messages, teacher_mailbox, browser_identity, check_csrf
from approved_forms import signature_image, sign_request
from student_accounts import students, create_tables as create_student_tables, current_email
import teacher_access
from messaging import PUBLIC_HOSTS

app = Flask(__name__)
app.config["DATABASE"] = str(Path(DATA_DIR or app.instance_path) / "applications.sqlite3")
if PUBLIC_HOSTS:
    # The host's proxy ends HTTPS, so trust its X-Forwarded-Proto to see https:// requests.
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)
MAX_PDF_SIZE = 10 * 1024 * 1024
app.config["MAX_CONTENT_LENGTH"] = 7 * MAX_PDF_SIZE + 65536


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

    columns = {row[1] for row in connection.execute("PRAGMA table_info(applications)")}
    for name, definition in {
        'student_token': "TEXT NOT NULL DEFAULT ''",
        'signed_pdf': 'BLOB',
        'approved_date': "TEXT NOT NULL DEFAULT ''",
        'reviewed_at': "TEXT NOT NULL DEFAULT ''"
    }.items():
        if name not in columns:
            connection.execute(f"ALTER TABLE applications ADD COLUMN {name} {definition}")
    course_uploads.create_tables(connection)
    connection.commit()

    return connection


@app.route("/")
def dashboard():

    folder = request.args.get("folder", "pending")

    if folder not in ("all", "pending", "reviewed"):
        abort(400)

    connection = database()

    try:
        application_rows = connection.execute(
            # Hide only the built-in sample row. Older real requests may predate transient_submissions.
            """SELECT * FROM applications
               WHERE NOT (student_email = 'john@email.com' AND NOT EXISTS (
                   SELECT 1 FROM transient_submissions WHERE application_id = applications.id))
               ORDER BY id DESC"""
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
        student_messages=teacher_mailbox()[:4],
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

    browser_identity()
    message = None
    error = None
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
            check_csrf()
            decision = request.form.get("decision")
            comments = request.form.get("comments", "").strip()
            if decision not in ("accepted", "declined"):
                abort(400)
            if len(comments) > 5000:
                error = "Keep reviewer comments under 5,000 characters."
            signed_pdf = None
            if decision == "accepted" and not error:
                try:
                    signature = signature_image(request.form.get("teacher_signature", ""))
                    original = connection.execute("SELECT pdf FROM application_syllabi WHERE application_id=?", (application_id,)).fetchone()
                    if original is None:
                        raise ValueError("This older request has no transient form to sign. Ask the student to submit a new request.")
                    signed_pdf = sign_request(original['pdf'], signature)
                except ValueError as exc:
                    error = str(exc)
            if not error:
                connection.execute(
                    """UPDATE applications
                       SET status=?, comments=?, signed_pdf=?, approved_date=?, reviewed_at=?
                       WHERE id=?""",
                    (decision, comments, signed_pdf, date.today().isoformat() if signed_pdf else '',
                     datetime.now(timezone.utc).isoformat(), application_id)
                )
                connection.commit()
                return redirect(url_for("review_application", application_id=application_id))

        application = dict(application)
        courses = course_uploads.read_courses(connection, application_id)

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
        message = "Transfer request approved."

    elif application["status"] == "declined":
        message = "Transfer request declined."

    return render_template(
        "reviewer.html",
        application_id=application_id,
        courses=courses,
        legacy_reference_codes=course_uploads.reference_codes(application["equivalent_course"]),
        current_course=application["current_course"],
        student_name=application["student_name"],
        student_email=application["student_email"],
        student_id=application["student_id"],
        transfer_institution=application["transfer_institution"],
        equivalent_course=application["equivalent_course"],
        request_date=application["request_date"],
        comments=request.form.get("comments", application["comments"]) if request.method == "POST" else application["comments"],
        message=message,
        error=error,
        csrf=session["message_csrf"],
        match_score=match_score,
        active_bars=active_bars,
        bar_color=bar_color
    ), 400 if error else 200

@app.after_request
def allow_student_site(response):

    origin = request.headers.get("Origin")

    if request.endpoint in ("submit_application", "student_applications", "student_reference_courses",
                            "messages.contact", "messages.student_notes", "messages.student_thread",
                            "students.account", "students.send_code", "students.verify", "students.logout"):
        response.vary.add("Origin")

        if origin in STUDENT_ORIGINS:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"

    return response


@app.route("/applications", methods=["POST"])
def submit_application():

    if request.headers.get("Origin") not in STUDENT_ORIGINS:
        return jsonify(error="Open the Transient Application page from the Phantom student site."), 403

    try:
        student_name = request.form.get("student_name", "").strip()
        student_id = request.form.get("student_id", "").strip()
        school = request.form.get("school", "").strip()
        target_course = request.form.get("targetCourse", "").strip()
        transient_form = request.files.get("transient_form")
        form_key = request.form.get("submission_key", "")
        department = request.form.get("department", "math")

    except RequestEntityTooLarge:
        return jsonify(error="The transient form must be 10 MB or smaller."), 413

    if department != "math":
        return jsonify(error="Choose the Math Department for review."), 400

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

    try:
        courses = course_uploads.prepare_courses(request.form, request.files, school)
    except ValueError as error:
        return jsonify(error=str(error)), 400

    if not form_key:
        form_key = hashlib.sha256(pdf).hexdigest()

    student_token = browser_identity()
    submission_key = hashlib.sha256(
        json.dumps([student_token, *fields, form_key, course_uploads.fingerprint(courses)]).encode("utf-8")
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

            cursor = connection.execute("""
                INSERT INTO applications (
                    student_name, student_email, student_id,
                    transfer_institution, equivalent_course,
                    request_date, match_score, status
                )
                VALUES (?, ?, ?, ?, ?, ?, -1, 'pending')
            """, (
                student_name, current_email() or "", student_id,
                school, target_course, date.today().strftime("%m/%d/%Y")
            ))

            application_id = cursor.lastrowid
            connection.execute("UPDATE applications SET student_token=? WHERE id=?", (student_token, application_id))
            course_uploads.save_courses(connection, application_id, courses)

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
            """SELECT CASE WHEN a.status='accepted' AND a.signed_pdf IS NOT NULL THEN a.signed_pdf ELSE s.pdf END AS pdf
               FROM application_syllabi s JOIN applications a ON a.id=s.application_id WHERE s.application_id=?""",
            (application_id,)
        ).fetchone()

    finally:
        connection.close()

    if syllabus is None:
        abort(404)

    from io import BytesIO
    from flask import send_file
    return send_file(BytesIO(syllabus["pdf"]), mimetype="application/pdf",
                     download_name="Transient-credit-application.pdf",
                     as_attachment=request.args.get("download") == "1")


@app.get("/reference-syllabi/<code>")
def reference_syllabus(code):
    from flask import send_file
    reference = course_uploads.reference_pdf(code)
    if reference is None:
        abort(404)
    return send_file(reference, mimetype="application/pdf", download_name=reference.name)


@app.route("/applications/<int:application_id>/courses/<int:course_id>/syllabus")
def course_syllabus(application_id, course_id):
    connection = database()
    try:
        course = connection.execute(
            "SELECT filename, syllabus FROM application_courses WHERE id = ? AND application_id = ?",
            (course_id, application_id)
        ).fetchone()
    finally:
        connection.close()
    if course is None or not course["syllabus"]:
        abort(404)
    from io import BytesIO
    from flask import send_file
    preview = request.args.get("preview")
    if preview in ("1", "pdf"):
        if course["filename"].lower().endswith(".pdf"):
            return send_file(BytesIO(course["syllabus"]), download_name=course["filename"],
                             mimetype="application/pdf", as_attachment=False)
        try:
            text = course_uploads.extract_text(course["filename"], course["syllabus"])
        except ValueError:
            return Response("This file cannot be previewed. Use Download syllabus to open it.", mimetype="text/plain")
        if preview == "pdf":
            return send_file(course_uploads.make_preview_pdf(text, course["filename"]),
                             mimetype="application/pdf", download_name="Student-syllabus-preview.pdf")
        return Response(text, mimetype="text/plain")
    return send_file(BytesIO(course["syllabus"]), download_name=course["filename"],
                     mimetype="application/octet-stream", as_attachment=True)


@app.get("/api/student-reference-courses")
def student_reference_courses():
    return jsonify(courses=course_uploads.list_reference_courses())


@app.get("/api/student-applications")
def student_applications():
    if not current_email():
        return jsonify(error="Sign in with your @spartans.ut.edu email to track applications."), 401
    student = browser_identity(create=False)
    if student is None:
        return jsonify(applications=[])
    connection = database()
    try:
        rows = connection.execute("""
            SELECT id, transfer_institution, equivalent_course, request_date, status,
                   comments, approved_date, reviewed_at, signed_pdf IS NOT NULL AS download_ready
            FROM applications WHERE student_token=? ORDER BY id DESC
        """, (student,)).fetchall()
    finally:
        connection.close()
    return jsonify(applications=[dict(row) for row in rows])


@app.get("/student-applications/<int:application_id>/download")
def student_application_download(application_id):
    if not current_email():
        abort(401)
    student = browser_identity(create=False)
    if student is None:
        abort(404)
    connection = database()
    try:
        application = connection.execute("SELECT status, signed_pdf FROM applications WHERE id=? AND student_token=?",
                                         (application_id, student)).fetchone()
    finally:
        connection.close()
    if application is None:
        abort(404)
    if application['status'] != 'accepted' or not application['signed_pdf']:
        abort(409, 'The teacher must approve and sign this request before downloading.')
    from io import BytesIO
    from flask import send_file
    return send_file(BytesIO(application['signed_pdf']), mimetype='application/pdf',
                     download_name='Approved-transient-credit-request.pdf',
                     as_attachment=request.args.get('preview') != '1')


@app.template_filter("match_color")
def match_color(score):
    if score > 75:
        return "green"
    if score <= 40:
        return "red"
    return "yellow"


setup_messages(app)
teacher_access.setup(app)
app.register_blueprint(students)
with app.app_context():
    create_student_tables()


@app.template_filter("message_date")
def message_date(value):
    return datetime.fromtimestamp(value).strftime("%b %d, %Y at %I:%M %p")


if __name__ == "__main__":
    app.run(debug=True)

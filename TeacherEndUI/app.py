import sqlite3
from pathlib import Path

from flask import Flask, abort, redirect, render_template, request, url_for

app = Flask(__name__)
app.config["DATABASE"] = str(Path(app.instance_path) / "applications.sqlite3")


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
            "SELECT * FROM applications WHERE id = ?",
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


if __name__ == "__main__":
    app.run(debug=True)

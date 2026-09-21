from flask import Flask, render_template, request

app = Flask(__name__)


@app.route("/", methods=["GET", "POST"])
def reviewer():

    message = None
    match_score = 100

    if request.method == "POST":
        decision = request.form.get("decision")
        comments = request.form.get("comments")

        print("Decision:", decision)
        print("Comments:", comments)

        if decision == "accepted":
            message = "Transfer request accepted."
        elif decision == "declined":
            message = "Transfer request declined."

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

    return render_template(
        "reviewer.html",
        student_name="John Doe",
        student_email="john@email.com",
        student_id="123456",
        transfer_institution="Example College",
        equivalent_course="MAT 272",
        request_date="09/17/2026",
        message=message,
        match_score=match_score,
        active_bars=active_bars,
        bar_color=bar_color
    )


if __name__ == "__main__":
    app.run(debug=True)
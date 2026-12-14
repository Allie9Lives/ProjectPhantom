"""Local student/teacher notes, stored in SQLite and scoped to their participants."""
import hashlib
import hmac
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
from urllib.parse import urlsplit

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, session, url_for

PROJECT = Path(__file__).resolve().parents[1]
# The student site (projectphantom-local). Local copies run on port 3000. A hosted
# student site can be allowed with PHANTOM_STUDENT_SITE, e.g. https://example.vercel.app
STUDENT_SITE = os.environ.get('PHANTOM_STUDENT_SITE', '').strip().rstrip('/')
STUDENT_ORIGINS = ('http://127.0.0.1:3000', 'http://localhost:3000') + ((STUDENT_SITE,) if STUDENT_SITE else ())
# Hostnames this app answers on when it is hosted online, e.g. teacher.up.railway.app.
# Railway supplies RAILWAY_PUBLIC_DOMAIN. Locally only localhost and 127.0.0.1 are allowed.
PUBLIC_HOSTS = tuple(host.strip().lower() for host in
                     (os.environ.get('PHANTOM_PUBLIC_HOST', '') + ',' + os.environ.get('RAILWAY_PUBLIC_DOMAIN', '')).split(',')
                     if host.strip())

messages = Blueprint('messages', __name__)


def connect():
    conn = sqlite3.connect(current_app.config['MESSAGE_DB'], timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    return conn


def setup(app):
    private = Path(os.environ.get('PHANTOM_MESSAGE_DIR', str(Path(__file__).parent / 'private')))
    private.mkdir(parents=True, exist_ok=True)
    os.chmod(private, 0o700)
    secret_path = private / 'session.key'
    try:
        with secret_path.open('x') as f:
            os.chmod(secret_path, 0o600)
            f.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    app.config.update(SECRET_KEY=secret_path.read_text(), MESSAGE_DB=str(private / 'messages.sqlite3'),
                      SESSION_COOKIE_NAME='phantom_student',
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
    if STUDENT_SITE.startswith('https://'):
        # A hosted student site is a different site, so the cookie must be sent cross-site.
        app.config.update(SESSION_COOKIE_SAMESITE='None', SESSION_COOKIE_SECURE=True)
    with app.app_context(), connect() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS notes (
          id INTEGER PRIMARY KEY, student_token TEXT NOT NULL, student_name TEXT NOT NULL,
          student_email TEXT NOT NULL, recipient TEXT NOT NULL, recipient_key TEXT NOT NULL,
          recipient_name TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
          created REAL NOT NULL, read_at REAL, nonce TEXT NOT NULL,
          UNIQUE(student_token, nonce));
        CREATE TABLE IF NOT EXISTS replies (
          id INTEGER PRIMARY KEY, note_id INTEGER NOT NULL REFERENCES notes(id),
          body TEXT NOT NULL, created REAL NOT NULL, nonce TEXT NOT NULL,
          sender TEXT NOT NULL DEFAULT 'teacher',
          UNIQUE(note_id, nonce));
        CREATE TABLE IF NOT EXISTS teacher_trash (
          note_id INTEGER PRIMARY KEY REFERENCES notes(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS notes_student ON notes(student_token);
        CREATE INDEX IF NOT EXISTS notes_teacher ON notes(recipient_key);
        ''')
    with app.app_context(), connect() as c:
        if 'sender' not in [row[1] for row in c.execute('PRAGMA table_info(replies)')]:
            c.execute("ALTER TABLE replies ADD COLUMN sender TEXT NOT NULL DEFAULT 'teacher'")
    with app.app_context(), connect() as c:
        if 'sender' not in [row[1] for row in c.execute('PRAGMA table_info(notes)')]:
            c.execute("ALTER TABLE notes ADD COLUMN sender TEXT NOT NULL DEFAULT 'student'")
    os.chmod(app.config['MESSAGE_DB'], 0o600)
    app.register_blueprint(messages)

    @app.before_request
    def local_requests():
        if request.host.split(':')[0].lower() not in ('localhost', '127.0.0.1') + PUBLIC_HOSTS:
            abort(403)

    @app.after_request
    def private_pages(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response


def student_dashboard_url():
    if STUDENT_SITE:
        return STUDENT_SITE + '/student-dashboard.html'
    hostname = urlsplit(request.host_url).hostname
    return f'http://{hostname}:3000/student-dashboard.html'


@messages.context_processor
def student_dashboard_link():
    return {'student_dashboard_url': student_dashboard_url()}


def browser_identity(*, create=True):
    token = session.get('student_token')
    if create:
        if not token:
            token = session['student_token'] = secrets.token_urlsafe(32)
        if 'message_csrf' not in session:
            session['message_csrf'] = secrets.token_urlsafe(32)
    return hashlib.sha256(token.encode()).hexdigest() if token else None


def check_csrf(allowed_origins=()):
    expected = session.get('message_csrf', '')
    supplied = request.form.get('csrf', '')
    if not expected or not hmac.compare_digest(expected, supplied):
        abort(403, 'This form expired. Reload the page and try again.')
    origin = request.headers.get('Origin')
    if origin and origin != request.host_url.rstrip('/') and origin not in allowed_origins:
        abort(403)


def faculty():
    # One teacher for the current local version. No account is needed.
    return [dict(
        username='leslie-b-jones',
        name='Leslie B Jones — Head of Math Department',
        key='leslie-b-jones'
    )]


def teacher_identity():
    return faculty()[0]


def required_text(name, limit):
    value = request.form.get(name, '').strip()
    if not value or len(value) > limit:
        raise ValueError(f'Enter {name.replace("_", " ")} (up to {limit} characters).')
    return value


@messages.route('/contact', methods=['GET', 'POST'])
def contact():
    student = browser_identity()
    teachers = faculty()
    error = None
    values = request.form if request.method == 'POST' else {}
    wants_json = request.headers.get('Accept') == 'application/json'
    if request.method == 'GET' and wants_json:
        return jsonify(teachers=[dict(username=t['username'], name=t['name']) for t in teachers],
                       csrf=session['message_csrf'], nonce=secrets.token_urlsafe(24))
    if request.method == 'POST':
        check_csrf(STUDENT_ORIGINS)
        try:
            name = required_text('student_name', 100)
            # A signed-in student's verified address wins over a typed one.
            email = session.get('student_email') or required_text('student_email', 254)
            if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
                raise ValueError('Enter a valid email address.')
            teacher = next((t for t in teachers if t['username'] == request.form.get('teacher')), None)
            if not teacher:
                raise ValueError('Choose an available teacher.')
            subject = required_text('subject', 160)
            body = required_text('note', 5000)
            nonce = required_text('nonce', 100)
            if not re.fullmatch(r'[A-Za-z0-9_-]{20,100}', nonce):
                raise ValueError('Reload this form and try again.')
            with connect() as c:
                c.execute('INSERT OR IGNORE INTO notes(student_token,student_name,student_email,recipient,recipient_key,recipient_name,subject,body,created,nonce) VALUES (?,?,?,?,?,?,?,?,?,?)',
                          (student, name, email, teacher['username'], teacher['key'], teacher['name'], subject, body, time.time(), nonce))
            if wants_json:
                return jsonify(sent=True, nonce=secrets.token_urlsafe(24))
            return redirect(student_dashboard_url() + '#sent', code=303)
        except ValueError as exc:
            error = str(exc)
    if error and wants_json:
        return jsonify(error=error), 400
    return render_template('contact.html', teachers=teachers, values=values, error=error,
                           csrf=session['message_csrf'], nonce=values.get('nonce') or secrets.token_urlsafe(24)), 400 if error else 200


@messages.get('/student-dashboard')
@messages.get('/Studentportal.html')
def dashboard():
    browser_identity()
    return (PROJECT / 'UIs' / 'Studentportal.html').read_text()


@messages.get('/syllabus-review.html')
def syllabus():
    return redirect('http://127.0.0.1:3001/')


@messages.get('/api/student-notes')
def student_notes():
    student = browser_identity()
    with connect() as c:
        sent = [dict(r) for r in c.execute("SELECT id,recipient_name,subject,body,created,read_at FROM notes WHERE student_token=? AND sender='student' ORDER BY id DESC", (student,))]
        received = [dict(r) for r in c.execute("SELECT r.id,r.note_id,n.recipient_name,n.subject,r.body,r.created FROM replies r JOIN notes n ON n.id=r.note_id WHERE n.student_token=? AND r.sender='teacher' ORDER BY r.id DESC", (student,))]
    with connect() as c:
        followups = [dict(r) for r in c.execute("SELECT r.id,r.note_id,n.recipient_name,n.subject,r.body,r.created FROM replies r JOIN notes n ON n.id=r.note_id WHERE n.student_token=? AND r.sender='student' ORDER BY r.id DESC", (student,))]
    with connect() as c:
        new_messages = [dict(r) for r in c.execute("SELECT id, id AS note_id, recipient_name, subject, body, created FROM notes WHERE student_token=? AND sender='teacher' ORDER BY id DESC", (student,))]
    return jsonify(sent=sorted(sent + followups, key=lambda row: row['created'], reverse=True),
                   received=sorted(received + new_messages, key=lambda row: row['created'], reverse=True))


def teacher_mailbox(folder='received'):
    sender = {'received': 'student', 'sent': 'teacher', 'trash': None}[folder]
    teacher = teacher_identity()
    with connect() as c:
        return c.execute("""
            WITH activity AS (
                SELECT n.id AS note_id, n.student_name, n.subject, n.body, n.created,
                       n.sender, 0 AS reply_id
                FROM notes n WHERE n.recipient_key = :teacher
                UNION ALL
                SELECT n.id, n.student_name, n.subject, r.body, r.created, r.sender, r.id
                FROM replies r JOIN notes n ON n.id = r.note_id
                WHERE n.recipient_key = :teacher
            ), latest AS (
                SELECT activity.*,
                       ROW_NUMBER() OVER (
                           PARTITION BY activity.note_id ORDER BY created DESC, reply_id DESC
                       ) AS position
                FROM activity
                LEFT JOIN teacher_trash t ON t.note_id = activity.note_id
                WHERE (:sender IS NULL AND t.note_id IS NOT NULL)
                   OR (activity.sender = :sender AND t.note_id IS NULL)
            )
            SELECT * FROM latest WHERE position = 1 ORDER BY created DESC, note_id DESC
        """, {'teacher': teacher['key'], 'sender': sender}).fetchall()


@messages.route('/messages', methods=['GET', 'POST'])
def teacher_inbox():
    browser_identity()
    teacher = teacher_identity()
    error = None
    folder = request.args.get('folder', 'received')
    if folder not in ('received', 'sent', 'trash'):
        abort(400)
    with connect() as c:
        students = [dict(row) for row in c.execute("""
            SELECT n.id, n.student_name, n.student_email, n.subject
            FROM notes n
            WHERE n.recipient_key=? AND n.id=(
                SELECT MAX(other.id) FROM notes other
                WHERE other.student_token=n.student_token AND other.recipient_key=n.recipient_key
            )
            ORDER BY n.student_name
        """, (teacher['key'],))]
    if request.method == 'POST':
        check_csrf()
        try:
            student_id = request.form.get('student', '')
            subject = required_text('subject', 160)
            body = required_text('note', 5000)
            nonce = required_text('nonce', 100)
            if not re.fullmatch(r'[A-Za-z0-9_-]{20,100}', nonce):
                raise ValueError('Reload the inbox and try again.')
            with connect() as c:
                student = c.execute('SELECT * FROM notes WHERE id=? AND recipient_key=?',
                                    (student_id, teacher['key'])).fetchone()
                if student is None:
                    raise ValueError('Choose a student from the list.')
                c.execute("""
                    INSERT OR IGNORE INTO notes
                    (student_token, student_name, student_email, recipient, recipient_key,
                     recipient_name, subject, body, created, nonce, sender)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'teacher')
                """, (student['student_token'], student['student_name'], student['student_email'],
                      teacher['username'], teacher['key'], teacher['name'], subject, body,
                      time.time(), nonce))
            return redirect(url_for('messages.teacher_inbox', folder='sent', sent=1), code=303)
        except ValueError as exc:
            error = str(exc)
    return render_template('teacher_messages.html', teacher=teacher, notes=teacher_mailbox(folder),
                           folder=folder, students=students, error=error,
                           csrf=session['message_csrf'], nonce=request.form.get('nonce') or secrets.token_urlsafe(24)), 400 if error else 200


@messages.post('/messages/<int:note_id>/trash')
def manage_trash(note_id):
    check_csrf()
    action = request.form.get('action')
    folder = request.form.get('folder')
    if (action, folder) not in {('move', 'received'), ('move', 'sent'), ('restore', 'trash')}:
        abort(400)
    with connect() as c:
        note = c.execute('SELECT id FROM notes WHERE id=? AND recipient_key=?',
                         (note_id, teacher_identity()['key'])).fetchone()
        if note is None:
            abort(404)
        if action == 'restore':
            c.execute('DELETE FROM teacher_trash WHERE note_id=?', (note_id,))
        else:
            c.execute('INSERT OR IGNORE INTO teacher_trash (note_id) VALUES (?)', (note_id,))
    return redirect(url_for('messages.teacher_inbox', folder=folder, updated=action), code=303)


@messages.route('/messages/<int:note_id>', methods=['GET', 'POST'])
def teacher_thread(note_id):
    browser_identity()
    teacher = teacher_identity()
    if not teacher:
        return render_template('teacher_messages.html', teacher=None), 401
    with connect() as c:
        note = c.execute('SELECT * FROM notes WHERE id=? AND recipient_key=?', (note_id, teacher['key'])).fetchone()
        if not note:
            abort(404)
    error = None
    if request.method == 'POST':
        check_csrf()
        try:
            body = required_text('reply', 5000)
            nonce = required_text('nonce', 100)
            if not re.fullmatch(r'[A-Za-z0-9_-]{20,100}', nonce):
                raise ValueError('Reload this form and try again.')
            with connect() as c:
                c.execute('INSERT OR IGNORE INTO replies(note_id,body,created,nonce) VALUES (?,?,?,?)', (note_id, body, time.time(), nonce))
            return redirect(url_for('messages.teacher_thread', note_id=note_id, sent=1), code=303)
        except ValueError as exc:
            error = str(exc)
    with connect() as c:
        c.execute('UPDATE notes SET read_at=COALESCE(read_at,?) WHERE id=?', (time.time(), note_id))
        replies = [dict(r) for r in c.execute('SELECT body,created,sender FROM replies WHERE note_id=? ORDER BY id', (note_id,))]
    return render_template('teacher_thread.html', teacher=teacher, note=note, replies=replies,
                           csrf=session['message_csrf'], nonce=request.form.get('nonce') or secrets.token_urlsafe(24), error=error), 400 if error else 200


@messages.route('/contact/<int:note_id>', methods=['GET', 'POST'])
def student_thread(note_id):
    student = browser_identity()
    wants_json = request.headers.get('Accept') == 'application/json'
    with connect() as c:
        note = c.execute('SELECT * FROM notes WHERE id=? AND student_token=?', (note_id, student)).fetchone()
    if note is None:
        abort(404)
    error = None
    sent = False
    if request.method == 'POST':
        check_csrf(STUDENT_ORIGINS if wants_json else ())
        try:
            body = required_text('reply', 5000)
            nonce = required_text('nonce', 100)
            if not re.fullmatch(r'[A-Za-z0-9_-]{20,100}', nonce):
                raise ValueError('Reload this form and try again.')
            with connect() as c:
                inserted = c.execute(
                    "INSERT OR IGNORE INTO replies(note_id,body,created,nonce,sender) VALUES (?,?,?,?,'student')",
                    (note_id, body, time.time(), nonce),
                )
                if inserted.rowcount:
                    c.execute('UPDATE notes SET read_at=NULL WHERE id=?', (note_id,))
                    c.execute('DELETE FROM teacher_trash WHERE note_id=?', (note_id,))
            sent = True
            if not wants_json:
                return redirect(url_for('messages.student_thread', note_id=note_id, sent=1), code=303)
        except ValueError as exc:
            error = str(exc)
    with connect() as c:
        replies = [dict(r) for r in c.execute('SELECT body,created,sender FROM replies WHERE note_id=? ORDER BY id', (note_id,))]
    if wants_json:
        if error:
            return jsonify(error=error), 400
        return jsonify(
            subject=note['subject'], department=note['recipient_name'],
            messages=[dict(body=note['body'], created=note['created'], sender=note['sender']), *replies],
            csrf=session['message_csrf'], nonce=secrets.token_urlsafe(24), sent=sent
        )
    return render_template('student_thread.html', note=note, replies=replies, error=error,
                           csrf=session['message_csrf'], nonce=secrets.token_urlsafe(24)), 400 if error else 200

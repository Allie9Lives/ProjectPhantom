"""Student sign-in with a one-time code emailed to a @spartans.ut.edu address.

Receiving the code proves the student owns the address, so there are no
passwords. An account owns a stable browser identity token, so applications
and notes follow the student to any browser once they sign in.
"""
import hashlib
import hmac
import re
import secrets
import sqlite3
import time

from flask import Blueprint, current_app, jsonify, request, session

import mailer
from messaging import STUDENT_ORIGINS, browser_identity, check_csrf, connect

students = Blueprint('students', __name__)
EMAIL = re.compile(r'[a-z0-9._%+-]{1,64}@spartans\.ut\.edu')
CODE_LIFETIME = 600
MAX_TRIES = 5
SENDS_TOTAL = 100  # per SEND_WINDOW, protects the email quota
SEND_WINDOW = 900


def create_tables():
    with connect() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS student_accounts (email TEXT PRIMARY KEY, token TEXT NOT NULL, created REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS student_codes (email TEXT PRIMARY KEY, code_hash TEXT NOT NULL, expires REAL NOT NULL, tries INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS student_code_sends (id INTEGER PRIMARY KEY, email TEXT NOT NULL, at REAL NOT NULL);
        ''')


def current_email():
    return session.get('student_email')


def read_email():
    email = request.form.get('email', '').strip().lower()
    if not EMAIL.fullmatch(email):
        raise ValueError('Use your @spartans.ut.edu email address.')
    return email


def code_hash(email, code):
    return hmac.new(current_app.secret_key.encode(), (email + ':' + code).encode(), hashlib.sha256).hexdigest()


def start_session(email, token, claim):
    """Sign in; when claim is set, move this browser's anonymous submissions to the account."""
    old = browser_identity()
    session.clear()
    session['student_token'] = token
    session['student_email'] = email
    new = browser_identity()
    if not claim or old == new:
        return
    with connect() as c:
        c.execute('UPDATE notes SET student_token=? WHERE student_token=?', (new, old))
    try:
        with sqlite3.connect(current_app.config['DATABASE']) as c:
            c.execute("UPDATE applications SET student_token=?, student_email=CASE WHEN student_email='' THEN ? ELSE student_email END WHERE student_token=?",
                      (new, email, old))
    except sqlite3.OperationalError:
        pass  # No applications table yet, so nothing to claim.


@students.get('/api/student-account')
def account():
    browser_identity()
    return jsonify(email=current_email(), csrf=session['message_csrf'])


@students.post('/student/code')
def send_code():
    check_csrf(STUDENT_ORIGINS)
    try:
        email = read_email()
    except ValueError as error:
        return jsonify(error=str(error)), 400
    now = time.time()
    code = f'{secrets.randbelow(10**6):06d}'
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        c.execute('DELETE FROM student_code_sends WHERE at < ?', (now - SEND_WINDOW,))
        # No per-student limit: a student can ask for a new code at any time.
        # Only the site-wide cap remains, so a flood of requests can't use up the MailerSend quota.
        if c.execute('SELECT count(*) FROM student_code_sends').fetchone()[0] >= SENDS_TOTAL:
            return jsonify(error='Sign-in emails are busy right now. Try again shortly.'), 429
        c.execute('INSERT INTO student_code_sends(email, at) VALUES (?, ?)', (email, now))
        c.execute('INSERT OR REPLACE INTO student_codes VALUES (?, ?, ?, 0)', (email, code_hash(email, code), now + CODE_LIFETIME))
    try:
        mailer.send_code(email, code)
    except RuntimeError as error:
        with connect() as c:
            c.execute('DELETE FROM student_codes WHERE email=?', (email,))
        return jsonify(error=str(error)), 503
    return jsonify(sent=True, email=email)


@students.post('/student/verify')
def verify():
    check_csrf(STUDENT_ORIGINS)
    try:
        email = read_email()
    except ValueError as error:
        return jsonify(error=str(error)), 400
    code = request.form.get('code', '').strip()
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        row = c.execute('SELECT code_hash, expires, tries FROM student_codes WHERE email=?', (email,)).fetchone()
        if not row or row[1] < time.time() or row[2] >= MAX_TRIES:
            c.execute('DELETE FROM student_codes WHERE email=?', (email,))
            return jsonify(error='That code expired. Request a new one.'), 400
        if not hmac.compare_digest(code_hash(email, code), row[0]):
            c.execute('UPDATE student_codes SET tries=tries+1 WHERE email=?', (email,))
            return jsonify(error='Incorrect code. Check the email and try again.'), 400
        c.execute('DELETE FROM student_codes WHERE email=?', (email,))
        found = c.execute('SELECT token FROM student_accounts WHERE email=?', (email,)).fetchone()
        signed_in = current_email()
        if found:
            token = found[0]
        else:
            # A new account keeps what this browser already submitted, unless another student is signed in here.
            browser_identity()
            token = secrets.token_urlsafe(32) if signed_in else session['student_token']
            c.execute('INSERT INTO student_accounts VALUES (?, ?, ?)', (email, token, time.time()))
    start_session(email, token, claim=not signed_in)
    return jsonify(email=email, csrf=session['message_csrf'])


@students.post('/student/logout')
def logout():
    check_csrf(STUDENT_ORIGINS)
    session.clear()
    browser_identity()
    return jsonify(email=None, csrf=session['message_csrf'])

"""Keep the teacher workspace behind a staff sign-in.

Locally, staff sign in once at http://127.0.0.1:3000/staff-login.html. Browsers
send cookies by host, not port, so that session also reaches this app on port
5000. When this app is hosted online (PHANTOM_PUBLIC_HOST or Railway's domain is
set), staff sign in on this app's own /staff/login page instead.
Students only reach the endpoints listed in STUDENT_ENDPOINTS.
"""
import os
import sys
from pathlib import Path

from flask import abort, g, redirect, render_template, request, session, url_for

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'projectphantom-local'))
import accounts  # noqa: E402
from messaging import PUBLIC_HOSTS, browser_identity, check_csrf, student_dashboard_url  # noqa: E402

STAFF_ROLES = ('faculty', 'registrar', 'admin')
STUDENT_ENDPOINTS = {
    'static', 'submit_application', 'student_applications', 'student_application_download',
    'student_reference_courses',
    'messages.contact', 'messages.student_thread', 'messages.dashboard', 'messages.syllabus',
    'messages.student_notes', 'students.account', 'students.send_code', 'students.verify', 'students.logout',
    'staff_login', 'staff_password', 'staff_logout',
}
SESSION_COOKIE = 'phantom_session'


def staff_user():
    if 'staff' not in g:
        user = accounts.session(request.headers)
        g.staff = user if user and user['role'] in STAFF_ROLES and not user['must_change'] else None
    return g.staff


def signed_in_user():
    """The staff account for this browser, including one that must still set its password."""
    user = accounts.session(request.headers)
    return user if user and user['role'] in STAFF_ROLES else None


def set_session_cookie(response, value, max_age):
    response.set_cookie(SESSION_COOKIE, value, max_age=max_age, path='/', httponly=True,
                        secure=request.is_secure, samesite='Lax')
    return response


def setup(app):
    accounts.init()

    @app.before_request
    def teacher_only():
        # Unknown URLs (endpoint None) fall through to the normal 404.
        if request.endpoint is None or request.endpoint in STUDENT_ENDPOINTS or staff_user():
            return None
        if request.method != 'GET':
            abort(403)
        if PUBLIC_HOSTS:
            return redirect(url_for('staff_login'))
        host = request.host.split(':')[0]
        return redirect(f'http://{host}:3000/staff-login.html')

    @app.context_processor
    def staff_flag():
        staff = staff_user()
        if staff:
            browser_identity()
        return {'staff': staff, 'main_site_url': student_dashboard_url().rsplit('/', 1)[0] + '/',
                'staff_csrf': session.get('message_csrf', '') if staff else ''}

    def page(status=200, **values):
        browser_identity()
        return render_template('staff_login.html', csrf=session['message_csrf'],
                               user=signed_in_user(), home_url=student_dashboard_url().rsplit('/', 1)[0] + '/',
                               **values), status

    @app.route('/staff/login', methods=['GET', 'POST'])
    def staff_login():
        if request.method == 'GET':
            if staff_user():
                return redirect(url_for('dashboard'))
            return page(notice=request.args.get('notice'))
        check_csrf()
        name = request.form.get('username', '').strip()[:40]
        password = request.form.get('password', '')[:256]
        if (PUBLIC_HOSTS and name == 'admin' and password == 'password'
                and not os.environ.get('PHANTOM_ADMIN_PASSWORD')):
            return page(400, error='Set PHANTOM_ADMIN_PASSWORD on the host before signing in online.')
        try:
            token = accounts.login(name, password)
        except ValueError as error:
            return page(400, error=str(error))
        return set_session_cookie(redirect(url_for('staff_login')), token, 3600 * 4)

    @app.post('/staff/password')
    def staff_password():
        check_csrf()
        user = signed_in_user()
        if not user:
            return redirect(url_for('staff_login'))
        try:
            accounts.change_password(user, request.form.get('current', ''), request.form.get('new_password', ''))
        except ValueError as error:
            return page(400, error=str(error))
        response = redirect(url_for('staff_login', notice='Your password has been updated. Sign in with it.'))
        return set_session_cookie(response, '', 0)

    @app.post('/staff/logout')
    def staff_logout():
        check_csrf()
        user = signed_in_user()
        if user:
            with accounts.connect() as c:
                c.execute('DELETE FROM sessions WHERE token=?', (user['token'],))
        return set_session_cookie(redirect(url_for('staff_login')), '', 0)

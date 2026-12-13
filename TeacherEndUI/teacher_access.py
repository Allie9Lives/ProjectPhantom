"""Keep the teacher workspace behind the staff sign-in from projectphantom-local.

Staff sign in once at http://127.0.0.1:3000/staff-login.html. Browsers send
cookies by host, not port, so that session also reaches this app on port 5000.
Students only reach the endpoints listed in STUDENT_ENDPOINTS.
"""
import sys
from pathlib import Path

from flask import abort, g, redirect, request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'projectphantom-local'))
import accounts  # noqa: E402

STAFF_ROLES = ('faculty', 'registrar', 'admin')
STUDENT_ENDPOINTS = {
    'static', 'submit_application', 'student_applications', 'student_application_download',
    'student_reference_courses',
    'messages.contact', 'messages.student_thread', 'messages.dashboard', 'messages.syllabus',
    'messages.student_notes', 'students.account', 'students.send_code', 'students.verify', 'students.logout',
}


def staff_user():
    if 'staff' not in g:
        user = accounts.session(request.headers)
        g.staff = user if user and user['role'] in STAFF_ROLES and not user['must_change'] else None
    return g.staff


def setup(app):
    accounts.init()

    @app.before_request
    def teacher_only():
        # Unknown URLs (endpoint None) fall through to the normal 404.
        if request.endpoint is None or request.endpoint in STUDENT_ENDPOINTS or staff_user():
            return None
        if request.method != 'GET':
            abort(403)
        host = request.host.split(':')[0]
        return redirect(f'http://{host}:3000/staff-login.html')

    @app.context_processor
    def staff_flag():
        return {'staff': staff_user()}

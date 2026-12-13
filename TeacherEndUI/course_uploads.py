"""Syllabus attachments for the existing transient application form."""
import hashlib
import json
import re
import sys
from io import BytesIO
from xml.sax.saxutils import escape
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / 'Resources'))
sys.path.insert(0, str(PROJECT / 'UIs' / 'Phantom-Syllabus-Review'))
from course_matching import evaluate_transfer_credit, utampa_course_catalog
from syllabus_server import extract_text

MAX_FILE = 10 * 1024 * 1024
REFERENCE_DIR = Path(__file__).resolve().parent / 'reference_syllabi'


def reference_pdf(code):
    if not re.fullmatch(r'MAT-\d{3}', code):
        return None
    path = REFERENCE_DIR / (code + '.pdf')
    return path if path.is_file() else None


def list_reference_courses():
    return [
        item.stem.replace('-', ' ')
        for item in sorted(REFERENCE_DIR.glob('MAT-*.pdf'))
        if reference_pdf(item.stem)
    ]


def reference_codes(target):
    codes = []
    for entry in target.split('+'):
        match = re.fullmatch(r'MAT[\s-]*(\d{3})', entry.strip(), re.IGNORECASE)
        if match:
            codes.append(f'MAT-{match.group(1)}')
    return list(dict.fromkeys(code for code in codes if reference_pdf(code)))


def make_preview_pdf(text, filename):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate

    output = BytesIO()
    styles = getSampleStyleSheet()
    body = styles['BodyText']
    body.spaceAfter = 7
    parts = [Paragraph('Student-uploaded syllabus', styles['Heading1']),
             Paragraph(escape(filename), body)]
    parts.extend(Paragraph(escape(line.strip()), body) for line in text.splitlines() if line.strip())
    SimpleDocTemplate(output, pagesize=letter, title='Student syllabus preview').build(parts)
    output.seek(0)
    return output



def create_tables(connection):
    connection.execute('''
        CREATE TABLE IF NOT EXISTS application_courses (
            id INTEGER PRIMARY KEY,
            application_id INTEGER NOT NULL REFERENCES applications(id),
            course_number TEXT NOT NULL,
            target_course TEXT NOT NULL,
            historically_approved INTEGER NOT NULL,
            result TEXT NOT NULL,
            filename TEXT NOT NULL,
            syllabus BLOB NOT NULL
        )
    ''')


def normalize(value):
    return ' '.join(value.upper().split())


def lookup(endpoint, parameters):
    url = 'http://127.0.0.1:3000/api/' + endpoint + '?' + urlencode(parameters)
    with urlopen(url, timeout=45) as response:
        content = response.read(12_000_001)
    if len(content) > 12_000_000:
        raise ValueError('The equivalency response was too large. Please try again.')
    return json.loads(content)['value']


def historical_match(course, school):
    # A student's TABLE selection alone is not proof of a previous approval.
    mapping = str(course.get('mappingId', ''))
    source = str(course.get('sourceId', ''))
    if not mapping.isdecimal() or not source.isdecimal():
        return False
    schools = lookup('SenderReceivers', {
        '$expand': 'Sender',
        '$filter': f'ReceiverId eq 1006 and Sender/InstitutionId eq {int(source)}'
    })
    if not any(normalize(row.get('Sender', {}).get('Name', '')) == normalize(school)
               and str(row.get('Sender', {}).get('InstitutionId')) == source for row in schools):
        return False
    rows = lookup('EquivalencySources', {
        '$expand': 'Equivalency,Equivalency/SourceCourses,Equivalency/TargetCourses,Equivalency/SourceCourses/UnfilteredCourse,Equivalency/TargetCourses/UnfilteredCourse',
        '$filter': f'Equivalency/SourceInstitutionId eq {int(source)} and Equivalency/TargetInstitutionId eq 1006 and Equivalency/EquivalencyId eq {int(mapping)}'
    })
    for row in rows:
        equivalency = row.get('Equivalency', {})
        if str(equivalency.get('EquivalencyId')) != mapping:
            continue
        sources = equivalency.get('SourceCourses', [])
        targets = equivalency.get('TargetCourses', [])
        def codes(items):
            return sorted(normalize(' '.join(str(item.get(key) or '') for key in ('Prefix', 'Number', 'Suffix'))) for item in items)
        if not sources or not targets:
            continue
        if codes(sources) != sorted(normalize(part) for part in course['number'].split('+')):
            continue
        if codes(targets) != sorted(normalize(part) for part in course['utNumber'].split('+')):
            continue
        active = True
        for item in sources + targets:
            for field in ('StartDate', 'EndDate'):
                value = (item.get('UnfilteredCourse') or {}).get(field)
                if not value:
                    continue
                try:
                    if value.startswith('/Date('):
                        day = datetime.fromtimestamp(int(value[6:].split(')')[0]) / 1000, timezone.utc).date()
                    else:
                        day = date.fromisoformat(value[:10])
                except (ValueError, TypeError, OverflowError):
                    active = False
                    continue
                if field == 'StartDate' and day > date.today():
                    active = False
                if field == 'EndDate' and day < date.today():
                    active = False
        if active:
            return True
    return False


def prepare_courses(form, files, school):
    try:
        courses = json.loads(form.get('courses', '[]'))
    except (ValueError, TypeError):
        raise ValueError('The course details could not be read. Refresh the application page.')
    if not isinstance(courses, list) or not 1 <= len(courses) <= 6:
        raise ValueError('Add between 1 and 6 courses, with a syllabus for each course needing review.')
    prepared = []
    for index, course in enumerate(courses):
        if not isinstance(course, dict):
            raise ValueError('Invalid course details.')
        for field in ('number', 'utNumber'):
            value = course.get(field)
            if not isinstance(value, str) or not value.strip() or len(value) > 200:
                raise ValueError(f'Course {index + 1}: enter both the current and UTampa course numbers.')
        approved = False
        upload = files.get('syllabus_' + str(index))
        has_upload = bool(upload and upload.filename)
        if course.get('approval') == 'TABLE':
            try:
                approved = historical_match(course, school)
            except Exception as error:
                # An attached syllabus lets the course go to department review instead.
                if not has_upload:
                    raise ValueError(f'Course {index + 1}: could not verify the table match right now. Try again, or attach the course syllabus for department review.') from error
        filename = ''
        content = b''
        result = {}
        if not approved and not has_upload:
            raise ValueError(f'Course {index + 1}: the table match could not be verified. Attach the course syllabus for department review.'
                             if course.get('approval') == 'TABLE' else f'Course {index + 1}: upload a syllabus for department review.')
        if upload and upload.filename:
            filename = Path(upload.filename.replace('\\', '/')).name[:200]
            content = upload.read(MAX_FILE + 1)
            if not content or len(content) > MAX_FILE:
                raise ValueError(f'Course {index + 1}: the syllabus must be nonempty and 10 MB or smaller.')
            text = extract_text(filename, content)
        if not approved:
            target = normalize(course['utNumber'])
            if target in utampa_course_catalog:
                result = evaluate_transfer_credit(target, text)
            else:
                result = {'manual_review': True, 'reason': 'No comparison rubric is available for this course. Teacher review is needed.'}
        prepared.append(dict(number=course['number'].strip(), target=course['utNumber'].strip(),
                             approved=approved, result=result, filename=filename, content=content))
    return prepared


def fingerprint(courses):
    return json.dumps([{**course, 'content': hashlib.sha256(course['content']).hexdigest()}
                       for course in courses], sort_keys=True)


def save_courses(connection, application_id, courses):
    for course in courses:
        connection.execute('''
            INSERT INTO application_courses
            (application_id, course_number, target_course, historically_approved, result, filename, syllabus)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (application_id, course['number'], course['target'], int(course['approved']),
              json.dumps(course['result']), course['filename'], course['content']))


def read_courses(connection, application_id):
    rows = connection.execute('''
        SELECT id, course_number, target_course, historically_approved, result, filename
        FROM application_courses WHERE application_id = ? ORDER BY id
    ''', (application_id,)).fetchall()
    return [{**dict(row), 'result': json.loads(row['result']),
             'reference_codes': reference_codes(row['target_course'])} for row in rows]

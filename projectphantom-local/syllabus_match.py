"""Shared adapter for the team's syllabus matcher; no external API needed."""
import base64
import binascii
from course_matching import evaluate_transfer_credit, utampa_course_catalog
from syllabus_text import extract_text


def compare(data):
    if not isinstance(data, dict):
        raise ValueError('Invalid request.')
    for field in ('school', 'currentCourse'):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > 200:
            raise ValueError('Enter your school and course (up to 200 characters).')
    course = data.get('targetCourse')
    if not isinstance(course, str) or course not in utampa_course_catalog:
        raise ValueError('Select a supported UTampa course.')
    filename, encoded = data.get('filename'), data.get('fileBase64')
    if not isinstance(filename, str) or not isinstance(encoded, str):
        raise ValueError('Choose a syllabus file.')
    try:
        content = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError('The syllabus file could not be read.')
    if not 0 < len(content) <= 3_000_000:
        raise ValueError('Choose a syllabus smaller than 3 MB.')
    return evaluate_transfer_credit(course, extract_text(filename, content))

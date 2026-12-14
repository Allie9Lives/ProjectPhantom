"""Local syllabus review service. Run: python3 syllabus_server.py"""
import base64
import binascii
import io
import json
import sys
import zipfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parent
UI_FOLDER = ROOT.parent
RESOURCE_FOLDER = ROOT.parent.parent / "Resources"

sys.path.insert(0, str(RESOURCE_FOLDER))

from course_matching import evaluate_transfer_credit, utampa_course_catalog

MAX_FILE = 10 * 1024 * 1024
MAX_REQUEST = 20 * 1024 * 1024



def extract_text(filename, content):
    suffix = Path(filename).suffix.lower()
    if suffix == '.txt':
        try:
            text = content.decode('utf-8-sig')
        except UnicodeDecodeError:
            raise ValueError('Save your text file as UTF-8 and try again.')
    elif suffix == '.pdf':
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ValueError('PDF support needs pypdf on the server. Upload a TXT file, or install pypdf.')
        try:
            reader = PdfReader(io.BytesIO(content))
            if len(reader.pages) > 150:
                raise ValueError('Please upload a syllabus of 150 pages or fewer.')
            text = '\n'.join(page.extract_text() or '' for page in reader.pages)
        except Exception:
            raise ValueError('Could not read this PDF. Use an unlocked, text-based PDF or a TXT file.')
    elif suffix == '.docx':
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                info = archive.getinfo('word/document.xml')
                if info.file_size > 20 * 1024 * 1024:
                    raise ValueError('Document is too large.')
                xml = archive.read(info)
                if b'<!DOCTYPE' in xml or b'<!ENTITY' in xml:
                    raise ValueError('Unsupported XML.')
                document = ET.fromstring(xml)
                ns = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
                text = '\n'.join(''.join(node.text or '' for node in paragraph.iter(ns + 't')) for paragraph in document.iter(ns + 'p'))
        except Exception:
            raise ValueError('Could not read this DOCX. Try exporting the syllabus as TXT.')
    else:
        raise ValueError('Choose a PDF, DOCX, or TXT file.')
    if not text.strip():
        raise ValueError('No readable text found. Scanned PDFs need OCR first; you can also upload TXT.')
    return text


class Handler(BaseHTTPRequestHandler):
    def allowed_origin(self):
        origin = self.headers.get('Origin')
        return origin in (None, 'null', 'http://127.0.0.1:3001', 'http://localhost:3001')

    def reply(self, code, value):
        body = json.dumps(value).encode()
        self.send_response(code)
        if self.allowed_origin() and self.headers.get('Origin'):
            self.send_header('Access-Control-Allow-Origin', self.headers['Origin'])
            self.send_header('Vary', 'Origin')
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        if not self.allowed_origin():
            return self.reply(403, dict(error='Origin not allowed.'))
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', self.headers.get('Origin', 'null'))
        self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/api/health':
            return self.reply(200, dict(ready=True))
        if path in ('/a11y-widget.js', '/static/a11y-widget.js'):
            widget_path = UI_FOLDER.parent / 'projectphantom-local' / 'public' / 'a11y-widget.js'
            if not widget_path.exists():
                return self.reply(404, dict(error='Widget not found.'))
            body = widget_path.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'text/javascript; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        files = {'/': 'syllabus-review.html', '/syllabus-review.html': 'syllabus-review.html',
                 '/Studentportal.html': 'Studentportal.html'}
        if path not in files:
            return self.reply(404, dict(error='Page not found.'))
        body = (UI_FOLDER / files[path]).read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if urlsplit(self.path).path != '/api/syllabus-match':
            return self.reply(404, dict(error='Route not found.'))
        if not self.allowed_origin():
            return self.reply(403, dict(error='Origin not allowed.'))
        try:
            if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                raise ValueError('Expected a JSON request.')
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= MAX_REQUEST:
                raise ValueError('Request is empty or too large.')
            self.connection.settimeout(30)
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError('Invalid request.')
            for field in ('school', 'currentCourse'):
                value = data.get(field)
                if not isinstance(value, str) or not value.strip() or len(value) > 200:
                    raise ValueError('Enter your school and current course (up to 200 characters each).')
            selected_course = data.get('targetCourse')
            if not isinstance(selected_course, str) or selected_course not in utampa_course_catalog:
                raise ValueError('Select a target course from the list.')
            filename = data.get('filename')
            encoded = data.get('fileBase64')
            if not isinstance(filename, str) or not isinstance(encoded, str):
                raise ValueError('Select a syllabus file.')
            content = base64.b64decode(encoded, validate=True)
            if not 0 < len(content) <= MAX_FILE:
                raise ValueError('Choose a nonempty syllabus file no larger than 10 MB.')
            comparison_text = extract_text(filename, content)

            result = evaluate_transfer_credit(
                selected_course,
                comparison_text
            )
            self.reply(200, result)
        except (ValueError, binascii.Error) as error:
            self.reply(400, dict(error=str(error)))
        except Exception:
            self.reply(500, dict(error='Unable to complete the comparison. Please try again.'))


if __name__ == '__main__':
    print('Syllabus Review: http://127.0.0.1:3001/ — leave this terminal open.', flush=True)
    try:
        ThreadingHTTPServer(('127.0.0.1', 3001), Handler).serve_forever()
    except KeyboardInterrupt:
        print('\nServer stopped.')

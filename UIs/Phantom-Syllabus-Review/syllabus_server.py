"""Local syllabus review service. Run: python3 syllabus_server.py"""
import base64
import binascii
import io
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import zipfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT / "MAT 260 CALCULUS I UTAMPA.txt"
MAX_FILE = 10 * 1024 * 1024
MAX_REQUEST = 14 * 1024 * 1024
CORE = {'Limits': ['limit', 'limits'], 'Continuity': ['continuity', 'continuous', 'discontinuous'], 'Differentiation': ['derivative', 'derivatives', 'differentiation'], 'Derivative Applications': ['related rates', 'optimization', 'extrema', 'analysis of curves', 'curve sketching'], 'Integration': ['integral', 'integrals', 'definite integral', 'indefinite integral', 'basic integration'], 'Substitution': ['substitution'], 'Fundamental Theorem of Calculus': ['fundamental theorem of calculus'], 'Algebraic Functions': ['polynomials', 'algebraic functions'], 'Trigonometric Functions': ['trigonometric functions', 'trigonometric'], 'Exponential Functions': ['exponential functions', 'exponential'], 'Logarithmic Functions': ['logarithmic functions', 'logarithmic']}
ADDITIONAL = {'Mean Value Theorem': ['mean value theorem'], 'Intermediate Value Theorem': ['intermediate value theorem'], 'Logarithmic Differentiation': ['logarithmic differentiation'], 'Implicit Differentiation': ['implicit differentiation', 'implicit form'], 'Differentiation Rules': ['sum rule', 'sum rules', 'product rule', 'product rules', 'quotient rule', 'quotient rules', 'chain rule', 'chain rules'], 'Critical Numbers': ['critical numbers'], 'Inflection Points': ['inflection points'], 'Area': ['area']}


def match_text(reference, comparison):
    reference, comparison = reference.lower(), comparison.lower()
    rows = []
    for concept, terms in CORE.items():
        ref = [term for term in terms if term in reference]
        comp = [term for term in terms if term in comparison]
        if not ref:
            classification = 'Not Found in MAT 260'
        elif not comp:
            classification = 'Not Found in Comparison Course'
        elif set(ref) & set(comp):
            classification = 'Direct Match'
        elif concept == 'Algebraic Functions':
            classification = 'Equivalent Terminology'
        elif concept == 'Derivative Applications':
            classification = 'Direct Curriculum Overlap'
        else:
            classification = 'Related Curriculum Match'
        rows.append(dict(concept=concept, reference_terms=ref,
                         comparison_terms=comp, classification=classification,
                         matched=bool(ref and comp)))
    count = sum(row['matched'] for row in rows)
    additional = []
    for concept, terms in ADDITIONAL.items():
        found = [term for term in terms if term in comparison]
        if found:
            additional.append(dict(concept=concept, terms=found))
    return dict(reference='MAT 260 — Calculus I', matched=count,
                total=len(CORE), percentage=round(count / len(CORE) * 100, 2),
                competencies=rows, additional=additional)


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
            return self.reply(200, dict(ready=REFERENCE.is_file()))
        files = {'/': 'syllabus-review.html', '/syllabus-review.html': 'syllabus-review.html',
                 '/Studentportal.html': 'Studentportal.html'}
        if path not in files:
            return self.reply(404, dict(error='Page not found.'))
        body = (ROOT / files[path]).read_bytes()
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
            if data.get('targetCourse') != 'MAT 260':
                raise ValueError('This matcher currently supports only MAT 260.')
            filename = data.get('filename')
            encoded = data.get('fileBase64')
            if not isinstance(filename, str) or not isinstance(encoded, str):
                raise ValueError('Select a syllabus file.')
            content = base64.b64decode(encoded, validate=True)
            if not 0 < len(content) <= MAX_FILE:
                raise ValueError('Choose a nonempty syllabus file no larger than 10 MB.')
            comparison = extract_text(filename, content)
            reference = REFERENCE.read_text(encoding='utf-8-sig')
            if not reference.strip():
                raise ValueError('The MAT 260 reference syllabus is empty.')
            self.reply(200, match_text(reference, comparison))
        except FileNotFoundError:
            self.reply(503, dict(error='The MAT 260 reference file is missing from the server folder.'))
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

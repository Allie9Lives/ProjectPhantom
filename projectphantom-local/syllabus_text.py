import io, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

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

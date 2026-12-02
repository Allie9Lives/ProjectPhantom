"""Publish the team's source pages into the deployable app. Run after UI edits."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent


def build():
    public = ROOT / 'public'
    landing = (public / 'home-template.html').read_text()
    syllabus = (REPO / 'UIs/syllabus-review.html').read_text()
    for name, content in [('index.html', landing), ('syllabus-review.html', syllabus)]:
        content = content.replace('http://127.0.0.1:3000/', '/explorer.html').replace('http://127.0.0.1:3000', '/explorer.html')
        content = content.replace('Studentportal.html', '/').replace('href="support.html"', 'href="/support.html"')
        content = content.replace('http://127.0.0.1:3001/api/syllabus-match', '/api/syllabus-match')
        content = content.replace('10 MB', '3 MB').replace('10 * 1024 * 1024', '3_000_000')
        content = content.replace('This score counts keyword evidence in both syllabi across 11 core competencies. It does not measure course quality or guarantee transfer credit. Additional topics do not affect the percentage.', 'This score compares uploaded text with the selected course’s keyword rubric. It does not measure course quality or grant transfer credit. Review the evidence with your advisor.')
        if name == 'syllabus-review.html':
            content = content.replace('<main>', '<main><p style="padding:14px;border:1px solid #dce2e8;border-radius:10px">Math syllabus keyword comparison · PDF, DOCX or TXT. Results are a preliminary checklist, not a transfer credit decision. Files are sent to this site for text extraction and are not saved.</p>')
        content = content.replace('<a href="/support.html">Support</a>', '<a href="/staff-login.html">Staff review</a><a href="/support.html">Support</a>')
        content = content.replace('Teacher responses, required forms, and actions will appear here.', 'Online messaging is not connected. Download your completed application and send it through your school’s process. <a href="/explorer.html#application">Prepare application →</a>')
        content = content.replace('Messages you send to teachers will appear here.', 'This site does not send messages yet. Keep a copy of your downloaded application and contact your advisor for next steps.')
        if name == 'syllabus-review.html':
            content = content.replace('</head>', '<link rel="stylesheet" href="/phantom-theme.css"></head>')
        (public / name).write_text(content)
    (ROOT / 'course_matching.py').write_text((REPO / 'Resources/course_matching.py').read_text())
    source = (REPO / 'UIs/Phantom-Syllabus-Review/syllabus_server.py').read_text()
    function = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == 'extract_text')
    (ROOT / 'syllabus_text.py').write_text('import io, zipfile\nfrom pathlib import Path\nimport xml.etree.ElementTree as ET\n\n' + ast.get_source_segment(source, function) + '\n')


if __name__ == '__main__':
    build()

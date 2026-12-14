import os
import sys
import tempfile
import unittest
from pathlib import Path
from html.parser import HTMLParser

TEMP = tempfile.TemporaryDirectory()
os.environ['PHANTOM_MESSAGE_DIR'] = str(Path(TEMP.name) / 'messages')
os.environ['PHANTOM_ACCOUNT_DB'] = str(Path(TEMP.name) / 'staff' / 'accounts.sqlite3')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'TeacherEndUI'))
from app import app
app.config['TESTING'] = True
app.config['DATABASE'] = str(Path(TEMP.name) / 'applications.sqlite3')
BASE = 'http://127.0.0.1:5000'
import accounts
STAFF_TOKENS={}
def staff(role='faculty'):
    """A test client signed in through the shared staff account system."""
    # Reuse one session per role: accounts.login allows only 10 sign-ins per 5 minutes.
    if role not in STAFF_TOKENS:
        name='test-'+role
        accounts.create_user(name,'staff password 123',role,'Test '+role)
        with accounts.connect() as c:c.execute('UPDATE users SET must_change=0 WHERE username=?',(name,))
        STAFF_TOKENS[role]=accounts.login(name,'staff password 123')
    client=app.test_client();client.set_cookie('phantom_session',STAFF_TOKENS[role],domain='127.0.0.1')
    return client
class Form(HTMLParser):
    def __init__(self, raw):
        super().__init__(); self.values={};self.feed(raw)
    def handle_starttag(self, tag, attrs):
        d=dict(attrs)
        if tag=='input' and d.get('type')=='hidden':self.values[d['name']]=d['value']
class MessagingTest(unittest.TestCase):
    def test_end_to_end_and_access(self):
        student=app.test_client();other_student=app.test_client();teacher=staff()
        headers = {'Origin': 'http://127.0.0.1:3000', 'Accept': 'application/json'}
        form = student.get('/contact', base_url=BASE, headers=headers)
        self.assertEqual(form.status_code, 200)
        self.assertEqual(form.headers['Access-Control-Allow-Origin'], headers['Origin'])
        self.assertEqual(form.headers['Access-Control-Allow-Credentials'], 'true')
        data = {key: form.json[key] for key in ('csrf', 'nonce')}
        data.update(teacher='leslie-b-jones',subject='Course question',note='<script>alert(1)</script> Can you review my course?')
        for missing in ('student_name', 'student_email'):
            incomplete = {**data, 'student_name': 'Student', 'student_email': 'student@example.edu', missing: ''}
            self.assertEqual(student.post('/contact', base_url=BASE, data=incomplete, headers=headers).status_code, 400, missing)
        data.update(student_name='Student', student_email='student@example.edu')
        invalid=student.post('/contact',base_url=BASE,data={**data,'csrf':'bad'})
        self.assertEqual(invalid.status_code,403)
        self.assertEqual(student.post('/contact',base_url=BASE,data={**data,'teacher':'missing'}).status_code,400)
        denied = student.post('/contact', base_url=BASE, data=data, headers={**headers, 'Origin': 'http://evil.example'})
        self.assertEqual(denied.status_code, 403)
        self.assertNotIn('Access-Control-Allow-Origin', denied.headers)
        self.assertTrue(student.post('/contact', base_url=BASE, data=data, headers=headers).json['sent'])
        self.assertTrue(student.post('/contact', base_url=BASE, data=data, headers=headers).json['sent'])
        notes_response = student.get('/api/student-notes', base_url=BASE, headers=headers)
        self.assertEqual(notes_response.headers['Access-Control-Allow-Origin'], headers['Origin'])
        sent = notes_response.json['sent']
        self.assertEqual(len(sent), 1)
        self.assertEqual(other_student.get('/api/student-notes',base_url=BASE).json['sent'],[])
        ident=sent[0]['id']
        self.assertEqual(teacher.get('/messages',base_url=BASE).status_code,200)
        inbox=teacher.get('/messages',base_url=BASE);self.assertIn('Course question',inbox.get_data(as_text=True))
        thread=teacher.get('/messages/'+str(ident),base_url=BASE)
        self.assertNotIn('<script>alert(1)</script>',thread.get_data(as_text=True))
        self.assertIn('&lt;script&gt;',thread.get_data(as_text=True))
        reply=Form(thread.get_data(as_text=True)).values;reply['reply']='Please include your course outline.'
        self.assertEqual(teacher.post('/messages/'+str(ident),base_url=BASE,data=reply).status_code,303)
        self.assertEqual(teacher.post('/messages/'+str(ident),base_url=BASE,data=reply).status_code,303)
        notes=student.get('/api/student-notes',base_url=BASE).json
        self.assertTrue(notes['sent'][0]['read_at']);self.assertEqual(len(notes['received']),1)
        self.assertEqual(other_student.get('/api/student-notes',base_url=BASE).json['received'],[])
        path = '/contact/' + str(ident)
        legacy_thread = student.get(path, base_url=BASE).get_data(as_text=True)
        self.assertIn('href="http://127.0.0.1:3000/student-dashboard.html"', legacy_thread)
        self.assertNotIn('href="/student-dashboard"', legacy_thread)
        thread = student.get(path, base_url=BASE, headers=headers)
        self.assertEqual(thread.status_code, 200)
        self.assertEqual(thread.headers['Access-Control-Allow-Origin'], headers['Origin'])
        self.assertEqual([message['sender'] for message in thread.json['messages']], ['student', 'teacher'])
        self.assertEqual(other_student.get(path, base_url=BASE, headers=headers).status_code, 404)
        followup = dict(csrf=thread.json['csrf'], nonce=thread.json['nonce'], reply='Here is my follow-up.')
        self.assertEqual(student.post(path, base_url=BASE, data=followup,
                                      headers={**headers, 'Origin': 'http://evil.example'}).status_code, 403)
        reply = student.post(path, base_url=BASE, data=followup, headers=headers)
        self.assertTrue(reply.json['sent'])
        self.assertEqual(reply.json['messages'][-1]['body'], followup['reply'])
        self.assertIn(followup['reply'], teacher.get('/messages/'+str(ident),base_url=BASE).get_data(as_text=True))
        # Another process can read the committed message from the on-disk store.
        import sqlite3
        with sqlite3.connect(app.config['MESSAGE_DB']) as c:self.assertEqual(c.execute('SELECT count(*) FROM replies').fetchone()[0],2)
    def test_teacher_trash_preserves_student_conversation(self):
        student = app.test_client()
        teacher = staff()
        subject = 'Conversation to clean up'
        form = student.get('/contact', base_url=BASE, headers={'Accept': 'application/json'}).json
        data = dict(csrf=form['csrf'], nonce=form['nonce'], student_name='Student',
                    student_email='student@example.edu', teacher='leslie-b-jones',
                    subject=subject, note='Can I transfer this course?')
        self.assertEqual(student.post('/contact', base_url=BASE, data=data).status_code, 303)
        note_id = student.get('/api/student-notes', base_url=BASE).json['sent'][0]['id']
        inbox = teacher.get('/messages', base_url=BASE).get_data(as_text=True)
        csrf = Form(inbox).values['csrf']
        path = f'/messages/{note_id}/trash'
        move = dict(csrf=csrf, folder='received', action='move')
        self.assertEqual(student.post(path, base_url=BASE, data=move).status_code, 403)
        self.assertEqual(teacher.post(path, base_url=BASE, data={**move, 'csrf': 'bad'}).status_code, 403)
        self.assertEqual(teacher.post(path, base_url=BASE, data=move).status_code, 303)
        self.assertNotIn(subject, teacher.get('/messages', base_url=BASE).get_data(as_text=True))
        self.assertNotIn(subject, teacher.get('/', base_url=BASE).get_data(as_text=True))
        self.assertIn(subject, teacher.get('/messages?folder=trash', base_url=BASE).get_data(as_text=True))
        student_path = f'/contact/{note_id}'
        thread = student.get(student_path, base_url=BASE)
        self.assertIn(subject, thread.get_data(as_text=True))
        restore = dict(csrf=csrf, folder='trash', action='restore')
        self.assertEqual(teacher.post(path, base_url=BASE, data=restore).status_code, 303)
        self.assertIn(subject, teacher.get('/messages', base_url=BASE).get_data(as_text=True))
        self.assertEqual(teacher.post(path, base_url=BASE, data=move).status_code, 303)
        reply = Form(thread.get_data(as_text=True)).values
        reply['reply'] = 'I found the syllabus.'
        response = student.post(student_path, base_url=BASE, data=reply)
        self.assertEqual(response.status_code, 303)
        inbox = teacher.get('/messages', base_url=BASE).get_data(as_text=True)
        self.assertIn('I found the syllabus.', inbox)
        self.assertNotIn('Can I transfer this course?', inbox)
        self.assertNotIn(subject, teacher.get('/messages?folder=trash', base_url=BASE).get_data(as_text=True))

    def test_teacher_dropdown(self):
        client = app.test_client()
        response = client.get('/contact', base_url=BASE, headers={'Accept': 'application/json'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['teachers'], [{
            'username': 'leslie-b-jones',
            'name': 'Leslie B Jones — Head of Math Department'
        }])
        self.assertIn('Leslie B Jones', client.get('/contact', base_url=BASE).get_data(as_text=True))

    def test_pages(self):
        client=app.test_client()
        self.assertEqual(client.get('/student-dashboard',base_url=BASE).status_code,200)
        self.assertEqual(staff().get('/',base_url=BASE).status_code,200)
        response=client.get('/static/student-messages.js',base_url=BASE)
        self.assertEqual(response.status_code,200)
        response.close()
        self.assertEqual(client.get('/messages',base_url='http://evil.example').status_code,403)


import io
import json
from unittest.mock import patch
import course_uploads
class SubmissionTest(unittest.TestCase):
    def data(self, syllabus=b'limits derivatives integrals substitution exponential logarithmic trigonometric', approval='review'):
        data=dict(student_name='Test Student',student_id='123',school='Test College',targetCourse='MAC 2311 → MAT 260',
                  transient_form=(io.BytesIO(b'%PDF-1.4 test form'), 'form.pdf'),
                  courses=json.dumps([dict(number='MAC 2311',utNumber='MAT 260',approval=approval,mappingId='10',sourceId='20')]))
        if syllabus is not None:data['syllabus_0']=(io.BytesIO(syllabus),'syllabus.txt')
        return data
    def submit(self,data):
        if not hasattr(self, 'client'): self.client = app.test_client()
        return self.client.post('/applications',base_url=BASE,headers={'Origin':'http://127.0.0.1:3000'},data=data)
    def test_upload_and_retry(self):
        unavailable = self.submit({**self.data(), 'department': 'biology'})
        self.assertEqual(unavailable.status_code, 400)
        self.assertIn('Math Department', unavailable.json['error'])
        result=self.submit({**self.data(), 'department': 'math'});self.assertEqual(result.status_code,201,result.json)
        ident=result.json['application_id']
        page=staff().get('/applications/'+str(ident),base_url=BASE)
        self.assertIn('Syllabus match',page.get_data(as_text=True))
        with app.app_context():
            from app import database
            c=database();rows=course_uploads.read_courses(c,ident);c.close()
        download=staff().get(f'/applications/{ident}/courses/{rows[0]["id"]}/syllabus',base_url=BASE)
        self.assertIn(b'limits derivatives',download.data)
        retry=self.submit(self.data());self.assertEqual(retry.status_code,200);self.assertTrue(retry.json['duplicate'])
        changed=self.submit(self.data(b'limits only'));self.assertEqual(changed.status_code,201)
    def test_historical_and_validation(self):
        with patch('course_uploads.historical_match',return_value=True):
            result=self.submit(self.data(None,'TABLE'));self.assertEqual(result.status_code,201,result.json)
        page=staff().get('/applications/'+str(result.json['application_id']),base_url=BASE)
        self.assertIn('Historically approved',page.get_data(as_text=True))
        with patch('course_uploads.historical_match',return_value=False):
            result=self.submit(self.data(None,'TABLE'));self.assertEqual(result.status_code,400)
            self.assertIn('Attach the course syllabus', result.json['error'])
            # A table match that cannot be verified goes to department review when a syllabus is attached.
            result=self.submit(self.data(b'limits derivatives fallback','TABLE'));self.assertEqual(result.status_code,201,result.json)
        with patch('course_uploads.historical_match',side_effect=OSError('offline')):
            result=self.submit(self.data(None,'TABLE'));self.assertEqual(result.status_code,400)
            result=self.submit(self.data(b'limits derivatives offline','TABLE'));self.assertEqual(result.status_code,201,result.json)
        self.assertEqual(self.submit(self.data(None)).status_code,400)
        self.assertEqual(self.submit(self.data(b'')).status_code,400)
        data=self.data();data['courses']=json.dumps([dict(number='ENG 101',utNumber='AWR 101')])
        result=self.submit(data);self.assertEqual(result.status_code,201,result.json)
        page=staff().get('/applications/'+str(result.json['application_id']),base_url=BASE)
        self.assertIn('No comparison rubric',page.get_data(as_text=True))
    def test_mapping_evidence(self):
        course=dict(number='MAC 2311',utNumber='MAT 260',mappingId='10',sourceId='20')
        schools=[dict(Sender=dict(Name='Test College',InstitutionId=20))]
        source=dict(Prefix='MAC',Number='2311',UnfilteredCourse=dict(EndDate=None))
        target=dict(Prefix='MAT',Number='260',UnfilteredCourse=dict(EndDate=None))
        rows=[dict(Equivalency=dict(EquivalencyId=10,SourceCourses=[source],TargetCourses=[target]))]
        with patch('course_uploads.lookup',side_effect=[schools,rows]):self.assertTrue(course_uploads.historical_match(course,'Test College'))
        with patch('course_uploads.lookup',side_effect=[schools,rows]):self.assertFalse(course_uploads.historical_match({**course,'utNumber':'MAT 261'},'Test College'))
        source['UnfilteredCourse']['EndDate']='2020-01-01'
        with patch('course_uploads.lookup',side_effect=[schools,rows]):self.assertFalse(course_uploads.historical_match(course,'Test College'))
        with patch('course_uploads.lookup',return_value=schools):self.assertFalse(course_uploads.historical_match(course,'Wrong School'))

class TeacherUpdatesTest(unittest.TestCase):
    def test_score_boundaries(self):
        from app import match_color
        for score, color in [(0,'red'), (30,'red'), (40,'red'), (40.01,'yellow'), (75,'yellow'), (75.01,'green'), (100,'green')]:
            self.assertEqual(match_color(score), color)

    def test_preview_and_optional_historical_upload(self):
        case=SubmissionTest()
        data=case.data(b'<script>alert(1)</script> limits derivatives', 'TABLE')
        with patch('course_uploads.historical_match', return_value=True):
            result=case.submit(data)
        self.assertEqual(result.status_code,201,result.json)
        ident=result.json['application_id']
        with app.app_context():
            from app import database
            connection=database();courses=course_uploads.read_courses(connection,ident);connection.close()
        self.assertEqual(courses[0]['filename'],'syllabus.txt')
        path=f'/applications/{ident}/courses/{courses[0]["id"]}/syllabus'
        client=staff()
        response=client.get(path+'?preview=1',base_url=BASE)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.mimetype,'text/plain')
        self.assertIn(b'<script>',response.data)
        self.assertEqual(response.headers['X-Content-Type-Options'],'nosniff')
        self.assertIn('attachment',client.get(path,base_url=BASE).headers['Content-Disposition'])
        page=client.get('/applications/'+str(ident),base_url=BASE).get_data(as_text=True)
        self.assertIn('Student-uploaded syllabus', page)
        self.assertIn('/reference-syllabi/MAT-260', page)
        self.assertLess(page.index('id="syllabi"'), page.index('id="submittedPdfTitle"'))
        reference = staff().get('/reference-syllabi/MAT-260', base_url=BASE)
        self.assertEqual(reference.status_code, 200)
        self.assertEqual(reference.mimetype, 'application/pdf')
        reference.close()
        self.assertEqual(app.test_client().get('/reference-syllabi/MAT-260', base_url=BASE).status_code, 302)
        origin = 'http://127.0.0.1:3000'
        catalog = app.test_client().get('/api/student-reference-courses', base_url=BASE,
                                       headers={'Origin': origin})
        self.assertEqual(catalog.status_code, 200)
        self.assertEqual(catalog.headers['Access-Control-Allow-Origin'], origin)
        self.assertEqual(catalog.json['courses'], ['MAT 155', 'MAT 160', 'MAT 170', 'MAT 201',
                                                  'MAT 225', 'MAT 260', 'MAT 261'])
        self.assertIn('preview=pdf', page)
        self.assertIn('Historically approved',page)

    def test_pdf_and_docx_previews(self):
        from reportlab.pdfgen.canvas import Canvas
        import zipfile
        pdf=io.BytesIO();canvas=Canvas(pdf);canvas.drawString(40,700,'Course syllabus: limits and derivatives');canvas.save()
        docx=io.BytesIO()
        with zipfile.ZipFile(docx,'w') as archive:
            archive.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Course syllabus: integration and limits</w:t></w:r></w:p></w:body></w:document>')
        for filename,content,mimetype in [('course.pdf',pdf.getvalue(),'application/pdf'),('course.docx',docx.getvalue(),'text/plain')]:
            case=SubmissionTest();data=case.data();data['syllabus_0']=(io.BytesIO(content),filename)
            response=case.submit(data);self.assertEqual(response.status_code,201,response.json)
            ident=response.json['application_id']
            with app.app_context():
                from app import database
                connection=database();courses=course_uploads.read_courses(connection,ident);connection.close()
            path=f'/applications/{ident}/courses/{courses[0]["id"]}/syllabus?preview=1'
            preview=staff().get(path,base_url=BASE)
            self.assertEqual(preview.status_code,200)
            self.assertEqual(preview.mimetype,mimetype)
            if filename.endswith('.pdf'):
                self.assertEqual(preview.data,content)
                self.assertTrue(preview.headers['Content-Disposition'].startswith('inline'))
            else:
                self.assertIn(b'Course syllabus: integration',preview.data)
                from pypdf import PdfReader
                pdf_preview = staff().get(path.replace('preview=1', 'preview=pdf'), base_url=BASE)
                self.assertEqual(pdf_preview.status_code, 200)
                self.assertEqual(pdf_preview.mimetype, 'application/pdf')
                preview_text = PdfReader(io.BytesIO(pdf_preview.data)).pages[0].extract_text()
                self.assertIn('Course syllabus: integration and limits', preview_text)

    def test_teacher_starts_conversation(self):
        student=app.test_client();teacher=staff();other=app.test_client()
        data=student.get('/contact',base_url=BASE,headers={'Accept':'application/json'}).json
        payload=dict(csrf=data['csrf'],nonce=data['nonce'],student_name='Compose Student',student_email='compose@example.edu',teacher='leslie-b-jones',subject='Initial hello',note='Hello')
        student.post('/contact',base_url=BASE,headers={'Accept':'application/json'},data=payload)
        student_note=student.get('/api/student-notes',base_url=BASE).json['sent'][0]['id']
        page=teacher.get('/messages?compose=1',base_url=BASE)
        self.assertEqual(page.status_code,200)
        self.assertIn('Compose Student',page.get_data(as_text=True))
        form=Form(page.get_data(as_text=True)).values
        form.update(student=str(student_note),subject='Please review these notes',note='Here are your next steps.')
        self.assertEqual(teacher.post('/messages',base_url=BASE,data={**form,'csrf':'wrong'}).status_code,403)
        self.assertEqual(teacher.post('/messages',base_url=BASE,data=form).status_code,303)
        self.assertEqual(teacher.post('/messages',base_url=BASE,data=form).status_code,303)
        notes=student.get('/api/student-notes',base_url=BASE).json
        self.assertEqual(len(notes['received']),1)
        self.assertEqual(len(notes['sent']),1)
        self.assertEqual(notes['received'][0]['subject'],form['subject'])
        self.assertEqual(other.get('/api/student-notes',base_url=BASE).json['received'],[])
        new_id=notes['received'][0]['note_id']
        thread=student.get('/contact/'+str(new_id),base_url=BASE)
        reply=Form(thread.get_data(as_text=True)).values;reply['reply']='Thank you, Dr Jones.'
        self.assertEqual(student.post('/contact/'+str(new_id),base_url=BASE,data=reply).status_code,303)
        self.assertIn('Thank you, Dr Jones.',teacher.get('/messages',base_url=BASE).get_data(as_text=True))
        sent=teacher.get('/messages?folder=sent',base_url=BASE).get_data(as_text=True)
        self.assertIn(form['subject'],sent)
        self.assertEqual(teacher.get('/messages?folder=invalid',base_url=BASE).status_code,400)

def request_code(client, email):
    """Ask for a sign-in code; returns (response, code) with email sending faked."""
    csrf=client.get('/api/student-account',base_url=BASE).json['csrf']
    with patch('mailer.send_code') as send:
        response=client.post('/student/code',base_url=BASE,data={'csrf':csrf,'email':email})
    return response,(send.call_args[0][1] if send.called else None)

def verify_code(client, email, code):
    csrf=client.get('/api/student-account',base_url=BASE).json['csrf']
    return client.post('/student/verify',base_url=BASE,data={'csrf':csrf,'email':email,'code':code})

def student_auth(client, email):
    response,code=request_code(client,email)
    return verify_code(client,email,code) if code else response

class RequestStatusTest(unittest.TestCase):
    def test_submission_approval_download(self):
        import base64, re
        from PIL import Image, ImageDraw
        from pypdf import PdfReader
        from datetime import date
        source=(Path(__file__).resolve().parents[1]/'projectphantom-local/public/app.js').read_text()
        template=source[source.index('function transientTemplate()'):]
        encoded=re.search(r'atob\([\"\']([^\"\']+)',template).group(1)
        from pypdf import PdfWriter
        writer=PdfWriter();writer.clone_document_from_reader(PdfReader(io.BytesIO(base64.b64decode(encoded))))
        writer.update_page_form_field_values(None, {'Student Name':'TEST STUDENT','Institution or Exam':'TEST COLLEGE','Year':'2027','Course Number (1)':'MAC 2311','Course Title (1)':'Calculus I','Credit Hours (1)':'4'}, auto_regenerate=False)
        original_output=io.BytesIO();writer.write(original_output);pdf=original_output.getvalue()
        image=Image.new('RGBA',(900,180),(0,0,0,0))
        draw=ImageDraw.Draw(image)
        draw.text((20,40),'TEST SIGNATURE ONLY',fill='black',stroke_width=1)
        signature=io.BytesIO();image.save(signature,format='PNG')
        signature_value='data:image/png;base64,'+base64.b64encode(signature.getvalue()).decode()
        student=app.test_client();other=app.test_client();teacher=staff()
        case=SubmissionTest();data=case.data();data['transient_form']=(io.BytesIO(pdf),'form.pdf')
        submitted=student.post('/applications',base_url=BASE,headers={'Origin':'http://127.0.0.1:3000'},data=data)
        self.assertEqual(submitted.status_code,201,submitted.json)
        self.assertEqual(submitted.headers['Access-Control-Allow-Credentials'],'true')
        ident=submitted.json['application_id']
        headers = {'Origin': 'http://127.0.0.1:3000'}
        signed_out = student.get('/api/student-applications', base_url=BASE, headers=headers)
        self.assertEqual(signed_out.status_code, 401)
        self.assertEqual(signed_out.headers['Access-Control-Allow-Origin'], headers['Origin'])
        self.assertEqual(student_auth(student, 'status.test@spartans.ut.edu').status_code, 200)
        pending = student.get('/api/student-applications', base_url=BASE, headers=headers)
        self.assertEqual(pending.status_code, 200)
        self.assertEqual(pending.headers['Access-Control-Allow-Origin'], headers['Origin'])
        self.assertEqual(pending.json['applications'][0]['status'], 'pending')
        queue = teacher.get('/', base_url=BASE).get_data(as_text=True)
        self.assertIn(f'/applications/{ident}"', queue)
        self.assertNotIn('John Doe', queue)
        self.assertEqual(student.get('/api/student-account', base_url=BASE).json['email'], 'status.test@spartans.ut.edu')
        self.assertEqual(other.get('/api/student-applications', base_url=BASE, headers=headers).status_code, 401)
        self.assertEqual(student_auth(other, 'other.test@spartans.ut.edu').status_code, 200)
        self.assertEqual(other.get('/api/student-applications', base_url=BASE).json['applications'], [])
        path=f'/student-applications/{ident}/download'
        self.assertEqual(student.get(path,base_url=BASE).status_code,409)
        self.assertEqual(other.get(path,base_url=BASE).status_code,404)
        review=teacher.get('/applications/'+str(ident),base_url=BASE)
        fields=Form(review.get_data(as_text=True)).values
        missing=teacher.post('/applications/'+str(ident),base_url=BASE,data={**fields,'decision':'accepted'})
        self.assertEqual(missing.status_code,400)
        self.assertEqual(student.get('/api/student-applications',base_url=BASE).json['applications'][0]['status'],'pending')
        approved=teacher.post('/applications/'+str(ident),base_url=BASE,data={**fields,'decision':'accepted','teacher_signature':signature_value,'comments':'Ready for the Registrar.'})
        self.assertEqual(approved.status_code,302,approved.get_data(as_text=True)[:500])
        requests=student.get('/api/student-applications',base_url=BASE).json['applications']
        self.assertEqual(requests[0]['status'],'accepted');self.assertTrue(requests[0]['download_ready'])
        approved_revision = requests[0]['reviewed_at']
        self.assertTrue(approved_revision)
        response=student.get(path,base_url=BASE);self.assertEqual(response.status_code,200)
        reader=PdfReader(io.BytesIO(response.data));original=PdfReader(io.BytesIO(pdf))
        fields_after=reader.get_fields()
        self.assertEqual(len(reader.pages),len(original.pages))
        self.assertNotIn('Faculty Advisor Signature (Required)',fields_after)
        self.assertEqual(fields_after['Faculty Advisor Signature: Date']['/V'],date.today().strftime('%m/%d/%Y'))
        for name,field in original.get_fields().items():
            if name not in ('Faculty Advisor Signature (Required)','Faculty Advisor Signature: Date'):
                self.assertIn(name,fields_after)
                self.assertEqual(field.get('/V'),fields_after[name].get('/V'))
        self.assertTrue(reader.pages[0]['/Resources'].get('/XObject'))
        self.assertIn('attachment',response.headers['Content-Disposition'])
        preview_path = path + '?preview=1'
        preview = student.get(preview_path, base_url=BASE)
        self.assertEqual(preview.status_code, 200)
        self.assertIn('inline', preview.headers['Content-Disposition'])
        self.assertEqual(preview.data, response.data)
        self.assertEqual(other.get(preview_path, base_url=BASE).status_code, 404)
        self.assertEqual(other.get(path,base_url=BASE).status_code,404)
        if os.environ.get('PHANTOM_PDF_TEST_OUTPUT'):
            Path(os.environ['PHANTOM_PDF_TEST_OUTPUT']).write_bytes(response.data)
        dashboard=teacher.get('/',base_url=BASE).get_data(as_text=True)
        self.assertIn('Pending <span>',dashboard)
        self.assertNotIn('/applications/'+str(ident)+'"',dashboard)
        self.assertIn('Application Inbox', dashboard)
        self.assertIn('Open inbox', dashboard)
        self.assertIn('Review Applications', dashboard)
        self.assertIn('Reviewed Applications', dashboard)
        self.assertIn('href="/messages"', dashboard)
        self.assertIn('Contact Student', dashboard)
        reviewed = teacher.get('/?folder=reviewed', base_url=BASE).get_data(as_text=True)
        self.assertIn(f'/applications/{ident}"', reviewed)
        declined=teacher.post('/applications/'+str(ident),base_url=BASE,data={**fields,'decision':'declined','comments':'Recheck course details.'})
        self.assertEqual(declined.status_code,302)
        self.assertEqual(student.get(path,base_url=BASE).status_code,409)
        decision = student.get('/api/student-applications', base_url=BASE, headers=headers).json['applications'][0]
        self.assertEqual(decision['status'], 'declined')
        self.assertEqual(decision['comments'], 'Recheck course details.')
        self.assertFalse(decision['download_ready'])
        self.assertNotEqual(decision['reviewed_at'], approved_revision)

    def test_empty_signature_rejected(self):
        from approved_forms import signature_image
        from PIL import Image
        import base64
        image=io.BytesIO();Image.new('RGBA',(900,180),(0,0,0,0)).save(image,format='PNG')
        with self.assertRaises(ValueError):signature_image('data:image/png;base64,'+base64.b64encode(image.getvalue()).decode())

if __name__=='__main__': unittest.main()


class StudentAccountTest(unittest.TestCase):
    def test_domain_code_login_and_claim(self):
        browser=app.test_client()
        for bad in ('someone@gmail.com','x@spartans.ut.edu.evil.com','x@ut.edu'):
            response,code=request_code(browser,bad)
            self.assertEqual(response.status_code,400,bad);self.assertIsNone(code)
        self.assertEqual(browser.get('/api/student-applications',base_url=BASE).status_code,401)
        self.assertEqual(browser.get('/student-applications/1/download',base_url=BASE).status_code,401)
        self.assertEqual(browser.post('/student/code',base_url=BASE,data={'csrf':'bad','email':'a@spartans.ut.edu'}).status_code,403)
        response,code=request_code(browser,'Claim.Test@Spartans.UT.edu')
        self.assertEqual(response.status_code,200);self.assertRegex(code,r'^\d{6}$')
        self.assertEqual(verify_code(browser,'claim.test@spartans.ut.edu','000000' if code!='000000' else '111111').status_code,400)
        made=verify_code(browser,'claim.test@spartans.ut.edu',code)
        self.assertEqual(made.status_code,200);self.assertEqual(made.json['email'],'claim.test@spartans.ut.edu')
        self.assertEqual(verify_code(browser,'claim.test@spartans.ut.edu',code).status_code,400)  # codes are single-use
        self.assertEqual(browser.get('/api/student-account',base_url=BASE).json['email'],'claim.test@spartans.ut.edu')
        self.assertEqual(browser.get('/api/student-applications',base_url=BASE).json['applications'],[])
        csrf=browser.get('/api/student-account',base_url=BASE).json['csrf']
        self.assertEqual(browser.post('/student/logout',base_url=BASE,data={'csrf':csrf}).status_code,200)
        self.assertEqual(browser.get('/api/student-applications',base_url=BASE).status_code,401)
        # An anonymous submission on a new browser moves to the account at sign-in.
        laptop=app.test_client()
        sent=laptop.post('/applications',base_url=BASE,headers={'Origin':'http://127.0.0.1:3000'},data=SubmissionTest().data())
        self.assertEqual(sent.status_code,201,sent.json)
        self.assertEqual(laptop.get('/api/student-applications', base_url=BASE).status_code, 401)
        self.assertEqual(student_auth(laptop,'claim.test@spartans.ut.edu').status_code,200)
        ids=[a['id'] for a in laptop.get('/api/student-applications',base_url=BASE).json['applications']]
        self.assertEqual(ids,[sent.json['application_id']])
        # Third code for this address in the window; the account now shows on the first browser too.
        self.assertEqual(student_auth(browser,'claim.test@spartans.ut.edu').status_code,200)
        self.assertEqual([a['id'] for a in browser.get('/api/student-applications',base_url=BASE).json['applications']],ids)
        # Signing in as someone else here must not hand them the first student's requests.
        self.assertEqual(student_auth(browser,'second.test@spartans.ut.edu').status_code,200)
        self.assertEqual(browser.get('/api/student-applications',base_url=BASE).json['applications'],[])

    def test_limits_and_send_failure(self):
        browser=app.test_client()
        response,code=request_code(browser,'tries.test@spartans.ut.edu')
        wrong='000000' if code!='000000' else '111111'
        for _ in range(5):
            self.assertEqual(verify_code(browser,'tries.test@spartans.ut.edu',wrong).status_code,400)
        self.assertEqual(verify_code(browser,'tries.test@spartans.ut.edu',code).status_code,400)  # locked after 5 tries
        # There is no per-student limit, so a locked-out student can ask for another code right away.
        for _ in range(3):request_code(browser,'tries.test@spartans.ut.edu')
        response,code=request_code(browser,'tries.test@spartans.ut.edu')
        self.assertEqual(response.status_code,200)
        self.assertEqual(verify_code(browser,'tries.test@spartans.ut.edu',code).status_code,200)
        csrf=browser.get('/api/student-account',base_url=BASE).json['csrf']
        with patch('mailer.send_code',side_effect=RuntimeError('Could not send the code. Try again in a minute.')):
            failed=browser.post('/student/code',base_url=BASE,data={'csrf':csrf,'email':'down.test@spartans.ut.edu'})
        self.assertEqual(failed.status_code,503)

    def test_mailersend_request(self):
        import mailer
        with patch.dict(os.environ,{'MAILERSEND_API_KEY':'test-key','MAILERSEND_FROM':'noreply@example.test'}), patch('mailer.urlopen') as urlopen:
            urlopen.return_value.__enter__.return_value.status=202
            mailer.send_code('a@spartans.ut.edu','123456')
        sent=urlopen.call_args[0][0]
        self.assertEqual(sent.full_url,'https://api.mailersend.com/v1/email')
        self.assertEqual(sent.get_header('Authorization'),'Bearer test-key')
        body=json.loads(sent.data)
        self.assertEqual(body['to'],[{'email':'a@spartans.ut.edu'}]);self.assertIn('123456',body['text'])
        with patch.dict(os.environ,{'MAILERSEND_API_KEY':''}), patch('mailer.CONFIG',Path(TEMP.name)/'missing.json'):
            with self.assertRaises(RuntimeError):mailer.send_code('a@spartans.ut.edu','123456')


class TeacherSeparationTest(unittest.TestCase):
    def test_students_cannot_open_teacher_pages(self):
        student=app.test_client()
        self.assertEqual(student_auth(student,'separate.test@spartans.ut.edu').status_code,200)
        for path in ('/','/review','/applications/1','/applications/1/syllabus','/applications/1/courses/1/syllabus','/messages','/messages/1'):
            for client in (student,app.test_client()):
                response=client.get(path,base_url=BASE)
                self.assertEqual(response.status_code,302,path)
                self.assertEqual(response.headers['Location'],'http://127.0.0.1:3000/staff-login.html')
        self.assertEqual(student.post('/applications/1',base_url=BASE,data={'decision':'accepted'}).status_code,403)
        self.assertEqual(student.post('/messages',base_url=BASE,data={}).status_code,403)
        self.assertEqual(student.get('/student-dashboard',base_url=BASE).status_code,200)
        self.assertEqual(student.get('/api/student-applications',base_url=BASE).status_code,200)
        contact=student.get('/contact',base_url=BASE).get_data(as_text=True)
        self.assertNotIn('href="/messages"',contact)

    def test_staff_roles(self):
        self.assertEqual(staff('registrar').get('/',base_url=BASE).status_code,200)
        self.assertIn('href="/messages"',staff().get('/messages',base_url=BASE).get_data(as_text=True))
        temp=app.test_client()
        accounts.create_user('temp-faculty','staff password 123','faculty','Temp')
        temp.set_cookie('phantom_session',accounts.login('temp-faculty','staff password 123'),domain='127.0.0.1')
        self.assertEqual(temp.get('/',base_url=BASE).status_code,302)  # must change password first


class StudentSiteSignInTest(unittest.TestCase):
    def test_student_site_can_sign_in_cross_origin(self):
        browser = app.test_client()
        origin = {'Origin': 'http://127.0.0.1:3000'}
        account = browser.get('/api/student-account', base_url=BASE, headers=origin)
        self.assertEqual(account.headers['Access-Control-Allow-Origin'], origin['Origin'])
        self.assertEqual(account.headers['Access-Control-Allow-Credentials'], 'true')
        csrf = account.json['csrf']
        with patch('mailer.send_code') as send:
            response = browser.post('/student/code', base_url=BASE, headers=origin,
                                    data={'csrf': csrf, 'email': 'site.test@spartans.ut.edu'})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.headers['Access-Control-Allow-Origin'], origin['Origin'])
        code = send.call_args[0][1]
        denied = browser.post('/student/verify', base_url=BASE, headers={'Origin': 'http://evil.example'},
                              data={'csrf': csrf, 'email': 'site.test@spartans.ut.edu', 'code': code})
        self.assertEqual(denied.status_code, 403)
        verified = browser.post('/student/verify', base_url=BASE, headers=origin,
                                data={'csrf': csrf, 'email': 'site.test@spartans.ut.edu', 'code': code})
        self.assertEqual(verified.status_code, 200, verified.json)
        self.assertEqual(browser.get('/api/student-applications', base_url=BASE, headers=origin).status_code, 200)

    def test_sample_application_hidden_but_older_requests_shown(self):
        import sqlite3
        teacher = staff()
        teacher.get('/', base_url=BASE)
        with sqlite3.connect(app.config['DATABASE']) as c:
            c.execute("""INSERT INTO applications (student_name, student_email, student_id, transfer_institution,
                         equivalent_course, request_date, match_score) VALUES
                         ('Older Request', 'older@spartans.ut.edu', '42', 'Older College', 'MAT 260', '10/01/2026', 0)""")
        queue = teacher.get('/?folder=all', base_url=BASE).get_data(as_text=True)
        self.assertIn('Older Request', queue)
        self.assertNotIn('John Doe', queue)

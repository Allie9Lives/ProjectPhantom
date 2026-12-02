# Contact and syllabus uploads

Use the existing local servers:

- Transfer Explorer: http://127.0.0.1:3000/
- Student dashboard with messages: http://127.0.0.1:5000/student-dashboard
- Teacher dashboard: http://127.0.0.1:5000/

Restart TeacherEndUI/app.py after updating the files. Refresh Transfer Explorer to load the updated form.

## Messages

Contact a Teacher has one recipient: Leslie B Jones, Head of Math Department. The local teacher inbox opens without signing in. No faculty account setup is required for this version.

Students can send notes and reply from Inbox & Forms. The student history belongs to the current browser session cookie because this project does not yet have student accounts. Use the same browser and address for replies. Clearing cookies removes access to that history. Messages are saved in SQLite; they are not emails.

## Transient applications

Each course has its own syllabus file input and corresponding UTampa course number. PDF, DOCX, and TXT are accepted, up to 10 MB each. Downloads still work without a syllabus; sending for review requires the syllabus unless the server verifies an active mapping from Transfer Explorer.

Use Transfer Explorer's existing Add Selected Courses action for historical mappings. The teacher server checks the school, source courses, target courses, mapping ID, and dates through the existing port 3000 proxy. Manually selecting TABLE does not bypass the check. If verification is unavailable, retry or choose department review and upload the syllabus.

The teacher sees each syllabus download and its match percentage using the existing Resources/course_matching.py function. Its seven math-course rubrics are unchanged. Courses without a rubric are marked for teacher review; a percentage is not invented. This keyword-evidence percentage is not an approval decision.

The original transient PDF remains in the existing application view. New course files and results are stored alongside it, with no deletion of existing applications. A changed syllabus is treated as a changed submission; identical retries remain deduplicated.

## Validation

Run tests with the project's Python environment:

    python tests/test_contact_and_syllabi.py

Tests use temporary databases, the fixed teacher recipient and mocked equivalency responses. They do not send real messages or call the live equivalency service.

## Request status and approved PDFs

New submissions appear under Inbox → Requests in the connected student dashboard. Keep using the same browser and hostname for Transfer Explorer and the dashboard. Submissions made before browser ownership was added remain in the teacher dashboard but cannot safely be assigned to a student's inbox automatically.

The teacher dashboard opens Pending first. To approve, draw a faculty advisor signature and select Approve & Sign. The server places that drawing and the current date in the original form's faculty advisor section; the remaining fields and policy page are preserved. No signature is generated on the teacher's behalf.

The student's status changes from Submitted · Pending to Approved. Download PDF becomes available only for an approved, signed request owned by that browser. The instructions tell the student to check the form, add their own signature if missing, and send it to the Office of the Registrar. Send is a UI placeholder: clicking it explains that email is not connected and does not send anything.

Existing unsigned approvals need the teacher to open the request and approve with a drawn signature. Only new submissions have a student browser association.

# ProjectPhantom local website

## Integrated team site

The current visual theme draws on UTampa's red, charcoal, white navigation and campus photography. Edit `public/home-template.html` for the landing page and `public/phantom-theme.css` for shared styling. `build_team_assets.py` publishes the landing template and the team's syllabus page. Campus photo: University of Tampa, `Homepage-what-sets-us-apart-2.jpg`, from ut.edu. The bundled photo avoids a runtime dependency on the university website.

The home page now uses Vivian's Studentportal design. `/explorer.html` contains live course search, the transient PDF application and the authenticated staff review workspace incorporating Jaeden's review design. `/syllabus-review.html` connects the team's PDF/DOCX/TXT upload UI to the math-course keyword matcher on the same origin. `/support.html` completes the communications navigation with Registrar and general education contact links.

Source UI files remain in `UIs/`. Run `python3 build_team_assets.py` after updating them to refresh the deployed pages and bundled matcher/extraction code. Generated files are committed so Vercel can deploy without accessing folders outside its project root. Syllabus requests use `/api/syllabus-match` on both local and Vercel servers, with a 3 MB file limit to fit Vercel request limits after base64 encoding. Keyword scores are not approval decisions. Inbox panels explain that messaging is not connected; no sample inbox or teacher decision is presented as real student data.

Staff entry is available from Home's navigation. Students can open the application directly at `/explorer.html#application`. Home and support links are also available inside the explorer.

Open **http://127.0.0.1:3000/** while the server is running. This is the live site, not the older test fixture on port 8765. No Tampermonkey installation is needed.

## Start again on this Mac

Double-click `Start-ProjectPhantom.command`. Keep its Terminal window open. Press Control-C in that window to stop the server. If it is already running, just open the site.

Alternatively, from this folder run:

```sh
python3 server.py
```

Python 3.9+ is required. Install the PDF and certificate dependencies with `python3 -m pip install -r requirements.txt`. TLS certificate verification stays enabled. This Mac already has it installed.

## Included

- Live school search, highest-supported/alphabetical sorting, pagination and course filters.
- School favicon badges and destination colors.
- Course selection and autofill into the transient application.
- Original UTampa two-page PDF filled locally in the browser, including optional drawn signatures.
- Debug controls for destination changes and opening the original CollegeTransfer widget in a separate tab.

The PDF application is UTampa-specific. Drafts remain only in page memory; download before refreshing or closing. Missing source credit hours still need student input. Student drafts are generated in the browser. Staff review uploads send the PDF and reviewer signature to this local server, never to CollegeTransfer.

## API connection

The Python server makes read-only requests to the same CollegeTransfer data service used by the userscript and keeps API keys out of the browser bundle. Current widget keys are included as defaults in `server.py` for this local prototype. Override them with `COLLEGETRANSFER_SCHOOL_KEY` and `COLLEGETRANSFER_COURSE_KEY` if supported credentials are supplied. This is not a claim of authorization for public API redistribution.

API results are cached in server memory for five minutes; favicons for one day. Restart to clear the cache. Internet access is required. The server binds only to 127.0.0.1 and exposes only the app assets, account/review routes, two fixed API routes and favicon lookup. It is intended for local testing, not public deployment.

Change the port with `PORT=3001 python3 server.py` if needed.

## Files

- `server.py`: local server and fixed upstream API routes.
- `public/index.html`: website entry page.
- `public/app.js`: application UI, PDF library and original form template.
- `Start-ProjectPhantom.command`: Mac launcher.

No sample student data is included in the application.

## Staff review

Open **Staff account** at the top right. The initial username is `admin` and password is `password`; first sign-in requires a new password of at least 12 characters. Passwords are stored as salted PBKDF2 hashes, never plaintext. Sessions expire after four hours. Admins can create staff accounts in the administrator-only Account Management tab, each requiring an initial password change. Faculty advisors and registrars cannot create accounts; the server enforces this restriction. All roles can change their own password under Settings beside Sign out in the account dropdown.

In **Review applications**, upload the exported fillable PDF. Student answers and course rows appear immediately; **View PDF** opens the original including signatures. Scanned or flattened PDFs are not supported. Review the original, choose your authorized role, draw your signature and approve or reject. Approval fills that role’s original signature/date area. Both decisions append a signed decision record; rejection leaves the original approval signature lines blank. Original form and policy pages are preserved.

Review PDFs are held temporarily in server memory and accessible for up to one hour; signing out or restarting clears them. Accounts, hashed sessions and a minimal activity log are stored in `private/accounts.sqlite3`. Keep this folder private and exclude it from shared copies. The initial password only applies to a new database.

This is a local testing application, not an independently audited system for public deployment.

Account Management lists names, usernames, roles and registration dates. New staff accounts require a full name. Older accounts show Not recorded for previously unstored details. Deleting an account requires confirmation, revokes sessions, and clears its pending review PDFs. Self-deletion and deleting the last administrator are blocked.

Course queries sort by equivalency ID followed by source-row ID to avoid upstream timeouts seen with Penn State. Selected courses appear in a sticky panel above results, with removal controls and the application button.

## Teacher review workspace

Application Review incorporates TeacherEndUI’s student overview, side-by-side syllabuses, and reviewer comments into the existing authenticated approval workflow. Upload the application, choose a course row, then add a transfer and UTampa syllabus PDF (up to 20 MB each). Each course retains its own pair while the application is open. PDFs render locally with bundled PDF.js and page controls; Open PDF provides a full-size view. No fixed match percentage or automatic decision is shown. The reviewer name defaults to the account name when available.

Syllabuses are held only in browser memory; a new application, sign-out, reload, or closed tab clears them. They are not attached to the exported decision PDF. Comments and signatures continue to use the existing approval/rejection export. PDF.js is bundled under its license in public/vendor/pdfjs-LICENSE.txt.

## Local topic checklist and student shortcuts

Under Compare syllabuses, expand Check syllabus topics. Enter one topic per line with alternate phrases separated by |, or choose the editable Calculus I starter. Text is extracted locally from the selected course’s PDFs; evidence includes page numbers. No additional API, AI service, or OCR is used. Not found is not a judgment of course content; scanned/image-only pages require manual inspection. Topic checking is limited to 40 topics and 100 pages per file. Lists are separate for each course and cleared with the application.

Student quick start links directly to course search and the existing application form. No inbox or submission service is implied.

Registered users now includes last successful sign-in (backfilled from available login records), enabled/disabled/password-setup status, unexpired session counts, search, refresh, and recent account actions. Administrators can disable/enable access, revoke sessions, or delete an account after password confirmation. Disabling access blocks future logins and revokes sessions; enabling also clears old sessions. Self-disabling/deletion and removal of the last enabled administrator are blocked. Times display in the browser’s local timezone; session counts do not indicate live presence. No additional external services are used.

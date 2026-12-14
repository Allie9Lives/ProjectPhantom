Project Phantom: Transfer Credit & Syllabus Comparison System

Welcome to Project Phantom! This is our collaborative software engineering project designed to streamline the transfer credit evaluation process for students and academic advisors. By leveraging automated text parsing, concept matching algorithms, and a web-based dashboard interface, Project Phantom helps institutions compare incoming course syllabi against existing course requirements.

Features

Automated Syllabus Matching: Parses and compares course descriptions and syllabi (e.g., Mathematics, Computer Science, and General Education requirements) to calculate equivalency scores.

Student & Teacher Portals: Dedicated interfaces for students to track transfer requests and for faculty/reviewers to evaluate syllabi and manage equivalency databases.

Database & API Integration: Uses lightweight backend routing and local storage/SQLite databases to track course mappings and user accounts.

Document Parsing Support: Handles various file formats including text files, PDF syllabi, and structured data mappings.

Project Structure

ProjectPhantom-main/
├── projectphantom-local/       # Main local web application codebase
│   ├── api/                   # Serverless / API routing endpoints
│   ├── public/                # Frontend static assets, HTML, and JS views
│   ├── server.py              # Flask / Python backend server
│   ├── accounts.py            # User authentication & role management
│   ├── reviews.py             # Syllabus review logic
│   ├── syllabus_match.py      # Core concept matching & comparison algorithms
│   └── requirements.txt       # Python dependencies
├── Resources/                 # Course sample files, rubrics, and test syllabi
└── TeacherEndUI/              # Administrative reviewer views and dashboard templates


Getting Started & Running Locally

To run Project Phantom on your local machine, follow these steps:

Clone the Repository:

git clone https://github.com/Allie9Lives/ProjectPhantom.git
cd ProjectPhantom/projectphantom-local


Install Dependencies:
Make sure you have Python 3 installed, then install the required packages:

pip install -r requirements.txt


Start the Application:
You can launch the local server using the startup script or by running the server directly:

python server.py


Alternatively, on macOS/Linux, you can execute:

./Start-ProjectPhantom.command


Access the Web Interface:
Open your browser and navigate to http://127.0.0.1:3000 (set PORT to change it) for the student portal and staff review.

The teacher dashboard and messaging (TeacherEndUI) is a separate Flask app on port 5000:

cd TeacherEndUI
python app.py

Then open http://127.0.0.1:5000.

Teacher pages need a staff account: sign in at http://127.0.0.1:3000/staff-login.html first, using the same hostname (127.0.0.1 or localhost) for both apps. Students use http://127.0.0.1:5000/student-dashboard and sign in with an @spartans.ut.edu email to track their applications; they cannot open teacher pages.

Student sign-in emails a 6-digit code through MailerSend. Set these before starting TeacherEndUI (never commit the key):

export MAILERSEND_API_KEY="your MailerSend API token"
export MAILERSEND_FROM="noreply@your-verified-domain"

Or save them in TeacherEndUI/private/mailersend.json (gitignored) as {"api_key": "...", "from": "..."}.

The sender must be on a domain verified in MailerSend. MailerSend's trial domain is limited (it may only deliver to your own account email), so verify your own domain before students rely on codes.


Hosting the teacher app online (Railway):

The student site runs on Vercel. The teacher app needs a host that keeps its disk, because it saves applications, messages and signed PDFs in SQLite. railway.json and TeacherEndUI/Dockerfile deploy it to Railway:

1. In Railway, create a project from this GitHub repo (repository root, no root directory).
2. Add a volume to the service, mounted at /data. Every database and the session key are kept there.
3. Set these variables on the service: PHANTOM_ADMIN_PASSWORD (staff password for username admin; changing it and redeploying resets that password), PHANTOM_STUDENT_SITE (the Vercel address, e.g. https://project-phantom-cyan.vercel.app), MAILERSEND_API_KEY and MAILERSEND_FROM.
4. Generate a public domain under Settings > Networking.
5. Put that domain in projectphantom-local/public/phantom-config.js (the hosted constant) and in the /department rewrite in projectphantom-local/vercel.json. Student pages call the teacher app through that rewrite, so their sign-in cookie stays on the Vercel site. Staff sign in at https://<railway domain>/staff/login.


Running Tests:
From the repository root, with the dependencies installed:

python -m unittest discover -s tests

Security & Accessibility Considerations

As part of our holistic system evaluation (Reflection 4), we have documented key engineering considerations for the repository:

Input Validation & File Sanitization: Ensuring strict checks on uploaded syllabus files to prevent arbitrary file upload vulnerabilities.

Role-Based Access Control (RBAC): Securing administrative reviewer endpoints so only authorized personnel can alter course equivalency mappings.

Accessibility (a11y): Incorporating semantic HTML, keyboard navigation support, and ARIA labels for dynamic UI components.

Team & Course Information

Course: Computer Science / Software Engineering Department

Team Members: Jack Ballard, Viviane Gunthel, Jaeden Pouchie, Kayla Riggall, and team members.

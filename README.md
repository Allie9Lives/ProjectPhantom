Project Phantom: Transfer Credit & Syllabus Comparison System

Welcome to Project Phantom! This is our collaborative capstone / software engineering project designed to streamline the transfer credit evaluation process for students and academic advisors. By leveraging automated text parsing, concept matching algorithms, and a web-based dashboard interface, Project Phantom helps institutions compare incoming course syllabi against existing course requirements.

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

git clone https://github.com/your-team/ProjectPhantom.git
cd ProjectPhantom-main/projectphantom-local


Install Dependencies:
Make sure you have Python 3 installed, then install the required packages:

pip install -r requirements.txt


Start the Application:
You can launch the local server using the startup script or by running the server directly:

python server.py


Alternatively, on macOS/Linux, you can execute:

./Start-ProjectPhantom.command


Access the Web Interface:
Open your browser and navigate to http://localhost:5000 (or the configured local port) to access the student portal and reviewer dashboard.

Security & Accessibility Considerations

As part of our holistic system evaluation (Reflection 4), we have documented key engineering considerations for the repository:

Input Validation & File Sanitization: Ensuring strict checks on uploaded syllabus files to prevent arbitrary file upload vulnerabilities.

Role-Based Access Control (RBAC): Securing administrative reviewer endpoints so only authorized personnel can alter course equivalency mappings.

Accessibility (a11y): Incorporating semantic HTML, keyboard navigation support, and ARIA labels for dynamic UI components.

Team & Course Information

Course: Computer Science / Software Engineering Department

Team Members: Jack Ballard, Viviane Gunthel, Jaeden Pouchie, Kayla Riggall, and team members.

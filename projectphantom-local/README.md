# ProjectPhantom local website

Open **http://127.0.0.1:3000/** while the server is running. This is the live site, not the older test fixture on port 8765. No Tampermonkey installation is needed.

## Start again on this Mac

Double-click `Start-ProjectPhantom.command`. Keep its Terminal window open. Press Control-C in that window to stop the server. If it is already running, just open the site.

Alternatively, from this folder run:

```sh
python3 server.py
```

Python 3.9+ is required. If another machine has certificate errors, install the trusted CA bundle with `python3 -m pip install -r requirements.txt`. TLS certificate verification stays enabled. This Mac already has it installed.

## Included

- Live school search, highest-supported/alphabetical sorting, pagination and course filters.
- School favicon badges and destination colors.
- Course selection and autofill into the transient application.
- Original UTampa two-page PDF filled locally in the browser, including optional drawn signatures.
- Debug controls for destination changes and opening the original CollegeTransfer widget in a separate tab.

The PDF application is UTampa-specific. Drafts remain only in page memory; download before refreshing or closing. Missing source credit hours still need student input. No application details or signatures are sent to the local server or CollegeTransfer.

## API connection

The Python server makes read-only requests to the same CollegeTransfer data service used by the userscript and keeps API keys out of the browser bundle. Current widget keys are included as defaults in `server.py` for this local prototype. Override them with `COLLEGETRANSFER_SCHOOL_KEY` and `COLLEGETRANSFER_COURSE_KEY` if supported credentials are supplied. This is not a claim of authorization for public API redistribution.

API results are cached in server memory for five minutes; favicons for one day. Restart to clear the cache. Internet access is required. The server binds only to 127.0.0.1 and exposes only the app assets, two fixed API routes and favicon lookup. It is intended for local testing, not public deployment.

Change the port with `PORT=3001 python3 server.py` if needed.

## Files

- `server.py`: local server and fixed upstream API routes.
- `public/index.html`: website entry page.
- `public/app.js`: application UI, PDF library and original form template.
- `Start-ProjectPhantom.command`: Mac launcher.

No sample student data is included in the application.

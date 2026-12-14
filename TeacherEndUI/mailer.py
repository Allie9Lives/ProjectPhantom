"""Send sign-in codes through the MailerSend email API.

Configure with environment variables, never in source:
  MAILERSEND_API_KEY  API token from MailerSend (Integrations > API tokens)
  MAILERSEND_FROM     sender address on a domain verified in MailerSend
or a gitignored private/mailersend.json: {"api_key": "...", "from": "..."}.
"""
import json
import logging
import os
import ssl
from email.utils import parseaddr
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API = 'https://api.mailersend.com/v1/email'
CONFIG = Path(__file__).resolve().parent / 'private' / 'mailersend.json'
log = logging.getLogger(__name__)
try:
    # python.org's macOS Python ships without CA certificates; certifi supplies them.
    import certifi
    TLS = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    TLS = ssl.create_default_context()


def send_code(email, code):
    try:
        saved = json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        saved = {}
    key = os.environ.get('MAILERSEND_API_KEY') or saved.get('api_key')
    sender = os.environ.get('MAILERSEND_FROM') or saved.get('from')
    # Accept a pasted value like '"Phantom <no-reply@example.com>"' as well as a bare address.
    sender = parseaddr((sender or '').strip().strip('"\''))[1]
    key = (key or '').strip().strip('"\'')
    if not key or '@' not in sender:
        raise RuntimeError('Email sending is not set up. Ask staff to configure MailerSend.')
    text = (f'Your Phantom Transfer sign-in code is {code}.\n\n'
            'It expires in 10 minutes. If you did not ask for this code, ignore this email.')
    body = json.dumps({
        'from': {'email': sender, 'name': 'Phantom Transfer'},
        'to': [{'email': email}],
        'subject': f'Your sign-in code: {code}',
        'text': text,
    }).encode()
    request = Request(API, data=body, method='POST', headers={
        'Authorization': 'Bearer ' + key,
        'Content-Type': 'application/json',
        'X-Requested-With': 'XMLHttpRequest',
    })
    try:
        with urlopen(request, timeout=15, context=TLS) as response:
            if response.status not in (200, 202):
                raise RuntimeError('The email service did not accept the message.')
    except HTTPError as error:
        # The server console shows why MailerSend refused, e.g. trial-domain recipient limits.
        log.warning('MailerSend refused the email (HTTP %s): %s', error.code, error.read(500).decode(errors='replace'))
        raise RuntimeError('Could not send the code. Try again in a minute.') from error
    except (URLError, TimeoutError) as error:
        log.warning('Could not reach MailerSend: %s', error)
        raise RuntimeError('Could not send the code. Try again in a minute.') from error

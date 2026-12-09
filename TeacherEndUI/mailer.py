"""Send sign-in codes through the MailerSend email API.

Configure with environment variables, never in source:
  MAILERSEND_API_KEY  API token from MailerSend (Integrations > API tokens)
  MAILERSEND_FROM     sender address on a domain verified in MailerSend
or a gitignored private/mailersend.json: {"api_key": "...", "from": "..."}.
"""
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API = 'https://api.mailersend.com/v1/email'
CONFIG = Path(__file__).resolve().parent / 'private' / 'mailersend.json'


def send_code(email, code):
    try:
        saved = json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        saved = {}
    key = os.environ.get('MAILERSEND_API_KEY') or saved.get('api_key')
    sender = os.environ.get('MAILERSEND_FROM') or saved.get('from')
    if not key or not sender:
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
        with urlopen(request, timeout=15) as response:
            if response.status not in (200, 202):
                raise RuntimeError('The email service did not accept the message.')
    except (HTTPError, URLError, TimeoutError) as error:
        raise RuntimeError('Could not send the code. Try again in a minute.') from error

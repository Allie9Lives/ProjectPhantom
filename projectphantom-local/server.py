#!/usr/bin/env python3
"""ProjectPhantom local website. Run: python3 server.py"""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, urlencode
from urllib.request import Request, urlopen, HTTPRedirectHandler, HTTPSHandler, build_opener
from urllib.error import HTTPError, URLError
import json, os, re, time, threading, ssl, hmac
if os.environ.get('VERCEL') and not os.environ.get('PHANTOM_ACCOUNT_DB'):
    os.environ['PHANTOM_ACCOUNT_DB']='/tmp/projectphantom/accounts.sqlite3'
import accounts, reviews
accounts.init()
try:
    import certifi
    TLS = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    TLS = ssl.create_default_context()

ROOT = Path(__file__).resolve().parent / 'public'
BASE = 'https://courseatlasservices.azurewebsites.net/odata/v2/'
KEYS = {'SenderReceivers': os.environ.get('COLLEGETRANSFER_SCHOOL_KEY', 'aaa46c88-b7d4-4eb0-b2bf-e62783d5759b'),
        'EquivalencySources': os.environ.get('COLLEGETRANSFER_COURSE_KEY', '754dc412-ca84-492f-b597-9e64da4ffcf7')}
CACHE = {}; LOCK = threading.Lock()
class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urlsplit(newurl)
        if u.scheme != 'https' or u.hostname not in {'www.google.com','t0.gstatic.com','t1.gstatic.com','t2.gstatic.com','t3.gstatic.com'}:
            raise URLError('Unexpected redirect')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
OPENER = build_opener(SafeRedirect(), HTTPSHandler(context=TLS))

# Vercel's Python preset imports this module as its serverless entrypoint.
# Expose the WSGI application while retaining the local HTTP server below.
if os.environ.get('VERCEL'):
    from api.index import app

def retrieve(url, icon=False):
    with LOCK:
        cached = CACHE.get(url)
    if cached and cached[0] > time.monotonic(): return cached[1:]
    with OPENER.open(Request(url, headers={'User-Agent':'ProjectPhantom-Local/0.13','Accept':'image/*' if icon else 'application/json'}), timeout=40) as response:
        data=response.read(12_000_001)
        if len(data)>12_000_000: raise ValueError('Response too large')
        content_type=response.headers.get_content_type()
    if not icon:
        body=json.loads(data)
        # Never expose the upstream key in continuation links.
        envelope=body.get('d',body) if isinstance(body,dict) else {}
        for key in ('odata.nextLink','@odata.nextLink','__next'):
            if key in envelope:
                u=urlsplit(envelope[key]); endpoint=u.path.rsplit('/',1)[-1]
                if endpoint not in KEYS: raise ValueError('Unexpected continuation')
                envelope[key]='/api/'+endpoint+'?'+urlencode([(k,v) for k,v in parse_qsl(u.query) if k!='apikey'])
        data=json.dumps(body).encode();content_type='application/json'
    elif content_type not in ('image/png','image/jpeg','image/x-icon','image/vnd.microsoft.icon','image/gif','image/webp'):
        raise ValueError('Invalid icon')
    with LOCK:
        if len(CACHE)>300: CACHE.clear()
        CACHE[url]=(time.monotonic()+(86400 if icon else 300), data, content_type)
    return data,content_type

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass  # No query strings or API credentials in logs.
    def send(self, status, data, kind='application/json'):
        self.send_response(status); self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)))
        if getattr(self,'extra_cookie',None):self.send_header('Set-Cookie',self.extra_cookie)
        if getattr(self,'download_name',None):self.send_header('Content-Disposition','attachment; filename="'+self.download_name+'"')
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.end_headers()
        try:self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError):pass
    def auth_json(self,status,payload,cookie=None):
        self.extra_cookie=cookie
        return self.send(status,json.dumps(payload).encode())
    def allowed_host(self):
        return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
    def do_POST(self):
        expected='http://'+self.headers.get('Host','')
        if not self.allowed_host() or self.headers.get('Origin')!=expected:
            return self.auth_json(403,{'error':'Request origin not allowed.'})
        path=urlsplit(self.path).path
        try:
            length=int(self.headers.get('Content-Length','0'))
            if length<1 or length>10_000_000:return self.auth_json(413,{'error':'Maximum upload size is 10 MB.'})
            raw=self.rfile.read(length)
            if path=='/api/syllabus-match':
                from syllabus_match import compare
                return self.auth_json(200,compare(json.loads(raw)))
            user=accounts.session(self.headers)
            if path!='/auth/login':
                if not user:return self.auth_json(401,{'error':'Sign in again.'})
                if not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),user['csrf']):return self.auth_json(403,{'error':'Session check failed. Refresh and sign in again.'})
                if user['must_change'] and path not in ('/auth/password','/auth/logout'):return self.auth_json(403,{'error':'Change your temporary password first.'})
            if path=='/review/upload':
                return self.auth_json(200,reviews.add(raw,user['username']))
            data=json.loads(raw)
            if not isinstance(data,dict):raise ValueError('Invalid request.')
            if path=='/auth/login':
                name=data.get('username','');password=data.get('password','')
                if not isinstance(name,str) or not isinstance(password,str) or len(password)>256:raise ValueError('Invalid credentials.')
                token=accounts.login(name,password)
                return self.auth_json(200,{'ok':True},f'phantom_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=14400')
            if path=='/auth/password':
                accounts.change_password(user,data.get('current',''),data.get('password',''))
                return self.auth_json(200,{'ok':True},'phantom_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0')
            if path=='/auth/logout':
                with accounts.connect() as c:c.execute('DELETE FROM sessions WHERE token=?',(user['token'],))
                with reviews.LOCK:
                    for key in list(reviews.STORE):
                        if reviews.STORE[key]['owner']==user['username']:del reviews.STORE[key]
                return self.auth_json(200,{'ok':True},'phantom_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0')
            if path=='/auth/users':
                if user['role']!='admin':return self.auth_json(403,{'error':'Administrator access required.'})
                accounts.create_user(data.get('username',''),data.get('password',''),data.get('role',''),data.get('full_name',''))
                with accounts.connect() as c:c.execute('INSERT INTO audit(username,action,at) VALUES (?,?,?)',(user['username'],'account:create '+data.get('role','')+': '+data.get('username',''),time.time()))
                return self.auth_json(200,{'ok':True})
            if path in ('/auth/users/delete','/auth/users/action'):
                if user['role']!='admin':return self.auth_json(403,{'error':'Administrator access required.'})
                if data.get('confirmed') is not True:raise ValueError('Confirm the account action.')
                name=data.get('username','')
                accounts.manage_user(user,name,'delete' if path.endswith('/delete') else data.get('action'),data.get('admin_password',''))
                with reviews.LOCK:
                    for key in list(reviews.STORE):
                        if reviews.STORE[key]['owner']==name:del reviews.STORE[key]
                return self.auth_json(200,{'ok':True})
            if path=='/review/export':
                role=data.get('role')
                if user['role']!='admin' and role!=user['role']:return self.auth_json(403,{'error':'Your account cannot sign in that role.'})
                if data.get('confirmed') is not True:raise ValueError('Confirm you reviewed the original PDF and required signatures.')
                entry=reviews.get(data.get('id',''),user['username'])
                pdf=reviews.export(entry,data.get('decision'),role,data.get('name',''),data.get('reason',''),data.get('signature',''))
                with accounts.connect() as c:c.execute('INSERT INTO audit(username,action,at) VALUES (?,?,?)',(user['username'],role+':'+data['decision'],time.time()))
                self.download_name='transient-'+data['decision']+'.pdf'
                return self.send(200,pdf,'application/pdf')
            return self.auth_json(404,{'error':'Unknown action.'})
        except (ValueError,TypeError,KeyError) as e:return self.auth_json(400,{'error':str(e) if isinstance(e,ValueError) else 'Invalid request.'})
        except Exception:return self.auth_json(500,{'error':'The request could not be completed. Try again.'})

    def do_GET(self):
        # Loopback-only server; reject DNS rebinding and cross-origin API reads.
        if self.headers.get('Host') not in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'):
            return self.send(403,b'{"error":"Local access only"}')
        origin=self.headers.get('Origin')
        if origin and origin not in (f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'):
            return self.send(403,b'{"error":"Origin not allowed"}')
        u=urlsplit(self.path)
        try:
            if u.path=='/auth/me':
                user=accounts.session(self.headers)
                return self.auth_json(200,{'user':{k:user[k] for k in ('username','role','must_change','csrf','full_name')} if user else None})
            if u.path=='/auth/users':
                user=accounts.session(self.headers)
                if not user:return self.auth_json(401,{'error':'Sign in again.'})
                if user['role']!='admin' or user['must_change']:return self.auth_json(403,{'error':'Administrator access required.'})
                return self.auth_json(200,{'users':accounts.list_users(),'history':accounts.access_history()})
            if u.path.startswith('/review/'):
                user=accounts.session(self.headers)
                if not user or user['must_change']:return self.auth_json(401,{'error':'Sign in and change your temporary password first.'})
                ident=u.path.removeprefix('/review/').removesuffix('/original')
                if not u.path.endswith('/original'):return self.auth_json(404,{'error':'Not found'})
                entry=reviews.get(ident,user['username'])
                return self.send(200,entry['data'],'application/pdf')
            if u.path.startswith('/api/'):
                endpoint=u.path[5:]
                if endpoint not in KEYS:return self.send(404,b'{"error":"Unknown endpoint"}')
                pairs=parse_qsl(u.query,keep_blank_values=True)
                allowed={'$format','$expand','$select','$filter','$orderby','$top','$skip','$skiptoken'}
                if len(u.query)>12000 or any(k not in allowed for k,v in pairs):return self.send(400,b'{"error":"Invalid query"}')
                data,kind=retrieve(BASE+endpoint+'?'+urlencode(pairs+[('apikey',KEYS[endpoint])]))
            elif u.path=='/favicon':
                domain=dict(parse_qsl(u.query)).get('domain','')
                if not re.fullmatch(r'[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',domain):return self.send(400,b'{"error":"Invalid domain"}')
                data,kind=retrieve('https://www.google.com/s2/favicons?'+urlencode({'domain_url':'https://'+domain,'sz':64}),True)
            elif u.path in ('/vendor/pdf.min.mjs','/vendor/pdf.worker.min.mjs'):
                data=(ROOT/u.path.lstrip('/')).read_bytes();kind='text/javascript; charset=utf-8'
            elif u.path in ('/phantom-theme.css', '/campus.jpg', '/dashboard-campus.png'):
                kind = {
                    '/phantom-theme.css': 'text/css; charset=utf-8',
                    '/campus.jpg': 'image/jpeg',
                    '/dashboard-campus.png': 'image/png',
                }[u.path]
                data = (ROOT / u.path[1:]).read_bytes()
            elif u.path in ('/','/index.html','/explorer.html','/staff-login.html','/staff-login.js','/syllabus-review.html','/support.html','/team-navigation.js','/app.js','/review-ui.js','/a11y-widget.js',
                            '/student-dashboard.html', '/student-dashboard.js', '/phantom-config.js'):
                filename=u.path[1:] if u.path!='/' else 'index.html'
                data=(ROOT/filename).read_bytes();kind='text/javascript; charset=utf-8' if filename.endswith('.js') else 'text/html; charset=utf-8'
            elif u.path=='/health':data=b'{"status":"ok","mode":"live"}';kind='application/json'
            else:return self.send(404,b'{"error":"Not found"}')
            self.send(200,data,kind)
        except HTTPError as e:
            self.send(502,json.dumps({'error':f'CollegeTransfer or icon service returned HTTP {e.code}'}).encode())
        except (URLError,TimeoutError,OSError,ValueError):
            self.send(502,b'{"error":"Could not reach the data service. Check your internet connection and retry."}')

if __name__=='__main__':
    port=int(os.environ.get('PORT','3000'))
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    print(f'ProjectPhantom is running at http://127.0.0.1:{port}',flush=True)
    if os.environ.get('PHANTOM_OPEN_BROWSER')=='1':
        import webbrowser
        webbrowser.open(f'http://127.0.0.1:{port}/')
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

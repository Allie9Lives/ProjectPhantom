"""Local authentication: salted PBKDF2-SHA256 hashes, opaque sessions and CSRF tokens."""
import hashlib, secrets, sqlite3, time, os, hmac
from pathlib import Path
from http.cookies import SimpleCookie
DB=Path(os.environ.get('PHANTOM_ACCOUNT_DB',str(Path(__file__).parent/'private'/'accounts.sqlite3')))

def connect():
    return sqlite3.connect(DB,timeout=10)
def password_hash(password,salt):
    return hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),600000).hex()
def init():
    DB.parent.mkdir(parents=True,exist_ok=True);os.chmod(DB.parent,0o700)
    with connect() as c:
        c.executescript('CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, salt TEXT NOT NULL, hash TEXT NOT NULL, role TEXT NOT NULL, must_change INTEGER NOT NULL); CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, username TEXT, csrf TEXT, expires REAL); CREATE TABLE IF NOT EXISTS attempts (id INTEGER PRIMARY KEY, at REAL); CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, username TEXT, action TEXT, at REAL);')
        columns={r[1] for r in c.execute('PRAGMA table_info(users)')}
        if 'full_name' not in columns:c.execute('ALTER TABLE users ADD COLUMN full_name TEXT NOT NULL DEFAULT ""')
        if 'created_at' not in columns:c.execute('ALTER TABLE users ADD COLUMN created_at REAL')
        if not c.execute('SELECT 1 FROM users LIMIT 1').fetchone():
            salt=secrets.token_hex(16);c.execute('INSERT INTO users(username,salt,hash,role,must_change,created_at) VALUES (?,?,?,?,1,?)',('admin',salt,password_hash('password',salt),'admin',time.time()))
    os.chmod(DB,0o600)
def session(headers):
    try:
        cookie=SimpleCookie();cookie.load(headers.get('Cookie',''));token=cookie['phantom_session'].value
    except (KeyError,ValueError):return None
    key=hashlib.sha256(token.encode()).hexdigest()
    with connect() as c:
        c.execute('DELETE FROM sessions WHERE expires < ?',(time.time(),))
        row=c.execute('SELECT u.username,u.role,u.must_change,s.csrf,s.token,u.full_name FROM sessions s JOIN users u ON u.username=s.username WHERE s.token=?',(key,)).fetchone()
    return dict(zip(('username','role','must_change','csrf','token','full_name'),row)) if row else None

def login(name,password):
    with connect() as c:
        c.execute('DELETE FROM attempts WHERE at < ?',(time.time()-300,))
        if c.execute('SELECT count(*) FROM attempts').fetchone()[0]>=10:raise ValueError('Too many sign-in attempts. Try again in five minutes.')
        c.execute('INSERT INTO attempts(at) VALUES (?)',(time.time(),))
    with connect() as c:row=c.execute('SELECT salt,hash FROM users WHERE username=?',(name,)).fetchone()
    salt,expected=row if row else ('00'*16,'00'*64)
    valid=hmac.compare_digest(password_hash(password,salt),expected)
    if not row or not valid:raise ValueError('Incorrect username or password.')
    raw=secrets.token_urlsafe(32);key=hashlib.sha256(raw.encode()).hexdigest();csrf=secrets.token_urlsafe(32)
    with connect() as c:
        c.execute('INSERT INTO sessions VALUES (?,?,?,?)',(key,name,csrf,time.time()+3600*4))
        c.execute('INSERT INTO audit(username,action,at) VALUES (?,?,?)',(name,'login',time.time()))
    return raw

def change_password(user,old,new):
    if len(new)<12 or len(new)>256:raise ValueError('Use a password with 12–256 characters.')
    with connect() as c:
        salt,expected=c.execute('SELECT salt,hash FROM users WHERE username=?',(user['username'],)).fetchone()
        if not hmac.compare_digest(password_hash(old,salt),expected):raise ValueError('Current password is incorrect.')
        if old==new:raise ValueError('Choose a different password.')
        salt=secrets.token_hex(16);c.execute('UPDATE users SET salt=?,hash=?,must_change=0 WHERE username=?',(salt,password_hash(new,salt),user['username']))
        c.execute('DELETE FROM sessions WHERE username=?',(user['username'],))

def create_user(name,password,role,full_name):
    import re
    if not isinstance(full_name,str) or not 1<=len(full_name.strip())<=100:raise ValueError("Enter the person’s full name (up to 100 characters).")
    if not re.fullmatch(r'[a-zA-Z0-9_.-]{3,40}',name):raise ValueError('Use 3–40 letters, numbers, dots, underscores or hyphens for the username.')
    if not 12<=len(password)<=256:raise ValueError('Temporary password must be 12–256 characters.')
    if role not in ('faculty','registrar','admin'):raise ValueError('Invalid role.')
    salt=secrets.token_hex(16)
    try:
        with connect() as c:c.execute('INSERT INTO users(username,salt,hash,role,must_change,full_name,created_at) VALUES (?,?,?,?,1,?,?)',(name,salt,password_hash(password,salt),role,full_name.strip(),time.time()))
    except sqlite3.IntegrityError:raise ValueError('That username already exists.')


def list_users():
    with connect() as c:
        return [dict(zip(('username','role','full_name','created_at'),row)) for row in c.execute('SELECT username,role,full_name,created_at FROM users ORDER BY username COLLATE NOCASE')]

def delete_user(actor,name):
    if actor['role']!='admin':raise ValueError('Administrator access required.')
    if name==actor['username']:raise ValueError('You cannot delete your own account.')
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT role FROM users WHERE username=?',(name,)).fetchone()
        if not row:raise ValueError('That account no longer exists.')
        if row[0]=='admin' and c.execute("SELECT count(*) FROM users WHERE role='admin'").fetchone()[0]<=1:raise ValueError('The last administrator cannot be deleted.')
        c.execute('DELETE FROM sessions WHERE username=?',(name,))
        c.execute('DELETE FROM users WHERE username=?',(name,))
        c.execute('INSERT INTO audit(username,action,at) VALUES (?,?,?)',(actor['username'],'delete account: '+name,time.time()))

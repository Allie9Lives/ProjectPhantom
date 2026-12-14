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
        if 'disabled' not in columns:c.execute('ALTER TABLE users ADD COLUMN disabled INTEGER NOT NULL DEFAULT 0')
        if 'last_login' not in columns:
            c.execute('ALTER TABLE users ADD COLUMN last_login REAL')
            c.execute("UPDATE users SET last_login=(SELECT max(at) FROM audit WHERE audit.username=users.username AND action='login' AND (users.created_at IS NULL OR at>=users.created_at))")
        # A hosted copy sets PHANTOM_ADMIN_PASSWORD so nobody can claim the default admin/password account first.
        chosen=os.environ.get('PHANTOM_ADMIN_PASSWORD','')
        if not c.execute('SELECT 1 FROM users LIMIT 1').fetchone():
            salt=secrets.token_hex(16);c.execute('INSERT INTO users(username,salt,hash,role,must_change,created_at) VALUES (?,?,?,?,?,?)',('admin',salt,password_hash(chosen or 'password',salt),'admin',0 if chosen else 1,time.time()))
        elif chosen:
            # Apply PHANTOM_ADMIN_PASSWORD whenever its value changes, so changing it on the host resets the admin password.
            # A password the admin later sets on the site is kept until the variable changes again.
            c.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
            applied=c.execute("SELECT value FROM settings WHERE key='admin_env_password'").fetchone()
            if applied:
                applied_salt,applied_hash=applied[0].split(':')
                changed=not hmac.compare_digest(password_hash(chosen,applied_salt),applied_hash)
            else:changed=True
            if changed:
                salt=secrets.token_hex(16);hashed=password_hash(chosen,salt)
                if c.execute("SELECT 1 FROM users WHERE username='admin'").fetchone():
                    c.execute("UPDATE users SET salt=?,hash=?,must_change=0,disabled=0 WHERE username='admin'",(salt,hashed))
                else:
                    c.execute('INSERT INTO users(username,salt,hash,role,must_change,created_at) VALUES (?,?,?,?,?,?)',('admin',salt,hashed,'admin',0,time.time()))
                c.execute("DELETE FROM sessions WHERE username='admin'")
                c.execute('INSERT INTO audit(username,action,at) VALUES (?,?,?)',('admin','password_reset_from_env',time.time()))
                record_salt=secrets.token_hex(16)
                c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES ('admin_env_password',?)",(record_salt+':'+password_hash(chosen,record_salt),))
    os.chmod(DB,0o600)
def session(headers):
    try:
        cookie=SimpleCookie();cookie.load(headers.get('Cookie',''));token=cookie['phantom_session'].value
    except (KeyError,ValueError):return None
    key=hashlib.sha256(token.encode()).hexdigest()
    with connect() as c:
        c.execute('DELETE FROM sessions WHERE expires < ?',(time.time(),))
        row=c.execute('SELECT u.username,u.role,u.must_change,s.csrf,s.token,u.full_name FROM sessions s JOIN users u ON u.username=s.username WHERE s.token=? AND u.disabled=0',(key,)).fetchone()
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
        c.execute('BEGIN IMMEDIATE')
        current=c.execute('SELECT hash,disabled FROM users WHERE username=?',(name,)).fetchone()
        if not current or current[1] or current[0]!=expected:raise ValueError('Incorrect username or password.')
        c.execute('UPDATE users SET last_login=? WHERE username=?',(time.time(),name))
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
        rows=c.execute('SELECT username,role,full_name,created_at,last_login,disabled,must_change,(SELECT count(*) FROM sessions WHERE sessions.username=users.username AND expires>?) FROM users ORDER BY username COLLATE NOCASE',(time.time(),))
        return [dict(zip(('username','role','full_name','created_at','last_login','disabled','must_change','session_count'),r)) for r in rows]

def access_history():
    with connect() as c:
        return [dict(zip(('actor','action','at'),r)) for r in c.execute("SELECT username,action,at FROM audit WHERE action LIKE 'account:%' ORDER BY id DESC LIMIT 30")]

def manage_user(actor,name,action,password):
    if action not in ('disable','enable','signout','delete'):raise ValueError('Unknown account action.')
    if not isinstance(password,str) or len(password)>256:raise ValueError('Enter your administrator password.')
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        admin=c.execute('SELECT salt,hash,role,disabled,must_change FROM users WHERE username=?',(actor['username'],)).fetchone()
        if not admin or admin[2]!='admin' or admin[3] or admin[4]:raise ValueError('Administrator access required.')
        if not hmac.compare_digest(password_hash(password,admin[0]),admin[1]):raise ValueError('Administrator password is incorrect.')
        if name==actor['username']:raise ValueError('Use your account menu to sign out. You cannot disable or delete your own account.')
        row=c.execute('SELECT role,disabled FROM users WHERE username=?',(name,)).fetchone()
        if not row:raise ValueError('That account no longer exists.')
        if action in ('disable','delete') and row[0]=='admin' and not row[1] and c.execute("SELECT count(*) FROM users WHERE role='admin' AND disabled=0").fetchone()[0]<=1:raise ValueError('The last active administrator cannot be removed.')
        if action=='delete':c.execute('DELETE FROM users WHERE username=?',(name,))
        elif action in ('disable','enable'):c.execute('UPDATE users SET disabled=? WHERE username=?',(int(action=='disable'),name))
        c.execute('DELETE FROM sessions WHERE username=?',(name,))
        c.execute('INSERT INTO audit(username,action,at) VALUES (?,?,?)',(actor['username'],'account:'+action+': '+name,time.time()))

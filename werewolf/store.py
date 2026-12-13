"""SQLite transaction boundary. One versioned snapshot per game; no raw view to UI."""
import os, sqlite3, json, time, secrets, re
from pathlib import Path
from contextlib import contextmanager
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from . import engine as e

PH=PasswordHasher(); ALPHABET='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
class Store:
    def __init__(self,path,uat=False,clock=time.time):
        self.path=Path(path); self.uat=uat; self.clock=clock
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.tx() as c:
            c.execute('CREATE TABLE IF NOT EXISTS users (name TEXT PRIMARY KEY, password TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS rooms (code TEXT PRIMARY KEY, host TEXT NOT NULL REFERENCES users(name), config TEXT NOT NULL, current_game INTEGER)')
            c.execute('CREATE TABLE IF NOT EXISTS members (code TEXT REFERENCES rooms(code), name TEXT REFERENCES users(name), ready INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(code,name))')
            c.execute('CREATE TABLE IF NOT EXISTS games (id INTEGER PRIMARY KEY, code TEXT REFERENCES rooms(code), state TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 0)')
            c.execute('CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
            c.execute('INSERT OR IGNORE INTO meta VALUES (?,?)',('mode','uat' if uat else 'dev'))
            e.require(c.execute("SELECT value FROM meta WHERE key='mode'").fetchone()[0]==('uat' if uat else 'dev'),'Database mode mismatch.')
    @contextmanager
    def tx(self):
        c=sqlite3.connect(self.path,timeout=10,isolation_level=None); c.row_factory=sqlite3.Row
        try:
            c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA busy_timeout=10000'); c.execute('PRAGMA journal_mode=WAL'); c.execute('BEGIN IMMEDIATE'); yield c; c.commit()
        except BaseException: c.rollback(); raise
        finally: c.close()
    def register(self,name,password):
        name=name.strip().lower(); e.require(re.fullmatch('[a-z0-9_]{3,24}',name) is not None,'Username: 3–24 lowercase letters, digits, underscore.')
        e.require(8<=len(password)<=128,'Password: 8–128 characters.')
        digest=PH.hash(password)
        with self.tx() as c:
            e.require(not c.execute('SELECT 1 FROM users WHERE name=?',(name,)).fetchone(),'Username unavailable.')
            c.execute('INSERT INTO users VALUES (?,?)',(name,digest))
        return name
    def login(self,name,password):
        name=name.strip().lower()
        with self.tx() as c: r=c.execute('SELECT password FROM users WHERE name=?',(name,)).fetchone()
        try: e.require(r is not None and PH.verify(r['password'],password),'Invalid credentials.')
        except (VerificationError,VerifyMismatchError): raise ValueError('Invalid credentials.') from None
        return name
    def _room(self,c,code,p):
        r=c.execute('SELECT * FROM rooms WHERE code=?',(code,)).fetchone()
        e.require(r is not None and c.execute('SELECT 1 FROM members WHERE code=? AND name=?',(code,p)).fetchone(),'Room unavailable.')
        return r
    def create(self,p,cfg):
        e.require(cfg['mode'] not in ('Manual','Accelerated') or self.uat,'UAT mode unavailable.')
        with self.tx() as c:
            while True:
                code=''.join(secrets.choice(ALPHABET) for _ in range(8))
                if not c.execute('SELECT 1 FROM rooms WHERE code=?',(code,)).fetchone(): break
            c.execute('INSERT INTO rooms(code,host,config) VALUES (?,?,?)',(code,p,json.dumps(cfg)))
            c.execute('INSERT INTO members(code,name) VALUES (?,?)',(code,p)); return code
    def join(self,p,code):
        code=code.strip().upper()
        with self.tx() as c:
            r=c.execute('SELECT * FROM rooms WHERE code=?',(code,)).fetchone(); e.require(r is not None,'Room unavailable.')
            if c.execute('SELECT 1 FROM members WHERE code=? AND name=?',(code,p)).fetchone(): return code
            e.require(r['current_game'] is None,'Game already started.')
            e.require(c.execute('SELECT count(*) FROM members WHERE code=?',(code,)).fetchone()[0]<json.loads(r['config'])['n'],'Room full.')
            c.execute('INSERT INTO members(code,name) VALUES (?,?)',(code,p)); return code
    def my_rooms(self,p):
        with self.tx() as c: return [r[0] for r in c.execute('SELECT code FROM members WHERE name=? ORDER BY code',(p,))]
    def lobby(self,p,code):
        with self.tx() as c:
            r=self._room(c,code,p); return dict(host=r['host'],config=json.loads(r['config']),game=r['current_game'],members=[dict(m) for m in c.execute('SELECT name,ready FROM members WHERE code=? ORDER BY name',(code,))])
    def ready(self,p,code):
        with self.tx() as c:
            r=self._room(c,code,p); e.require(r['current_game'] is None,'Not in lobby.'); c.execute('UPDATE members SET ready=1-ready WHERE code=? AND name=?',(code,p))
    def start(self,p,code):
        with self.tx() as c:
            r=self._room(c,code,p); e.require(p==r['host'] and r['current_game'] is None,'Host only or game already started.')
            cfg=json.loads(r['config']); members=c.execute('SELECT name,ready FROM members WHERE code=? ORDER BY name',(code,)).fetchall()
            e.require(len(members)==cfg['n'] and all(m['ready'] for m in members),'All slots must be filled and ready.')
            g=e.new_game([m['name'] for m in members],cfg,self.clock()); gid=c.execute('INSERT INTO games(code,state) VALUES (?,?)',(code,json.dumps(g))).lastrowid
            c.execute('UPDATE rooms SET current_game=? WHERE code=?',(gid,code)); return gid
    def _load(self,c,p,code):
        r=self._room(c,code,p); e.require(r['current_game'] is not None,'No current game.')
        row=c.execute('SELECT * FROM games WHERE id=? AND code=?',(r['current_game'],code)).fetchone(); g=json.loads(row['state']); e.require(p in g['players'],'Not a participant.'); return r,row,g
    def _save(self,c,row,g):
        cur=c.execute('UPDATE games SET state=?,version=version+1 WHERE id=? AND version=?',(json.dumps(g),row['id'],row['version'])); e.require(cur.rowcount==1,'Stale state.')
    def game_view(self,p,code):
        with self.tx() as c:
            r,row,g=self._load(c,p,code)
            if e.advance(g,self.clock()): self._save(c,row,g)
            return dict(e.view(g,p),game_id=row['id'],host=r['host'])
    def command(self,p,code,gid,pid,kind,target=None,body=None):
        with self.tx() as c:
            r,row,g=self._load(c,p,code); now=self.clock()
            e.require(row['id']==gid and g['phase_id']==pid,'Phase changed; refresh your view.')
            if kind=='advance':
                e.require(self.uat and r['host']==p and g['config']['mode']=='Manual','Manual advancement restricted to UAT host.')
                e.require(e.advance(g,now,manual=True),'Game over.')
            elif kind=='action': e.submit_action(g,p,target,now)
            elif kind=='vote': e.submit_vote(g,p,target,now)
            elif kind in ('public','wolf'): e.send_chat(g,p,kind,body or '',now)
            elif kind=='abort':
                e.require(r['host']==p and g['phase']!='GAME_OVER','Host only or game already ended.'); e.finish(g,'ABORTED',now)
            else: raise ValueError('Unknown command.')
            self._save(c,row,g)
    def rematch(self,p,code,gid):
        with self.tx() as c:
            r,row,g=self._load(c,p,code); e.require(r['host']==p and row['id']==gid and g['phase']=='GAME_OVER','Rematch unavailable.')
            c.execute('UPDATE rooms SET current_game=NULL WHERE code=?',(code,)); c.execute('UPDATE members SET ready=0 WHERE code=?',(code,))
    def history(self,p,code):
        with self.tx() as c:
            self._room(c,code,p); results=[]
            for row in c.execute('SELECT id,state FROM games WHERE code=? ORDER BY id DESC',(code,)):
                g=json.loads(row['state'])
                if p in g['players'] and g['phase']=='GAME_OVER': results.append(dict(id=row['id'],winner=g['winner'],round=g['round'],roles={k:v['role'] for k,v in g['players'].items()},events=[x['text'] for x in g['events'] if x['scope']=='public']))
            return results

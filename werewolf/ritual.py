"""Private night journal and ritual. Uses existing authenticated store transaction.
No journal data is added to engine state, public events or faction messages.
"""
from . import engine as e

DDL = '''CREATE TABLE IF NOT EXISTS whv_ritual_private (
 game_id INTEGER NOT NULL REFERENCES games(id), phase_id INTEGER NOT NULL,
 owner TEXT NOT NULL REFERENCES users(name), round_no INTEGER NOT NULL,
 sealed INTEGER NOT NULL DEFAULT 0, target TEXT, note TEXT NOT NULL DEFAULT '',
 PRIMARY KEY(game_id, phase_id, owner))'''

class Ritual:
    def __init__(self, store):
        self.store = store

    def _current(self, c, owner, code, gid, pid):
        _, row, game = self.store._load(c, owner, code)
        e.require(row['id'] == gid and game['phase_id'] == pid, 'Phase changed; refresh your view.')
        now = self.store.clock()
        e.open_phase(game, now)
        e.require(game['phase'] == 'NIGHT_ACTION', 'Midnight ritual is closed.')
        return row, game, now

    def entries(self, owner, code, gid):
        with self.store.tx() as c:
            _, row, _ = self.store._load(c, owner, code)
            e.require(row['id'] == gid, 'Game changed; refresh your view.')
            if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='whv_ritual_private'").fetchone():
                return []
            return [dict(r) for r in c.execute('''SELECT phase_id,round_no,sealed,target,note
                FROM whv_ritual_private WHERE game_id=? AND owner=? ORDER BY phase_id DESC''', (gid, owner))]

    def seal(self, owner, code, gid, pid, target):
        with self.store.tx() as c:
            row, g, now = self._current(c, owner, code, gid, pid)
            e.require(target is None or (isinstance(target,str) and target in e.living(g) and target != owner), 'Choose a living resident other than yourself.')
            me = g['players'][owner]
            if me['alive'] and me['role'] in ('Werewolf','Seer','Guardian'):
                e.submit_action(g, owner, target, now)
                self.store._save(c,row,g)
            c.execute(DDL)
            c.execute('''INSERT INTO whv_ritual_private(game_id,phase_id,owner,round_no,sealed,target)
                VALUES(?,?,?,?,1,?) ON CONFLICT(game_id,phase_id,owner) DO UPDATE SET sealed=1,target=excluded.target''',
                (gid,pid,owner,g['round'],target))

    def note(self, owner, code, gid, pid, body):
        body=body.strip()
        e.require(len(body)<=500, 'Private note must be at most 500 characters.')
        with self.store.tx() as c:
            _,g,_=self._current(c,owner,code,gid,pid)
            c.execute(DDL)
            c.execute('''INSERT INTO whv_ritual_private(game_id,phase_id,owner,round_no,note)
                VALUES(?,?,?,?,?) ON CONFLICT(game_id,phase_id,owner) DO UPDATE SET note=excluded.note''',
                (gid,pid,owner,g['round'],body))

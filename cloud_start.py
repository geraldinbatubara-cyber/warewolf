"""Single-instance online launcher with an independent deadline ticker."""
import json
import os
import signal
import subprocess
import sys
import time
import logging
from werewolf.beta import settings
from werewolf.store import Store
from werewolf import engine


def tick(store):
    with store.tx() as c:
        ids=[r[0] for r in c.execute('SELECT current_game FROM rooms WHERE current_game IS NOT NULL')]
    changed=0
    for gid in ids:
        with store.tx() as c:
            row=c.execute('SELECT g.* FROM games g JOIN rooms r ON r.current_game=g.id WHERE g.id=?',(gid,)).fetchone()
            if row is None: continue
            g=json.loads(row['state'])
            if engine.advance(g,store.clock()):
                store._save(c,row,g)
                changed+=1
    return changed


def main():
    if settings() is None: raise RuntimeError('WHV_ONLINE must be enabled')
    store=Store(os.environ['WHV_DB'],False)
    child=subprocess.Popen([sys.executable,'-m','streamlit','run','app.py','--server.address','0.0.0.0','--server.port',os.environ.get('PORT','10000')])
    def shutdown(signum,frame):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM,shutdown)
    signal.signal(signal.SIGINT,shutdown)
    try:
        while child.poll() is None:
            try: tick(store)
            except Exception: logging.exception('Deadline tick failed; retrying')
            time.sleep(2)
        return child.returncode
    finally:
        if child.poll() is None:
            child.terminate()
            try: child.wait(timeout=10)
            except subprocess.TimeoutExpired: child.kill(); child.wait()

if __name__=='__main__': sys.exit(main())

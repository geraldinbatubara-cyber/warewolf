"""Closed beta access and durable rate limits. Not used by local UAT."""
import hashlib
import hmac
import os
import time
from pathlib import Path


def settings():
    if os.environ.get('WHV_ONLINE') != '1':
        return None
    key=os.environ.get('WHV_BETA_KEY','')
    path=os.environ.get('WHV_DB','')
    if len(key)<24 or not path or not Path(path).is_absolute() or os.environ.get('WHV_UAT')!='0':
        raise RuntimeError('Online beta requires a strong access key, absolute persistent DB path and UAT disabled.')
    return key


def key_digest(key):
    return hashlib.sha256(key.encode('utf-8')).hexdigest()


def access_ok(candidate, key):
    return hmac.compare_digest(key_digest(candidate),key_digest(key))


def limit(store, scope, subject, maximum, period):
    now=time.time()
    bucket=int(now//period)
    with store.tx() as c:
        c.execute('CREATE TABLE IF NOT EXISTS beta_limits (scope TEXT, subject TEXT, bucket INTEGER, expires REAL, count INTEGER, PRIMARY KEY(scope, subject, bucket))')
        c.execute('DELETE FROM beta_limits WHERE expires<=?',(now,))
        row=c.execute('SELECT count FROM beta_limits WHERE scope=? AND subject=? AND bucket=?',(scope,subject,bucket)).fetchone()
        if row and row[0]>=maximum:
            raise ValueError('Too many attempts. Please try again later.')
        c.execute('INSERT INTO beta_limits VALUES (?,?,?,?,1) ON CONFLICT(scope,subject,bucket) DO UPDATE SET count=count+1',(scope,subject,bucket,(bucket+1)*period))

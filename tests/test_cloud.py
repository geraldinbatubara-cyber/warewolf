import pytest
from concurrent.futures import ThreadPoolExecutor
from werewolf.beta import settings,access_ok,limit
from werewolf.store import Store
from werewolf.engine import config
from cloud_start import tick


def test_settings(monkeypatch,tmp_path):
    monkeypatch.setenv('WHV_ONLINE','1')
    monkeypatch.setenv('WHV_UAT','0')
    monkeypatch.setenv('WHV_DB',str(tmp_path/'db.sqlite3'))
    monkeypatch.setenv('WHV_BETA_KEY','short')
    with pytest.raises(RuntimeError):settings()
    key='a'*32;monkeypatch.setenv('WHV_BETA_KEY',key)
    assert settings()==key and access_ok(key,key) and not access_ok('wrong',key)
    monkeypatch.setenv('WHV_UAT','1')
    with pytest.raises(RuntimeError):settings()


def test_limit_persists_and_isolates(tmp_path):
    path=tmp_path/'db.sqlite3';db=Store(path)
    limit(db,'login','alice',2,3600);limit(db,'login','alice',2,3600)
    with pytest.raises(ValueError):limit(Store(path),'login','alice',2,3600)
    limit(db,'login','bob',2,3600)
    limit(db,'join','alice',2,3600)


def test_concurrent_limit(tmp_path):
    db=Store(tmp_path/'db.sqlite3')
    def attempt(i):
        try:limit(db,'join','alice',3,3600);return True
        except ValueError:return False
    with ThreadPoolExecutor(max_workers=8) as pool:assert sum(pool.map(attempt,range(8)))==3


def test_scheduler_without_browser(tmp_path):
    now=[1000];db=Store(tmp_path/'db.sqlite3',clock=lambda:now[0]);names=[f'player{i}' for i in range(6)]
    for name in names:db.register(name,'password123')
    code=db.create(names[0],config(6,'Express')); 
    for name in names:db.join(name,code);db.ready(name,code)
    db.start(names[0],code);assert tick(db)==0
    now[0]+=15
    with ThreadPoolExecutor(max_workers=4) as pool:assert sum(pool.map(lambda _:tick(db),range(4)))==1
    assert db.game_view(names[0],code)['phase']=='NIGHT_ACTION'
    now[0]+=120;assert tick(db)==1
    assert db.game_view(names[0],code)['phase']=='DAY_DISCUSSION'

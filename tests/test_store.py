import pytest
from concurrent.futures import ThreadPoolExecutor
from werewolf.store import Store
from werewolf.engine import config
@pytest.fixture
def setup(tmp_path):
    db=Store(tmp_path/'uat.sqlite',True);names=[f'player{i}' for i in range(6)]
    for n in names:db.register(n,'password123')
    code=db.create(names[0],config(6,'Manual'))
    for n in names:db.join(n,code);db.ready(n,code)
    return db,names,code

def test_auth(setup):
    db,n,c=setup;assert db.login(n[0],'password123')==n[0]
    with pytest.raises(ValueError):db.login(n[0],'wrong')

def test_host_and_concurrent_resolution(setup):
    db,n,c=setup;gid=db.start(n[0],c);g=db.game_view(n[0],c)
    with pytest.raises(ValueError):db.command(n[1],c,gid,g['phase_id'],'advance')
    def attempt(_):
        try:db.command(n[0],c,gid,g['phase_id'],'advance');return True
        except ValueError:return False
    with ThreadPoolExecutor(max_workers=8) as pool:assert sum(pool.map(attempt,range(8)))==1
    assert db.game_view(n[0],c)['phase']=='NIGHT_ACTION'

def test_persistence_rematch(setup):
    db,n,c=setup;gid=db.start(n[0],c);g=db.game_view(n[0],c); db.command(n[0],c,gid,g['phase_id'],'abort')
    fresh=Store(db.path,True); assert fresh.game_view(n[0],c)['winner']=='ABORTED';fresh.rematch(n[0],c,gid);assert fresh.lobby(n[0],c)['game'] is None
    for p in n:fresh.ready(p,c)
    assert fresh.start(n[0],c)!=gid; assert fresh.history(n[0],c)[0]['id']==gid

def test_isolation(tmp_path):
    path=tmp_path/'dev.sqlite';db=Store(path);db.register('host','password123')
    with pytest.raises(ValueError):db.create('host',config(6,'Manual'))
    with pytest.raises(ValueError):Store(path,True)

def test_membership(setup):
    db,n,c=setup;db.register('outsider','password123');db.start(n[0],c)
    with pytest.raises(ValueError):db.game_view('outsider',c)
    with pytest.raises(ValueError):db.join('outsider',c)

def test_concurrent_ballot_replacement(setup):
    db,n,c=setup;gid=db.start(n[0],c)
    for _ in range(3):
        g=db.game_view(n[0],c);db.command(n[0],c,gid,g['phase_id'],'advance')
    g=db.game_view(n[0],c);assert g['phase']=='DAY_VOTING'
    def vote(i):db.command(n[0],c,gid,g['phase_id'],'vote',n[1+i%2])
    with ThreadPoolExecutor(max_workers=8) as pool:list(pool.map(vote,range(8)))
    db.command(n[0],c,gid,g['phase_id'],'advance');result=db.game_view(n[0],c)
    assert sum(v['alive'] for v in result['players'].values())==6
    assert any('insufficient quorum' in e['text'] for e in result['events'])

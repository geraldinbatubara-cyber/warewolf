import json
from concurrent.futures import ThreadPoolExecutor
import pytest
from werewolf.store import Store
from werewolf.ritual import Ritual
from werewolf.cards import public_avatar, public_targets, instruction
from werewolf.engine import config

@pytest.fixture
def game(tmp_path):
    db=Store(tmp_path/'ritual.sqlite',True)
    names=[f'player{i}' for i in range(8)]
    # Auth itself is exercised by baseline tests; synthetic fixture identities.
    with db.tx() as c:
        c.executemany('INSERT INTO users VALUES (?,?)',[(n,'fixture-only') for n in names+['outsider']])
    host=names[0]; code=db.create(host,config(8,'Manual'))
    for n in names: db.join(n,code); db.ready(n,code)
    gid=db.start(host,code); initial=db.game_view(host,code)
    db.command(host,code,gid,initial['phase_id'],'advance')
    views={n:db.game_view(n,code) for n in names}
    roles={r:[n for n,v in views.items() if v['me']['role']==r] for r in ('Villager','Werewolf','Seer','Guardian')}
    return db,Ritual(db),code,gid,host,views[host]['phase_id'],roles

def state(db,gid):
    with db.tx() as c:
        r=c.execute('SELECT state,version FROM games WHERE id=?',(gid,)).fetchone()
        return json.loads(r['state']),r['version']

def test_observe_is_not_engine_action(game):
    db,r,c,gid,h,pid,roles=game; a,b=roles['Villager'][:2]; before=state(db,gid)
    r.seal(a,c,gid,pid,b); assert state(db,gid)==before
    assert r.entries(a,c,gid)[0]['target']==b
    assert r.entries(b,c,gid)==[]
    assert a not in db.game_view(b,c)['actions']

def test_active_roles_delegate_to_engine(game):
    db,r,c,gid,h,pid,roles=game; target=roles['Villager'][0]
    for role in ('Werewolf','Seer','Guardian'):
        p=roles[role][0]; r.seal(p,c,gid,pid,target)
        assert db.game_view(p,c)['actions'][p]==target
    db.command(h,c,gid,pid,'advance')
    assert db.game_view(target,c)['me']['alive']
    assert db.game_view(roles['Seer'][0],c)['me']['investigations'][0]['target']==target

def test_ally_rejection_is_atomic(game):
    db,r,c,gid,h,pid,roles=game; a,b=roles['Werewolf']; before=state(db,gid)
    with pytest.raises(ValueError,match='ally'): r.seal(a,c,gid,pid,b)
    assert state(db,gid)==before and r.entries(a,c,gid)==[]

def test_seal_can_be_revised_and_passed(game):
    db,r,c,gid,h,pid,roles=game; a=roles['Seer'][0]; b=roles['Villager'][0]
    r.seal(a,c,gid,pid,b); r.note(a,c,gid,pid,'my thought'); r.seal(a,c,gid,pid,None)
    entries=r.entries(a,c,gid); assert len(entries)==1 and entries[0]['sealed'] and entries[0]['target'] is None
    assert entries[0]['note']=='my thought' and db.game_view(a,c)['actions'][a] is None

def test_note_private_and_persistent(game):
    db,r,c,gid,h,pid,roles=game; a,b=roles['Villager'][:2]
    before=state(db,gid); r.note(a,c,gid,pid,'<private>'); r.note(a,c,gid,pid,'replacement')
    assert state(db,gid)==before
    assert Ritual(Store(db.path,True)).entries(a,c,gid)[0]['note']=='replacement'
    assert r.entries(b,c,gid)==[]
    with pytest.raises(ValueError): r.entries('outsider',c,gid)
    with pytest.raises(ValueError): r.note('outsider',c,gid,pid,'not allowed')
    assert 'replacement' not in repr(db.game_view(h,c))

def test_stale_phase_and_target_rejected(game):
    db,r,c,gid,h,pid,roles=game; a,b=roles['Villager'][:2]
    for target in (a,'outsider'):
        with pytest.raises(ValueError): r.seal(a,c,gid,pid,target)
    db.command(h,c,gid,pid,'advance')
    with pytest.raises(ValueError): r.seal(a,c,gid,pid,b)
    with pytest.raises(ValueError): r.note(a,c,gid,pid,'late')
    with pytest.raises(ValueError): r.note(a,c,gid,db.game_view(a,c)['phase_id'],'day')
    assert r.entries(a,c,gid)==[]

def test_eliminated_ritual_has_no_gameplay_effect(game):
    db,r,c,gid,h,pid,roles=game; victim=roles['Seer'][0]; wolf=roles['Werewolf'][0]
    r.seal(wolf,c,gid,pid,victim)
    for _ in range(3): db.command(h,c,gid,db.game_view(h,c)['phase_id'],'advance')
    view=db.game_view(victim,c); assert not view['me']['alive'] and view['phase']=='NIGHT_ACTION'
    before=state(db,gid); r.seal(victim,c,gid,view['phase_id'],roles['Villager'][0]); r.note(victim,c,gid,view['phase_id'],'remember')
    assert state(db,gid)==before and r.entries(victim,c,gid)[0]['note']=='remember'
    with pytest.raises(ValueError): db.command(victim,c,gid,view['phase_id'],'wolf',body='blocked')

def test_rematch_journal_isolated(game):
    db,r,c,gid,h,pid,roles=game; r.note(h,c,gid,pid,'old game')
    db.command(h,c,gid,pid,'abort'); db.rematch(h,c,gid)
    for n in sum(roles.values(),[]): db.ready(n,c)
    new=db.start(h,c); assert new!=gid and r.entries(h,c,new)==[]
    with pytest.raises(ValueError): r.entries(h,c,gid)

def test_concurrent_seals_one_record(game):
    db,r,c,gid,h,pid,roles=game; a=roles['Werewolf'][0]; targets=roles['Villager']
    with ThreadPoolExecutor(max_workers=6) as pool: list(pool.map(lambda i:r.seal(a,c,gid,pid,targets[i%len(targets)]),range(12)))
    entries=r.entries(a,c,gid); assert len(entries)==1
    assert entries[0]['target']==db.game_view(a,c)['actions'][a]

def test_card_roster_role_independent():
    a={'one':{'alive':True,'role':'Werewolf'},'two':{'alive':True,'role':'Seer'},'three':{'alive':False,'role':'Villager'}}
    b={k:dict(v,role=None) for k,v in a.items()}
    assert public_targets(a,'one')==public_targets(b,'one')==['two']
    assert public_targets(a,'one',[])==[]
    assert public_avatar('two')==public_avatar('two')
    assert 'private note' in instruction({'alive':False,'role':'Werewolf'})

def test_timed_night_deadline_rejected(tmp_path):
    now=[1000]; db=Store(tmp_path/'timed.sqlite',clock=lambda:now[0]); r=Ritual(db)
    names=[f'p{i}' for i in range(6)]
    with db.tx() as c: c.executemany('INSERT INTO users VALUES (?,?)',[(n,'fixture-only') for n in names])
    code=db.create(names[0],config(6,'Express'))
    for n in names: db.join(n,code); db.ready(n,code)
    gid=db.start(names[0],code); now[0]+=15; view=db.game_view(names[0],code); assert view['phase']=='NIGHT_ACTION'
    now[0]=view['deadline']; before=state(db,gid)
    with pytest.raises(ValueError,match='closed'): r.seal(names[0],code,gid,view['phase_id'],names[1])
    with pytest.raises(ValueError,match='closed'): r.note(names[0],code,gid,view['phase_id'],'late')
    assert state(db,gid)==before and r.entries(names[0],code,gid)==[]

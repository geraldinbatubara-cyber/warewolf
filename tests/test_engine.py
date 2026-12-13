import random, pytest
from werewolf import engine as e

def game():
    g=e.new_game(list('abcdefgh'),e.config(8,'Manual'),0,random.Random(4))
    e.advance(g,0,True); return g

def roles(g,r):return [p for p,v in g['players'].items() if v['role']==r]

@pytest.mark.parametrize('n',range(6,13))
def test_preset(n):
    c=e.config(n,'Express'); assert sum(c['counts'].values())==n
    assert c['counts']['Werewolf']<n/2

def test_protection():
    g=game(); w=roles(g,'Werewolf')[0]; v=roles(g,'Villager')[0]; a=roles(g,'Guardian')[0]
    e.submit_action(g,w,v,0);e.submit_action(g,a,v,0);e.advance(g,0,True); assert g['players'][v]['alive']

def test_kill():
    g=game(); w=roles(g,'Werewolf')[0]; v=roles(g,'Villager')[0];e.submit_action(g,w,v,0);e.advance(g,0,True); assert not g['players'][v]['alive']

def test_wolf_tie():
    g=game(); w=roles(g,'Werewolf');v=roles(g,'Villager');e.submit_action(g,w[0],v[0],0);e.submit_action(g,w[1],v[1],0);e.advance(g,0,True);assert len(e.living(g))==8

def test_investigation_privacy():
    g=game(); s=roles(g,'Seer')[0];w=roles(g,'Werewolf')[0];v=roles(g,'Villager')[0];e.submit_action(g,s,w,0);e.advance(g,0,True)
    assert e.view(g,s)['me']['investigations'][0]['is_wolf']; assert not e.view(g,v)['me']['investigations']; assert e.view(g,v)['players'][w]['role'] is None

def test_wolf_privacy():
    g=game(); w=roles(g,'Werewolf');v=roles(g,'Villager')[0];e.send_chat(g,w[0],'wolf','secret',1);assert e.view(g,w[1])['messages'];assert not e.view(g,v)['messages']; g['players'][w[1]]['alive']=False;assert not e.view(g,w[1])['messages']

def test_vote_replace_and_runoff():
    g=game();e.advance(g,0,True);e.advance(g,0,True)
    for p,t in [('a','c'),('b','d'),('e','c'),('f','d')]:e.submit_vote(g,p,t,0)
    e.submit_vote(g,'a','d',0); assert len(g['votes'])==4;e.submit_vote(g,'a','c',0);e.advance(g,0,True);assert g['phase']=='VOTE_RUNOFF';assert g['runoff']==['c','d'];e.advance(g,0,True);assert len(e.living(g))==8

def test_quorum():
    g=game();e.advance(g,0,True);e.advance(g,0,True);e.submit_vote(g,'a','b',0);e.advance(g,0,True);assert len(e.living(g))==8

@pytest.mark.parametrize('w,v,winner',[(0,1,'VILLAGERS'),(1,1,'WEREWOLVES'),(2,1,'WEREWOLVES'),(1,2,None),(0,0,'DRAW')])
def test_victory(w,v,winner):
    g={'players':{str(i):{'role':'Werewolf' if i<w else 'Villager','alive':True} for i in range(w+v)}};assert e.victory(g)==winner

def test_dead_and_self():
    g=game();w=roles(g,'Werewolf')[0];v=roles(g,'Villager')[0]
    with pytest.raises(ValueError):e.submit_action(g,w,w,0)
    g['players'][w]['alive']=False
    with pytest.raises(ValueError):e.submit_action(g,w,v,0)

def test_deadline():
    g=e.new_game(list('abcdefgh'),e.config(8,'Accelerated'),0);assert not e.advance(g,9);assert e.advance(g,10)
    w=roles(g,'Werewolf')[0];v=roles(g,'Villager')[0]
    with pytest.raises(ValueError):e.submit_action(g,w,v,25)

def test_guard_repeat():
    g=game();a=roles(g,'Guardian')[0];v=roles(g,'Villager')[0];e.submit_action(g,a,v,0);e.advance(g,0,True);e.advance(g,0,True);e.advance(g,0,True)
    with pytest.raises(ValueError):e.submit_action(g,a,v,0)

def test_draw_limit():
    g=game();g['config']['max_rounds']=1
    for _ in range(3):e.advance(g,0,True)
    assert g['winner']=='DRAW'

def test_invalid_composition():
    with pytest.raises(ValueError):e.config(6,'Express',counts={'Villager':3,'Werewolf':3,'Seer':0,'Guardian':0})

@pytest.mark.parametrize('winning_faction',['VILLAGERS','WEREWOLVES'])
def test_complete_game(winning_faction):
    g=game(); wolves=roles(g,'Werewolf')
    for _ in range(10):
        if g['phase']=='GAME_OVER':break
        if g['phase']=='NIGHT_ACTION' and winning_faction=='WEREWOLVES':
            target=next(p for p in e.living(g) if not e.wolf(g,p))
            for p in e.living(g):
                if e.wolf(g,p):e.submit_action(g,p,target,0)
        if g['phase']=='DAY_VOTING' and winning_faction=='VILLAGERS':
            target=next(p for p in e.living(g) if e.wolf(g,p))
            for p in e.living(g):
                if p!=target:e.submit_vote(g,p,target,0)
        e.advance(g,0,True)
    assert g['winner']==winning_faction
    assert all(v['role'] for v in e.view(g,'a')['players'].values())

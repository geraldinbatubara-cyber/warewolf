"""Pure game rules. All timestamps are injected by the service."""
from collections import Counter
import secrets

ROLES = ('Villager','Werewolf','Seer','Guardian')
PRESETS = {6:(1,1,0),7:(2,1,0),8:(2,1,1),9:(2,1,1),10:(2,1,1),11:(3,1,1),12:(3,1,1)}
MODES = {'Express':{'ROLE_REVEAL':15,'NIGHT_ACTION':120,'DAY_DISCUSSION':180,'DAY_VOTING':60,'VOTE_RUNOFF':60},'Casual':{'ROLE_REVEAL':30,'NIGHT_ACTION':300,'DAY_DISCUSSION':420,'DAY_VOTING':120,'VOTE_RUNOFF':60},'Asynchronous':{'ROLE_REVEAL':3600,'NIGHT_ACTION':28800,'DAY_DISCUSSION':43200,'DAY_VOTING':14400,'VOTE_RUNOFF':7200},'Manual':{'ROLE_REVEAL':None,'NIGHT_ACTION':None,'DAY_DISCUSSION':None,'DAY_VOTING':None,'VOTE_RUNOFF':None},'Accelerated':{'ROLE_REVEAL':10,'NIGHT_ACTION':15,'DAY_DISCUSSION':20,'DAY_VOTING':15,'VOTE_RUNOFF':10}}

def require(condition, message):
    if not condition: raise ValueError(message)

def config(n, mode, durations=None, counts=None, max_rounds=10, reveal=False):
    require(type(n) is int and n in PRESETS,'Player count must be 6–12.')
    require(mode in MODES,'Invalid mode.')
    w,s,g=PRESETS[n]
    counts=dict(counts) if counts is not None else dict(Villager=n-w-s-g,Werewolf=w,Seer=s,Guardian=g)
    require(set(counts)==set(ROLES) and all(type(v) is int and v>=0 for v in counts.values()),'Invalid role counts.')
    require(sum(counts.values())==n and 1<=counts['Werewolf']<n/2 and counts['Seer']<=1 and counts['Guardian']<=1,'Invalid or unsupported composition.')
    d=dict(MODES[mode]); custom=durations or {}
    require(set(custom)<=set(d),'Unknown phase duration.')
    require(not custom or mode!='Manual','Manual mode does not use durations.')
    require(all(type(v) is int and 5<=v<=172800 for v in custom.values()),'Duration must be 5–172800 seconds.')
    d.update(custom)
    require(type(max_rounds) is int and 1<=max_rounds<=30,'Round limit must be 1–30.')
    return dict(n=n,mode=mode,durations=d,counts=counts,max_rounds=max_rounds,reveal=bool(reveal))

def event(g,text,scope='public',recipient=None):
    g['events'].append(dict(round=g['round'],text=text,scope=scope,recipient=recipient))

def phase(g,name,now):
    g['phase']=name; g['phase_id']+=1; g['actions']={}; g['votes']={}
    duration=g['config']['durations'].get(name)
    g['deadline']=None if duration is None else now+duration

def new_game(players,cfg,now,rng=None):
    require(len(players)==cfg['n'] and len(set(players))==len(players),'Incorrect player count.')
    roles=[r for r,c in cfg['counts'].items() for _ in range(c)]
    (rng or secrets.SystemRandom()).shuffle(roles)
    g=dict(config=cfg,players={str(p):dict(role=r,alive=True,last_guard=None,investigations=[]) for p,r in zip(players,roles)},round=1,phase_id=0,phase=None,deadline=None,actions={},votes={},runoff=[],events=[],winner=None,messages=[])
    phase(g,'ROLE_REVEAL',now); event(g,'The village awakens. Your identity is secret.'); return g

def living(g): return [p for p,v in g['players'].items() if v['alive']]
def wolf(g,p): return g['players'][p]['role']=='Werewolf'
def check_actor(g,p): require(p in g['players'] and g['players'][p]['alive'],'Only living players may act.')
def open_phase(g,now): require(g['phase']!='GAME_OVER' and (g['deadline'] is None or now<g['deadline']),'Phase closed.')
def submit_action(g,p,target,now):
    open_phase(g,now); check_actor(g,p); require(g['phase']=='NIGHT_ACTION','Not night phase.')
    role=g['players'][p]['role']; require(role in ('Werewolf','Seer','Guardian'),'No active ability.')
    if target is not None:
        require(target in living(g) and target!=p,'Invalid target.')
        require(role!='Werewolf' or not wolf(g,target),'Cannot target an ally.')
        require(role!='Guardian' or target!=g['players'][p]['last_guard'],'Cannot guard same player on consecutive nights.')
    g['actions'][p]=target

def submit_vote(g,p,target,now):
    open_phase(g,now); check_actor(g,p); require(g['phase'] in ('DAY_VOTING','VOTE_RUNOFF'),'Voting is closed.')
    require(target is None or (target in living(g) and target!=p),'Invalid vote.')
    require(target is None or g['phase']!='VOTE_RUNOFF' or target in g['runoff'],'Not a runoff candidate.')
    g['votes'][p]=target

def eliminate(g,p):
    g['players'][p]['alive']=False
    event(g,f'{p} has fallen.'+(f" Role: {g['players'][p]['role']}." if g['config']['reveal'] else ''))

def victory(g):
    w=sum(wolf(g,p) for p in living(g)); v=len(living(g))-w
    return 'DRAW' if w==v==0 else 'VILLAGERS' if w==0 else 'WEREWOLVES' if w>=v else None

def finish(g,result,now):
    g['winner']=result; phase(g,'GAME_OVER',now); event(g,'Result: '+result)

def resolve_night(g,now):
    alive=living(g); actions=g['actions']; tally=Counter(t for p,t in actions.items() if p in alive and wolf(g,p) and t is not None)
    leaders=[p for p,n in tally.items() if n==max(tally.values())] if tally else []
    victim=leaders[0] if len(leaders)==1 else None
    protected=set(); investigations=[]
    for p in alive:
        role=g['players'][p]['role']; t=actions.get(p)
        if role=='Guardian':
            g['players'][p]['last_guard']=t
            if t is not None: protected.add(t)
        elif role=='Seer' and t is not None: investigations.append((p,t,wolf(g,t)))
    if victim and victim not in protected: eliminate(g,victim)
    else: event(g,'Dawn breaks. No one has fallen.')
    for p,t,is_wolf in investigations:
        if g['players'][p]['alive']:
            g['players'][p]['investigations'].append(dict(round=g['round'],target=t,is_wolf=is_wolf))
    result=victory(g)
    if result: finish(g,result,now)
    else: phase(g,'DAY_DISCUSSION',now)

def resolve_vote(g,now):
    alive=living(g); ballots={p:g['votes'].get(p) for p in alive}; tally=Counter(t for t in ballots.values() if t is not None)
    event(g,'Ballots: '+', '.join(f'{p} → {t or "Abstain"}' for p,t in sorted(ballots.items())))
    quorum=(len(alive)+1)//2
    leaders=[p for p,n in tally.items() if n==max(tally.values())] if tally and sum(tally.values())>=quorum else []
    if len(leaders)>1 and g['phase']=='DAY_VOTING':
        g['runoff']=sorted(leaders); phase(g,'VOTE_RUNOFF',now); event(g,'Runoff: '+', '.join(g['runoff'])); return
    if len(leaders)==1: eliminate(g,leaders[0])
    else: event(g,'No elimination: tied ballot or insufficient quorum.')
    result=victory(g)
    if result or g['round']>=g['config']['max_rounds']: finish(g,result or 'DRAW',now)
    else: g['round']+=1; g['runoff']=[]; phase(g,'NIGHT_ACTION',now)

def advance(g,now,manual=False):
    if g['phase']=='GAME_OVER': return False
    if not manual and (g['deadline'] is None or now<g['deadline']): return False
    if g['phase']=='ROLE_REVEAL': phase(g,'NIGHT_ACTION',now)
    elif g['phase']=='NIGHT_ACTION': resolve_night(g,now)
    elif g['phase']=='DAY_DISCUSSION': phase(g,'DAY_VOTING',now)
    elif g['phase'] in ('DAY_VOTING','VOTE_RUNOFF'): resolve_vote(g,now)
    else: raise ValueError('Unknown phase.')
    return True

def send_chat(g,p,channel,body,now):
    open_phase(g,now); check_actor(g,p); require(channel in ('public','wolf'),'Unknown channel.')
    require((channel=='public' and g['phase'] in ('DAY_DISCUSSION','DAY_VOTING','VOTE_RUNOFF')) or (channel=='wolf' and wolf(g,p) and g['phase']=='NIGHT_ACTION'),'Chat is unavailable.')
    body=body.strip(); require(0<len(body)<=500,'Message must be 1–500 characters.')
    require(not any(m['sender']==p and now-m['time']<2 for m in g['messages'][-100:]),'Please wait before sending another message.')
    g['messages'].append(dict(sender=p,channel=channel,body=body,time=now))

def view(g,p):
    require(p in g['players'],'Not a participant.')
    me=g['players'][p]; over=g['phase']=='GAME_OVER'; is_wolf=wolf(g,p) and me['alive'] and not over
    # Never return raw state or other private fields.
    return dict(phase=g['phase'],phase_id=g['phase_id'],round=g['round'],deadline=g['deadline'],winner=g['winner'],config=g['config'],me=dict(me),players={k:dict(alive=v['alive'],role=v['role'] if over or k==p or (g['config']['reveal'] and not v['alive']) or (is_wolf and wolf(g,k)) else None) for k,v in g['players'].items()},actions={k:t for k,t in g['actions'].items() if k==p or (is_wolf and wolf(g,k))},vote=g['votes'].get(p),voted=p in g['votes'],runoff=list(g['runoff']),events=[e for e in g['events'] if e['scope']=='public' or e['recipient']==p],messages=[m for m in g['messages'] if m['channel']=='public' or is_wolf])

import os, time, base64
from pathlib import Path
import streamlit as st
from werewolf import engine as e
from werewolf.store import Store
from werewolf.ritual import Ritual
from werewolf.beta import settings, key_digest, access_ok, limit
from werewolf.cards import public_avatar, public_targets, instruction
from werewolf.presentation import esc, clock, progress, ballot_result, timestamp, resident_cards

ROOT=Path(__file__).parent
st.set_page_config(page_title='Werewolf — The Hidden Village',page_icon='🌙',layout='wide',initial_sidebar_state='collapsed')
@st.cache_data(show_spinner=False)
def artwork(path):
    return 'data:image/svg+xml;base64,'+base64.b64encode(Path(path).read_bytes()).decode('ascii')
st.markdown('<style>'+ (ROOT/'assets/theme.css').read_text(encoding='utf-8')+'</style>',unsafe_allow_html=True)
@st.cache_resource
def db(path,uat): return Store(path,uat)
community = globals().get('WHV_COMMUNITY', False)
if community:
    from werewolf.community import cloud_settings
    try:
        path, beta_key = cloud_settings(st.secrets, ROOT)
        uat = False
        store = db(path, False)
    except Exception:
        st.error('Cloud setup is unavailable. Contact the host.')
        st.stop()
else:
    beta_key=settings()
    uat=os.environ.get('WHV_UAT')=='1'
    store=db(os.environ.get('WHV_DB',str(ROOT/'.whv-local/dev.sqlite3')),uat)
rate_limited = community or bool(beta_key)
ritual=Ritual(store)
ROLES={'Villager':('🏮','The villagers','Read the village. Trust carefully. Vote wisely.','gold'), 'Werewolf':('🐺','The pack','Choose a victim with your pack. Hide your identity.','red'), 'Seer':('🔮','The villagers','Investigate one living player each night.','violet'), 'Guardian':('🛡️','The villagers','Protect one other player. Do not repeat a target on consecutive nights.','blue')}
PHASE={'ROLE_REVEAL':('✦','The Awakening','Your secret identity has been revealed.','night'), 'NIGHT_ACTION':('☾','Midnight Ritual','Everyone has a choice. No one knows yours.','night'), 'DAY_DISCUSSION':('☀','Village Square','Listen closely. Anyone could be lying.','day'), 'DAY_VOTING':('⚖','Village Tribunal','Choose who the village will eliminate.','vote'), 'VOTE_RUNOFF':('⚖','Final Tribunal','A tie divides the village. Vote again.','vote'), 'GAME_OVER':('✦','The Reckoning','Every secret has its price.','day')}

def render(markup): st.markdown(markup,unsafe_allow_html=True)
def hero(title,sub,kicker='WEREWOLF / THE HIDDEN VILLAGE',tone='night'):
    scene=artwork(str(ROOT/'assets'/'village-scene.svg'))
    render(f'<div class="whv-hero {tone}" style="--scene:url({scene})"><div class="whv-hero-content"><div class="whv-kicker">{esc(kicker)}</div><h1>{esc(title)}</h1><p>{esc(sub)}</p></div></div>')
def act(fn,success=None):
    try:
        fn()
        if success: st.session_state['whv_notice']=success
        st.rerun()
    except ValueError as ex: st.warning(str(ex))
    except Exception: st.error('Operation failed. Check the local runtime log.'); raise

def notice():
    msg=st.session_state.pop('whv_notice',None)
    if msg: st.toast(msg,icon='✅')

def section(title,sub=''):
    render(f'<div class="whv-section"><h2>{esc(title)}</h2>'+ (f'<p>{esc(sub)}</p>' if sub else '')+'</div>')

def stat(label,value):
    return f'<div class="whv-stat"><small>{esc(label)}</small><strong>{esc(value)}</strong></div>'
def stats(*pairs): render('<div class="whv-stats">'+''.join(stat(*p) for p in pairs)+'</div>')

def login():
    hero('The Hidden Village','Trust no one. Every vote matters.',tone='night')
    render('<div class="whv-intro"><span>☾</span> Hidden identities <span>◆</span> Secret abilities <span>⚖</span> Village trials</div>')
    tab1,tab2=st.tabs(['Enter village','Create identity'])
    for tab,kind in [(tab1,'login'),(tab2,'register')]:
        with tab:
            with st.form(kind):
                name=st.text_input('Username',max_chars=24); password=st.text_input('Password',type='password',max_chars=128)
                if kind=='register': st.caption('3–24 letters, digits or underscore · password at least 8 characters')
                if st.form_submit_button('Enter the village' if kind=='login' else 'Create identity',type='primary',use_container_width=True):
                    def go():
                        if rate_limited:
                            limit(store,'auth-global','all',60,60)
                            limit(store,'auth-account',name.strip().lower(),10,600)
                        st.session_state['user']=getattr(store,kind)(name,password)
                    act(go)

if beta_key and st.session_state.get('beta_access') != key_digest(beta_key):
    st.session_state.pop('user',None)
    st.session_state.pop('room',None)
    hero('The Hidden Village','Private beta · invitation required.')
    with st.form('beta_gate',clear_on_submit=True):
        candidate=st.text_input('Beta access key',type='password',max_chars=256)
        if st.form_submit_button('Enter',type='primary'):
            if time.time()<st.session_state.get('beta_retry',0):
                st.warning('Please wait before trying again.')
            elif access_ok(candidate,beta_key):
                st.session_state['beta_access']=key_digest(beta_key)
                st.rerun()
            else:
                st.session_state['beta_retry']=time.time()+3
                st.warning('Invalid beta access key.')
    st.stop()

if 'user' not in st.session_state: login(); st.stop()
p=st.session_state['user']
# Keep navigation accessible without opening the sidebar, including on mobile.
left,right=st.columns([2,1])
with left:
    render(f'<div class="whv-account"><span class="whv-avatar">{esc(p[:2].upper())}</span><div><strong>{esc(p)}</strong><small>{"ISOLATED UAT" if uat else "VILLAGE MEMBER"}</small></div></div>')
with right:
    if 'room' in st.session_state:
        if st.button('← Main hall',key='hall_nav',use_container_width=True): st.session_state.pop('room',None); st.rerun()
    else:
        if st.button('Sign out',key='logout_nav',use_container_width=True): st.session_state.clear(); st.rerun()
notice()

def hall():
    hero('The Village Gates','Gather your allies — or your enemies.',tone='day')
    rooms=store.my_rooms(p)
    if rooms:
        with st.expander('↻ Resume a village',expanded=True):
            r=st.selectbox('Your rooms',rooms)
            if st.button('Resume',use_container_width=True): st.session_state['room']=r; st.rerun()
    join_tab,create_tab=st.tabs(['Join a village','Create a village'])
    with join_tab:
        with st.form('join'):
            code=st.text_input('Invite code',max_chars=8,placeholder='8-character code')
            if st.form_submit_button('Join private village',type='primary',use_container_width=True):
                def join_room():
                    if rate_limited: limit(store,'join',p,15,300)
                    st.session_state.update(room=store.join(p,code))
                act(join_room)
    with create_tab:
        n=st.selectbox('Players',list(e.PRESETS),index=2)
        modes=['Express','Casual'] if globals().get('WHV_COMMUNITY',False) else ['Express','Casual','Asynchronous']+(['Manual','Accelerated'] if uat else [])
        default=os.environ.get('WHV_DEFAULT_MODE','Express')
        mode=st.selectbox('Mode',modes,index=modes.index(default) if default in modes else 0)
        desc={'Express':'Quick hunt · short rounds','Casual':'More time for debate','Asynchronous':'Play across your day','Manual':'Host controls phases · UAT only','Accelerated':'Short intervals · UAT only'}
        st.caption(desc[mode])
        w,s,g=e.PRESETS[n]; custom=st.checkbox('Custom composition')
        if custom:
            w=st.number_input('Werewolves',1,(n-1)//2,w); s=st.number_input('Seers',0,1,s); g=st.number_input('Guardians',0,1,g)
        counts=dict(Villager=n-w-s-g,Werewolf=w,Seer=s,Guardian=g)
        render('<div class="whv-stats">'+''.join(stat(ROLES[k][0]+' '+k,v) for k,v in counts.items())+'</div>')
        with st.expander('Advanced rules'):
            custom_time=mode!='Manual' and st.checkbox('Custom phase durations')
            d={}
            if custom_time:
                for k,v in e.MODES[mode].items(): d[k]=st.number_input(k.replace('_',' ').title()+' (seconds)',5,3600 if globals().get('WHV_COMMUNITY',False) else 172800,v,key='duration_'+k)
            rounds=st.number_input('Maximum rounds',1,30,10); reveal=st.checkbox('Reveal roles on elimination')
        if st.button('Open village',type='primary',use_container_width=True):
            def create_room():
                if rate_limited: limit(store,'create',p,5,3600)
                st.session_state.update(room=store.create(p,e.config(n,mode,d,counts,rounds,reveal)))
            act(create_room)

if 'room' not in st.session_state: hall(); st.stop()
code=st.session_state['room']

def lobby(r):
    hero('Gather at the Inn','The hunt begins when every seat is filled and ready.',f'PRIVATE VILLAGE / {r["config"]["mode"].upper()}')
    total=r['config']['n']; joined=len(r['members']); ready=sum(bool(m['ready']) for m in r['members'])
    render('<div class="whv-invite"><small>INVITE CODE · SHARE WITH YOUR PLAYERS</small></div>')
    st.code(code,language=None)
    stats(('Seats',f'{joined}/{total}'),('Ready',f'{ready}/{total}'),('Mode',r['config']['mode']))
    render(f'<div class="whv-meter"><span style="width:{progress(joined,total)}%"></span></div>')
    section('The guest list')
    cards=[]
    for m in r['members']:
        name=m['name']; tags=' · '.join(t for t in ['Host' if name==r['host'] else '', 'You' if name==p else ''] if t)
        cards.append(f'<div class="whv-person"><span class="whv-avatar">{esc(name[:2].upper())}</span><div class="whv-person-copy"><strong>{esc(name)}</strong><small>{esc(tags or "Villager")}</small></div><span class="whv-status {"ready" if m["ready"] else "waiting"}">{"Ready" if m["ready"] else "Waiting"}</span></div>')
    for _ in range(total-joined): cards.append('<div class="whv-person vacant"><span class="whv-avatar">+</span><div class="whv-person-copy"><strong>Open seat</strong><small>Awaiting a player</small></div></div>')
    render('<div class="whv-people">'+''.join(cards)+'</div>')
    me=next(m for m in r['members'] if m['name']==p)
    if st.button('Cancel ready' if me['ready'] else 'I am ready',type='secondary',use_container_width=True,key='ready_'+code): act(lambda:store.ready(p,code))
    if r['host']==p:
        if st.button('Begin the hunt',type='primary',disabled=joined!=total or ready!=total,use_container_width=True,key='start_'+code): act(lambda:store.start(p,code))
        if joined!=total or ready!=total: st.caption('All seats must be filled and ready before the hunt begins.')
    else: st.caption('Waiting for the host to begin the hunt.')
    with st.expander('Past games'):
        for old in store.history(p,code): st.write(f"Game {old['id']} · {old['winner']}"); st.json(old,expanded=False)

def phase_header(g):
    phase=g['phase']; icon,title,desc,tone=PHASE[phase]
    hero(icon+' '+title,desc,f'ROOM {code} / ROUND {g["round"]}',tone)
    alive=sum(v['alive'] for v in g['players'].values()); total=len(g['players'])
    if g['deadline'] is not None:
        seconds=max(0,int(g['deadline']-time.time()+.999)); dur=g['config']['durations'].get(phase)
        label=clock(seconds); cls=' urgent' if seconds<=15 else ''
        render(f'<div class="whv-timer{cls}"><div><small>PHASE ENDS IN</small><strong>{label}</strong></div><div class="whv-timer-track"><div class="whv-meter"><span style="width:{progress(seconds,dur)}%"></span></div><small>Server-synced · refreshes every 2 seconds</small></div></div>')
    elif phase!='GAME_OVER': render('<div class="whv-manual">⌛ Manual UAT · host advances phase</div>')
    stats(('Alive',f'{alive}/{total}'),('Fallen',total-alive),('Round',g['round']))
    steps=['ROLE_REVEAL','NIGHT_ACTION','DAY_DISCUSSION','DAY_VOTING','GAME_OVER']; active='DAY_VOTING' if phase=='VOTE_RUNOFF' else phase
    render('<div class="whv-steps">'+''.join(f'<span class="{"current" if x==active else ""}">{label}</span>' for x,label in zip(steps,['Reveal','Night','Day','Vote','End']))+'</div>')

def role_card(me):
    role=me['role']; icon,faction,desc,tone=ROLES[role]
    src=artwork(str(ROOT/'assets'/'icons'/(role.lower()+'.svg')))
    render(f'<div class="whv-role {tone}"><img src="{src}" alt="{esc(role)} emblem"><div><small>YOUR SECRET ROLE · {esc(faction.upper())}</small><h2>{esc(role)}</h2><p>{esc(desc)}</p></div></div>')

def journal(g):
    me=g['me']; role=me['role']
    with st.expander('Private discoveries',expanded=False):
        if role=='Werewolf': st.write('Pack: '+', '.join(k for k,v in g['players'].items() if v['role']=='Werewolf'))
        if not me['investigations'] and role!='Werewolf': st.caption('No private discoveries yet.')
        for i in reversed(me['investigations']):
            result='Werewolf' if i['is_wolf'] else 'Not a Werewolf'
            render(f'<div class="whv-event"><small>NIGHT {esc(i["round"])}</small><strong>{esc(i["target"])}</strong><span>{result}</span></div>')
    section('My secret journal','Your notes and ritual choices. Only you can read them.')
    entries=ritual.entries(p,code,g['game_id'])
    for item in entries:
        label=(item['target'] or 'Pass') if item['sealed'] else 'Not sealed'
        render(f'<div class="whv-event"><small>NIGHT {item["round_no"]}</small><strong>{esc(label)}</strong><p>{esc(item["note"])}</p></div>')
    if not entries: st.caption('No private notes yet.')

def select_card(key, value):
    st.session_state[key]=value

def target_cards(g, key, initial, pass_label, runoff=None):
    # Same public roster for every night role; role-only restrictions are enforced on seal.
    targets=public_targets(g['players'],p,runoff)
    draft='whv_draft_'+key
    options=[None]+targets
    if draft not in st.session_state or st.session_state[draft] not in options:
        st.session_state[draft]=initial if initial in options else None
    selected=st.session_state[draft]
    with st.container(key='whv_cards_'+key):
        for offset in range(0,len(targets),2):
            cols=st.columns(2)
            for i,name in enumerate(targets[offset:offset+2]):
                with cols[i]:
                    label=f'{public_avatar(name)}  {name}'+('  ✓' if selected==name else '')
                    st.button(label,key=f'card_{key}_{offset+i}',type='primary' if selected==name else 'secondary',use_container_width=True,on_click=select_card,args=(draft,name),help='Select resident')
        st.button(('✓  ' if selected is None else '')+pass_label,key='pass_'+key,type='primary' if selected is None else 'secondary',use_container_width=True,on_click=select_card,args=(draft,None))
    render(f'<div class="whv-selection"><small>YOUR PRIVATE SELECTION</small><strong>{esc(selected or pass_label)}</strong></div>')
    return selected

def action_panel(g,cmd,key):
    phase=g['phase']; me=g['me']; alive=me['alive']
    if phase=='NIGHT_ACTION':
        section('Midnight Ritual','Choose a resident or pass. Every player has a private ritual.')
        with st.expander('Private instruction',expanded=False): st.write(instruction(me))
        entry=next((x for x in ritual.entries(p,code,g['game_id']) if x['phase_id']==g['phase_id']),None)
        existing=entry['target'] if entry and entry['sealed'] else g['actions'].get(p)
        t=target_cards(g,'night_'+key,existing,'Pass')
        if st.button('Seal your decision',key='seal_'+key,type='primary',use_container_width=True):
            act(lambda:ritual.seal(p,code,g['game_id'],g['phase_id'],t))
        if (entry and entry['sealed']) or p in g['actions']:
            st.caption('✓ Decision sealed · You may revise until the phase closes.')
        else: st.caption('Your decision is private. You may revise until the phase closes.')
        return
    if not alive and phase!='GAME_OVER':
        render('<div class="whv-spirit"><strong>♧ The Spirit Realm</strong><p>You have fallen. Watch the village, but you can no longer affect the game.</p></div>'); return
    if phase=='ROLE_REVEAL': st.info('Open My role to learn your identity. Keep it secret.'); return
    if phase in ('DAY_VOTING','VOTE_RUNOFF'):
        section('Cast your ballot','Tap a resident card, then confirm. Your choice stays secret until the tribunal closes.')
        t=target_cards(g,'vote_'+key,g['vote'],'Abstain',g['runoff'] if phase=='VOTE_RUNOFF' else None)
        if st.button('Seal ballot',key='seal_vote_'+key,type='primary',use_container_width=True): act(lambda:cmd('vote',t))
        if g['voted']: st.caption('✓ Ballot sealed: '+(g['vote'] or 'Abstain')+' · You may revise before the deadline.')
    elif phase=='DAY_DISCUSSION': st.info('Discuss suspicions in Village whispers. Voting opens after discussion.')

def midnight_whispers(g,cmd,key):
    # Identical closed panel and input for all participants; faction messages remain server-filtered.
    wolf=g['me']['alive'] and g['me']['role']=='Werewolf'
    with st.expander('Midnight whispers',expanded=False):
        st.caption('Private space · Keep your screen to yourself.')
        entry=next((x for x in ritual.entries(p,code,g['game_id']) if x['phase_id']==g['phase_id']),None)
        if wolf:
            messages=[m for m in g['messages'] if m['channel']=='wolf'][-20:]
            rows=[f'<div class="whv-message"><div><strong>{esc(m["sender"])}</strong><small>{timestamp(m["time"])}</small></div><p>{esc(m["body"])}</p></div>' for m in reversed(messages)]
            render('<div class="whv-chat">'+(''.join(rows) or '<p class="whv-empty">No whispers yet.</p>')+'</div>')
        else:
            note=entry['note'] if entry else ''
            render('<div class="whv-chat">'+(f'<div class="whv-message mine"><p>{esc(note)}</p></div>' if note else '<p class="whv-empty">No whispers yet.</p>')+'</div>')
        with st.form('midnight_message_'+key,clear_on_submit=True):
            body=st.text_input('Private whisper',max_chars=500,placeholder='Write a thought…',key='whisper_'+key)
            if st.form_submit_button('Seal whisper',use_container_width=True):
                if wolf: act(lambda:cmd('wolf',body=body))
                else: act(lambda:ritual.note(p,code,g['game_id'],g['phase_id'],body))
        with st.expander('Private channel details'):
            st.caption('Pack-only conversation. Never public.' if wolf else 'Private journal. A new whisper replaces your note for this night. No one else receives it.')
    with st.expander('Personal note',expanded=False):
        entry=next((x for x in ritual.entries(p,code,g['game_id']) if x['phase_id']==g['phase_id']),None)
        with st.form('personal_'+key):
            note=st.text_area('Private note',value=entry['note'] if entry else '',max_chars=500,key='personal_text_'+key)
            if st.form_submit_button('Save private note',use_container_width=True): act(lambda:ritual.note(p,code,g['game_id'],g['phase_id'],note))

def whispers(g,cmd,key):
    phase=g['phase']; me=g['me']; role=me['role']; alive=me['alive']; over=phase=='GAME_OVER'
    if phase=='NIGHT_ACTION': midnight_whispers(g,cmd,key); return
    channel='public' if phase in ('DAY_DISCUSSION','DAY_VOTING','VOTE_RUNOFF') else None
    section('Pack whispers' if channel=='wolf' and alive else 'Village whispers','Private pack channel · latest first' if channel=='wolf' and alive else 'Visible conversation · latest first')
    messages=list(reversed([m for m in g['messages'] if m['channel']=='public'][-40:]))
    rows=[]
    for msg in messages:
        mine=msg['sender']==p
        rows.append(f'<div class="whv-message {"mine" if mine else ""}"><div><strong>{esc(msg["sender"])}</strong><small>{esc(msg["channel"].upper())} · {timestamp(msg["time"])}</small></div><p>{esc(msg["body"])}</p></div>')
    render('<div class="whv-chat">'+(''.join(rows) if rows else '<p class="whv-empty">No whispers yet. The village is quiet.</p>')+'</div>')
    if alive and not over and channel:
        with st.form('chat'+key,clear_on_submit=True):
            body=st.text_input('Pack whisper' if channel=='wolf' else 'Village message',max_chars=500,placeholder='Share a suspicion…',key='message'+key)
            if st.form_submit_button('Send whisper',use_container_width=True): act(lambda:cmd(channel,body=body))
    else: st.caption('Read only · messaging is not available in this phase.')

def chronicle(g):
    result=ballot_result(g['events'])
    if result:
        section(f'Last tribunal · Round {result["round"]}','Completed ballot only — never live votes.')
        total=len(result['pairs'])
        for name,n in sorted(result['tally'].items(),key=lambda x:(-x[1],x[0])):
            render(f'<div class="whv-ballot"><div><strong>{esc(name)}</strong><span>{n} / {total}</span></div><div class="whv-meter"><span style="width:{progress(n,total)}%"></span></div></div>')
        with st.expander('Individual ballots'):
            for voter,target in result['pairs']: st.text(f'{voter} → {target}')
    section('The chronicle','Every public event, newest first.')
    render('<div class="whv-timeline">'+''.join(f'<div class="whv-event"><small>ROUND {esc(x["round"])}</small><p>{esc(x["text"])}</p></div>' for x in reversed(g['events']) if x['scope']=='public')+'</div>')

@st.fragment(run_every=2)
def village():
    try:
        r=store.lobby(p,code)
        if r['game'] is None: lobby(r); return
        g=store.game_view(p,code)
    except ValueError as ex: st.error(str(ex)); return
    phase=g['phase']; me=g['me']; over=phase=='GAME_OVER'; key=f"{p}-{g['game_id']}-{g['phase_id']}"
    phase_header(g)
    if over:
        result={'VILLAGERS':'Villagers win','WEREWOLVES':'Werewolves win','DRAW':'The village ends in a draw','ABORTED':'Game aborted'}.get(g['winner'],str(g['winner']))
        render(f'<div class="whv-result"><small>THE FINAL RECKONING</small><h2>🏆 {esc(result)}</h2><p>All identities are now revealed.</p></div>')
        if p==g['host'] and st.button('Play again · Rematch',type='primary',use_container_width=True,key='rematch'+key): act(lambda:store.rematch(p,code,g['game_id']))
    if uat and p==g['host'] and g['config']['mode']=='Manual' and not over:
        if st.button('UAT: advance phase →',use_container_width=True,key='advance'+key): act(lambda:store.command(p,code,g['game_id'],g['phase_id'],'advance'))
    def cmd(kind,target=None,body=None): store.command(p,code,g['game_id'],g['phase_id'],kind,target,body)
    # Stable tab and form keys retain selection across scheduled fragment refreshes.
    pages=['Play','Residents','Whispers','Chronicle','My role']
    selected=st.radio('Village navigation',pages,horizontal=True,label_visibility='collapsed',key='nav_'+p+'_'+str(g['game_id']))
    if selected=='Play':
        if not over: action_panel(g,cmd,key)
        else: section('Final identities'); render(resident_cards(g['players'],p,g['host']))
        # Public and faction chat can be reached without leaving the action screen.
        if not over and phase in ('NIGHT_ACTION','DAY_DISCUSSION','DAY_VOTING','VOTE_RUNOFF'): whispers(g,cmd,key)
        latest=[x for x in g['events'] if x['scope']=='public'][-1:]
        if latest: render(f'<div class="whv-event"><small>LATEST EVENT</small><p>{esc(latest[0]["text"])}</p></div>')
    elif selected=='Residents':
        section('Village residents','Public identities and status.')
        visible={n:dict(v,role=v['role'] if over or (not v['alive'] and g['config']['reveal']) else None) for n,v in g['players'].items()}
        render(resident_cards(visible,p,g['host']))
    elif selected=='Whispers': whispers(g,cmd,key)
    elif selected=='Chronicle': chronicle(g)
    else:
        with st.expander('Reveal my secret role',expanded=False): role_card(me)
        journal(g)
    if p==g['host'] and not over:
        with st.expander('Host controls'):
            confirm=st.checkbox('Confirm abort',key='abort'+key)
            if st.button('Abort game',disabled=not confirm,key='abort_button'+key): act(lambda:cmd('abort'))
village()

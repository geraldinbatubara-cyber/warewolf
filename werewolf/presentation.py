"""Pure presentation helpers. Only consumes the already filtered player view."""
import html
from collections import Counter
from datetime import datetime, timezone

def esc(value):
    return html.escape(str(value), quote=True)

def clock(seconds):
    seconds=max(0,int(seconds))
    h, rem=divmod(seconds,3600); m,s=divmod(rem,60)
    return f'{h:02}:{m:02}:{s:02}' if h else f'{m:02}:{s:02}'

def progress(value,total):
    return max(0,min(100,round(100*value/total))) if total else 0

def ballot_result(events):
    """Read public completed ballots only; never inspect active vote state."""
    for event in reversed(events):
        text=event['text']
        if event.get('scope', 'public')=='public' and text.startswith('Ballots: '):
            pairs=[]
            for item in text[len('Ballots: '):].split(', '):
                voter,sep,target=item.partition(' → ')
                if not sep: return None
                pairs.append((voter,target))
            return {'round':event['round'],'tally':Counter(t for _,t in pairs),'pairs':pairs}
    return None

def timestamp(value):
    return datetime.fromtimestamp(value,timezone.utc).strftime('%H:%M UTC')

def resident_cards(players,viewer,host):
    parts=[]
    for name,p in players.items():
        status='Alive' if p['alive'] else 'Fallen'
        identity=esc(p['role']) if p.get('role') else 'Identity hidden'
        tags=' · '.join(x for x in ['You' if name==viewer else '', 'Host' if name==host else ''] if x)
        parts.append(f'<div class="whv-person {"fallen" if not p["alive"] else ""}"><span class="whv-avatar">{esc(name[:2].upper())}</span><div class="whv-person-copy"><strong>{esc(name)}</strong><small>{identity}{" · "+esc(tags) if tags else ""}</small></div><span class="whv-status">{status}</span></div>')
    return '<div class="whv-people">'+''.join(parts)+'</div>'

from werewolf.presentation import esc, clock, progress, ballot_result, timestamp, resident_cards
from werewolf import engine as e
import random

def test_escape_markup():
    assert esc('<img src=x onerror="alert(1)">') == '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;'

def test_clock_formats():
    assert clock(-10)=='00:00'
    assert clock(62)=='01:02'
    assert clock(3601)=='01:00:01'

def test_progress_bounds():
    assert progress(3,8)==38 and progress(5,0)==0 and progress(11,10)==100 and progress(-1,10)==0

def test_ballot_public_result_only():
    events=[dict(round=1,text='Ballots: a → b, b → Abstain, c → b'),dict(round=1,text='b has fallen.')]
    assert ballot_result(events)['tally']=={'b':2,'Abstain':1}
    assert ballot_result([]) is None
    assert ballot_result([dict(round=1,text='Ballots: a → b',scope='private')]) is None
    assert ballot_result([dict(round=1,text='Ballots: malformed')]) is None

def test_latest_runoff_ballot():
    events=[dict(round=1,text='Ballots: a → b, b → a'),dict(round=1,text='Runoff: a, b'),dict(round=1,text='Ballots: a → b, b → Abstain')]
    assert ballot_result(events)['tally']=={'b':1,'Abstain':1}

def test_residents_filtered_view_does_not_infer_roles():
    g=e.new_game([f'p{i}' for i in range(8)],e.config(8,'Manual'),0,random.Random(1))
    viewer=next(k for k,v in g['players'].items() if v['role']=='Villager')
    view=e.view(g,viewer)
    markup=resident_cards(view['players'],viewer,'p0')
    assert 'Werewolf' not in markup and 'Seer' not in markup and 'Guardian' not in markup
    assert markup.count('Identity hidden')==7
    assert markup.count('Villager')==1

def test_resident_names_escape():
    markup=resident_cards({'<script>':{'alive':False,'role':None}},'x','y')
    assert '<script>' not in markup and '&lt;script&gt;' in markup and 'Fallen' in markup

def test_utc_timestamp():
    assert timestamp(0)=='00:00 UTC'

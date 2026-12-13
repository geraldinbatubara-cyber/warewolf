import pytest
from pathlib import Path
from werewolf.community import cloud_settings
from werewolf.store import Store
from werewolf.engine import config

@pytest.mark.parametrize('value',[None,'short',' '*32,123,'x'*257])
def test_cloud_rejects_missing_or_bad_key(value,tmp_path):
    with pytest.raises(ValueError): cloud_settings({'WHV_BETA_KEY':value},tmp_path)

def test_cloud_path_shared_and_isolated(tmp_path):
    key='secret-test-key-for-local-tests-only'
    p,k=cloud_settings({'WHV_BETA_KEY':key},tmp_path)
    assert k==key and Path(p)==tmp_path/'.whv-local/community.sqlite3'
    assert cloud_settings({'WHV_BETA_KEY':key},tmp_path)==(p,k)
    a=Store(p,False); b=Store(p,False)
    a.register('alice','password123')
    assert b.login('alice','password123')=='alice'
    assert not (tmp_path/'.whv-local/dev.sqlite3').exists()
    with pytest.raises(ValueError): Store(p,True)

def test_cloud_uat_disabled(tmp_path):
    p,_=cloud_settings({'WHV_BETA_KEY':'x'*32},tmp_path)
    a=Store(p,False);a.register('alice','password123')
    for mode in ('Manual','Accelerated'):
        with pytest.raises(ValueError): a.create('alice',config(6,mode))

def test_cloud_access_driven_phase(tmp_path):
    p,_=cloud_settings({'WHV_BETA_KEY':'x'*32},tmp_path)
    now=[1000];a=Store(p,False,clock=lambda:now[0]);b=Store(p,False,clock=lambda:now[0])
    names=[f'player{i}' for i in range(6)]
    for n in names:a.register(n,'password123')
    code=a.create(names[0],config(6,'Express'))
    for n in names:b.join(n,code);a.ready(n,code)
    a.start(names[0],code);now[0]+=15
    assert b.game_view(names[0],code)['phase']=='NIGHT_ACTION'
    now[0]+=120
    assert a.game_view(names[1],code)['phase']=='DAY_DISCUSSION'


def test_public_mode_uses_same_database_without_beta_key(tmp_path):
    path, key = cloud_settings({'WHV_PUBLIC_ACCESS': True}, tmp_path)
    assert key is None
    original, _ = cloud_settings({'WHV_BETA_KEY': 'x'*32}, tmp_path)
    assert path == original
    Store(original, False).register('alice', 'password123')
    assert Store(path, False).login('alice', 'password123') == 'alice'

def test_public_mode_ignores_old_key(tmp_path):
    assert cloud_settings({'WHV_PUBLIC_ACCESS': True, 'WHV_BETA_KEY': 'old'}, tmp_path)[1] is None

@pytest.mark.parametrize('value', ['true', 'false', 1, None])
def test_public_mode_rejects_non_boolean(value, tmp_path):
    with pytest.raises(ValueError):
        cloud_settings({'WHV_PUBLIC_ACCESS': value, 'WHV_BETA_KEY': 'x'*32}, tmp_path)

def test_public_mode_retains_rate_limit_guards():
    import ast
    tree = ast.parse((Path(__file__).resolve().parents[1] / 'app.py').read_text(encoding='utf-8'))
    guards = [n for n in ast.walk(tree) if isinstance(n, ast.If) and isinstance(n.test, ast.Name) and n.test.id == 'rate_limited']
    scopes = {call.args[1].value for guard in guards for node in guard.body for call in ast.walk(node) if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == 'limit'}
    assert scopes == {'auth-global', 'auth-account', 'join', 'create'}
    assert not any(isinstance(n, ast.If) and isinstance(n.test, ast.Name) and n.test.id == 'beta_key' for n in ast.walk(tree))

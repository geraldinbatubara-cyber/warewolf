"""Role-independent public card model and private instructions."""
import hashlib

def public_avatar(name):
    # Deterministic public symbol, never based on role or secret state.
    symbols = ('♜','✦','❖','☘','☀','♞','⚜','◆')
    return symbols[hashlib.sha256(name.encode('utf-8')).digest()[0] % len(symbols)]

def public_targets(players, viewer, runoff=None):
    return [name for name, data in players.items() if data['alive'] and name != viewer and (runoff is None or name in runoff)]

def instruction(me):
    if not me['alive']:
        return 'Remember a resident. Your choice is a private note only; it cannot affect the game.'
    return {
        'Villager':'Observe a resident you suspect. This is a private note, not an ability.',
        'Werewolf':'Choose a victim outside your pack, or pass. Your choice counts toward the pack attack.',
        'Seer':'Choose a resident to investigate, or pass. Your result will be private.',
        'Guardian':'Choose a resident to protect, or pass. Do not repeat your last protected resident.',
    }[me['role']]

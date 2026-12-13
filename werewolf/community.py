"""Single-instance Community Cloud beta: SQLite, no external database."""
from pathlib import Path


def cloud_settings(secrets, root):
    key = secrets.get('WHV_BETA_KEY', '')
    if not isinstance(key, str) or not 24 <= len(key) <= 256 or not key.strip():
        raise ValueError('A private beta access key (24–256 characters) is required')
    return str(Path(root).resolve() / '.whv-local' / 'community.sqlite3'), key

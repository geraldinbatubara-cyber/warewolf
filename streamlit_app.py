"""Use this entrypoint on Streamlit Community Cloud only."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name('app.py')),init_globals={'WHV_COMMUNITY':True},run_name='__main__')

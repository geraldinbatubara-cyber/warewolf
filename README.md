# Werewolf — The Hidden Village

Trust no one. Every vote matters.

Python + Streamlit social deduction game for 6–12 players. Four core roles, private rooms, Midnight Ritual, card voting, private notes and rematch. This is the R3 lightweight cloud beta. No external database is required.

For deployment, see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Use `streamlit_app.py` on Community Cloud; `app.py` remains the local/LAN entrypoint. The cloud beta needs only `WHV_BETA_KEY` in Streamlit Secrets. SQLite data is temporary in cloud hosting and may be lost on restart.

Local Windows scripts: `scripts/bootstrap.ps1`, `scripts/run-local.ps1`, `scripts/run-uat.ps1` and `scripts/test.ps1`. Keep test and cloud workspaces separate from the existing LAN installation.

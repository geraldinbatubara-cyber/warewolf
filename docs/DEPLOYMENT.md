# WHV-DEPLOY-03 — Lightweight Cloud Edition

Closed synchronous beta. No external database, no Neon account. The Community Cloud entrypoint is `streamlit_app.py`, which uses a shared SQLite file in `.whv-local/community.sqlite3`. Files are ephemeral on Community Cloud: accounts, rooms, journals and active games may be lost at restart/redeploy. Use Express or Casual only; custom phases are capped at one hour. UAT is disabled. The game advances on player access/refresh, not on a guaranteed background scheduler. The old optional `cloud_start.py` remains for regression coverage; Community Cloud does not launch it.

## Publish and deploy
1. Extract into a new Windows directory, separate from the LAN project. Run `powershell -NoProfile -ExecutionPolicy Bypass -File .\Publish-Community.ps1 -Publish`. This checks file hashes, empty remote, dependencies, tests and a staged allowlist, then commits and pushes to the specified repository without force. Git and Python must be installed and GitHub access authorized. If publication fails, do not delete `.git` or force push; diagnose the output.
2. Open https://share.streamlit.io and connect the GitHub account. Create app from `geraldinbatubara-cyber/warewolf`, branch `main`, entrypoint `streamlit_app.py`. Select Python 3.12. Choose an available subdomain, e.g. `werewolf-hidden-village`.
3. Advanced settings > Secrets: copy the entire local `.whv-local/streamlit-secrets.toml` created by the script. Do not commit or post its contents publicly. No other secrets are needed. Click Deploy.
4. Confirm the beta access gate. Share the actual HTTPS URL and beta key privately; each player creates a distinct username/password (not a reused important password). Host creates a room and shares the invite code. Test two phones on independent networks and then a full 6–8-player game, including reconnect, hidden roles, ritual, voting, victory and rematch. Do not expose to unrestricted public audiences.

Do not push updates while a match is active. SQLite is suitable for a limited single-instance beta, not guaranteed durable hosting. Use PostgreSQL only when persistent accounts/history or more robust asynchronous play becomes necessary.

## Public access update
Set `WHV_PUBLIC_ACCESS = true` in Streamlit Secrets (TOML boolean, not a quoted string). The old key may be retained for reverting to closed beta; players are not prompted in public mode. Account login, private room invites and cloud rate limits remain enabled. Deploy only between games, and smoke-test a new browser session. To restore the beta gate, set `WHV_PUBLIC_ACCESS = false` and retain a valid `WHV_BETA_KEY`.

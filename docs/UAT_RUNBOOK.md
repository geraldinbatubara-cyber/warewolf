# Manual UAT
1. Run bootstrap, then manual UAT. Record database path and port. Use independent browser profiles/devices (tabs in same profile may share login behavior).
2. Register six or eight accounts; host creates a Manual room. Every account joins with invite code and toggles ready. Host starts. Verify own role, pack membership only for wolves, no other secrets.
3. Host advances reveal. Wolves submit same target. Seer investigates. Guardian protects a target (8-player preset). Verify saved action and ability to change. Host advances. Compare public events across accounts and Seer journal only on own account.
4. Post public messages; host advances to voting. Submit ballots. Verify private ballot before close and public ballot after. Test ties, runoff, abstain. Verify dead player cannot chat or vote. Continue until winner, verify identities revealed and rematch resets.
5. Record browser/phone viewport findings and console errors. Restart local development runtime and confirm room persistence (UAT script intentionally starts new database, so use same WHV_DB manually if testing restart). No external deployment.

# One agent per area (owner rule, 2026-12-02)

Several AI agents work on KharchaBook. Twice they edited the same folders at the same time, and releases
nearly collided on version and update sequence numbers. From now on:

1. **Claim before you change.** `python tools/checks/work_lock.py status`, then
   `python tools/checks/work_lock.py claim <area> --agent <name> --folder <your worktree> --note "<task>"`.
   If the area is held by someone else, stop and ask the owner. Release it when your work is merged.
2. **Areas:** `backend` (windows/*.py and Python tests), `screens` (windows/static and e2e tests),
   `android`, `release` (version bump, build, sign, publish), `docs`.
3. **Only one releaser.** Whoever holds `release` is the only one who bumps versions, signs or publishes.
   The next update sequence is always the live public sequence + 1.
4. **Never work in another agent's folder.** Make your own worktree from `main`. Before building on any
   folder, run `python tools/checks/work_lock.py check <folder>`: uncommitted changes nobody claimed are
   someone else's unfinished work; do not ship them.
5. **main = what is released.** Every public release is merged to `main` the same day. Nothing is
   released from uncommitted files.
6. **Checks before merge.** `python tools/checks/check_all.py` must say `RESULT: PASS` before any PR is
   merged, and `--full` before any release. Report the summary line in the PR.

Locks live in `J:\DevEnv\projects\KharchaBook\DevTools\WORK_LOCKS` (set `KB_LOCK_DIR` to change it). The owner can delete a
stale lock file at any time.

Current split (owner, 2026-12-02): the other agent works on UI/UX (`screens`); Claude works on
`backend`, `android`, CI/checks and `release`.

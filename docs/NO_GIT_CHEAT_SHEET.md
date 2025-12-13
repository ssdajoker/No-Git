# No-git Cheat Sheet (Mommy Mode)
You are safe here. No-git keeps the truth straight so you can breathe and follow the prompts.

## Start Here
- Turn on gentle guidance when you want it: add `--mommy` to commands or set `NOGIT_MOMMY=1`.
- Run these in order when unsure: `python -m nogit fix`, `python -m nogit verify`, `python -m nogit release`.
- Tests come from `nogit_state.yaml` (`gates.tests_command`); default is `pytest -q`.
- Remember: `verify` never writes, `fix` writes derived files, `release` only tags after a clean verify.

## Daily Loop (Comfort Version)
1) Check where you are: `python -m nogit --mommy guide`. It tells you the phase, status, and next commands.  
2) Let No-git regenerate truth: `python -m nogit --mommy fix`.  
3) Ask it to prove everything matches: `python -m nogit --mommy verify`. If it says “drift,” go back to fix.  
4) Ready to tag? `python -m nogit --mommy release`. If blocked, it will tell you the next step.  
5) Need reassurance? `python -m nogit --mommy doctor` checks the environment; `python -m nogit help` lists local docs.

## Key Ideas (Keep in Your Pocket)
- Truth = state (`nogit_state.yaml`) + history (git) + tests. Derived files (README blocks, changelog, reports) mirror that truth.
- No-git prefers determinism: same inputs, same outputs. If something drifts, it will point at the exact files.
- Safe by default: verify reads only; fix is explicit; release refuses unless tests are green and drift-free.
- Offline is okay: you can create bundles/capsules when the network is down.

## Commands at a Glance
- Guidance: `python -m nogit guide` (status + suggested commands), `python -m nogit help` (paths to local docs).
- Derive/Check: `python -m nogit fix` (writes derived files), `python -m nogit verify` (checks drift + runs tests), `python -m nogit release` (verify + tag).
- Health: `python -m nogit doctor` (env/setup scan), `python -m nogit cov` (run tests, ensure `coverage.xml` exists).
- Audits: `python -m nogit audit` (purpose map + audit report), `python -m nogit audit --giga` (GIGA audit + scorecard), `python -m nogit audit --mega` (refresh mega audit snapshot).
- Policy helpers: `python -m nogit decide --goal ship` (text decision on what to do next), `python -m nogit gauntlet --tier N` (0-5, runs tiered checks).
- Transport/offline: `python -m nogit handoff bundle` (git bundle with instructions), `python -m nogit handoff mbox` (mailbox patch), `python -m nogit capsule build` (bundle + state snapshot), `python -m nogit capsule verify --path <dir>` (check capsule completeness), `python -m nogit net` (quick network probe), `python -m nogit prefetch` (safe fetch), `python -m nogit push` (verify then git push when allowed).
- CI tooling: `python -m nogit ci emit --out reports/ci/event.json`, `python -m nogit ci ingest <path>`, `python -m nogit ci status`.
- Seal and vibes: `python -m nogit seal` (prints the seal; add `--animate` to watch it move).

## Mommy Mode Phrases to Expect
- “Take a breath—I'll guide you” when waiting on locks or when a command fails.
- Gentle next steps after failures (e.g., rerun fix after drift, rerun tests after failures).
- Reassurance that verify is non-mutating and that you can retry safely.

## When Something Feels Off
- Drift detected on verify: run `python -m nogit fix`, then `python -m nogit verify` again until clean.
- Tests failing: run the test command directly (from state), fix failures, then re-run verify.
- Coverage complaints: generate `coverage.xml` (e.g., `pytest -q --cov --cov-report=xml`), then re-run verify.
- Locked by another process: wait a moment and retry `python -m nogit fix` or `python -m nogit release`.
- Network blocked: use `python -m nogit handoff bundle` to create a portable bundle, or stay offline and keep verifying locally.

## Release Nerves Checklist
- Clean tree? (No uncommitted changes)
- Drift-free? (`python -m nogit verify` returns clean)
- Tests green? (verify will stop if not)
- Transport ready? (if offline, bundle/capsule will be offered)
- Then: `python -m nogit --mommy release`

## Signed Tags (Optional)
- If you want signed release tags, set `transport.require_signed_tags: true` in `nogit_state.yaml`.
- Prereq: a working GPG setup for git signing (e.g., `git config user.signingkey ...`).
- When enabled, `nogit release` creates a signed tag via `git tag -s` and fails with a clear message if signing isn’t configured.

## Tiny Glossary
- Drift: Derived files differ from truth; fix regenerates them.
- Derived: Auto-written files (README blocks, changelog, reports).
- Bundle: Single file with refs for offline handoff.
- Capsule: Bundle plus state snapshot and reports.
- Phase Rail: Roadmap of maturity—Phase 1 (state), 2 (derivation), 3 (enforcement).

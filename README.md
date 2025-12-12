# No-git Playground

This repository is used to exercise the No-git workflow. All work should be done on feature branches using the `codex/<task-slug>` pattern.

<!-- NOGIT:BEGIN Status Summary -->
- Project: No-git Playground
- Version: 0.1.0
- Phase: 3
- Status: in-progress
- Backend: git (trunk=main)
- Last tag: (none)
- Unreleased commits: 10
<!-- NOGIT:END Status Summary -->

<!-- NOGIT:BEGIN Command Index -->
- nogit guide: Show phase rail position and next steps
- nogit doctor: Check environment and state validity
- nogit audit: Generate purpose map and audit report
- nogit fix: Write derived artifacts
- nogit verify: Check drift and run tests without writing
- nogit release: Tag release after verify on clean tree
<!-- NOGIT:END Command Index -->

<!-- NOGIT:BEGIN Mommy Quickstart -->
1. Take a breath—I'll guide you.
2. Run `python -m nogit fix` to regenerate docs/changelog.
3. Run `python -m nogit verify` to be sure everything matches.
4. When green and clean, run `python -m nogit release`.
5. Tests run with: pytest -q
<!-- NOGIT:END Mommy Quickstart -->

## Quickstart

Run the No-git CLI:

```
python -m nogit guide
python -m nogit fix
python -m nogit verify
```
Add `--mommy` to any command for guided next steps.

See `nogit_state.yaml` for canonical project metadata.

### Shell Helpers
- Source `tools/nogit-shell.sh` (or `tools/nogit-shell.ps1`) for aliases like `ngf` (fix), `ngv` (verify), `ngr` (release), `nghelp` (open local docs).
- Prompt segment uses `.nogit_cache.json` for quick status; optional `tools/nogit-helper.py` can refresh the cache.

## No-git Context Pack

You are Codex. Do not ask questions. Use this as the product/spec context for “No-git (son of Solo Git).”

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
NO-GIT CONTEXT PACK (Purpose, Vision, Principles, Non-goals)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

NAME
No-git (son of Solo Git)

TAGLINE
“No git in your head. Just intent → test → truth.”

CORE PHILOSOPHY (NON-NEGOTIABLE)
1) Tests are the review.
2) State is the truth.

PURPOSE STATEMENT (1 sentence)
No-git is a deterministic automation layer that turns project truth (state + history + tests) into derived artifacts and enforced workflow—so humans stop manually maintaining process documents.

VISION STATEMENT (what “done” feels like)
A solo dev can run one command and confidently ship:
- The repo explains itself (status, phase, version, next steps) from the CLI.
- CHANGELOG and key doc blocks are derived, not edited.
- CI blocks drift automatically.
- Releases are impossible unless tests are green.
Git may exist underneath, but the user never has to “think in git.”

WHAT NO-GIT IS (definition)
- A repo-level “truth engine” that:
  - reads canonical state (nogit_state.yaml)
  - reads VCS history (via an adapter: GitEngine preferred; git CLI fallback)
  - derives artifacts (CHANGELOG.md + injected doc blocks + audit reports)
  - enforces policy (verify/fix/release + CI)
- A CLI that explains and guides (including “Mommy mode” for beginners).

WHAT NO-GIT IS NOT (non-goals)
- Not a replacement for Git’s object database (at least initially).
- Not an AI coding agent framework.
- Not a branching/PR workflow product.
- Not a UI app.
- Not a plugin ecosystem (Phase 6 stuff is out of scope).
- Not “smart” in the ML sense—No-git is deterministic and boring by design.

CORE USER PROMISES
- No drift: docs and changelog match reality or CI fails.
- No ceremony: user doesn’t write changelog sections or “status summaries.”
- No guessing: “truth” is computed from state/history/tests.
- No footguns: verify is non-destructive; fix is explicit; release is gated.

OPERATING MODEL (mental model)
- Canonical state: `nogit_state.yaml` defines “what we believe is true.”
- Repository history: provides “what happened” (commits/tags/diffs).
- Tests: provide “what is acceptable.”
- Derived artifacts: are rebuilt from truth; humans don’t hand-edit them.
- Enforcement: CI runs verify and refuses drift.

GLOSSARY (tight)
- State: canonical config in nogit_state.yaml
- Truth: state + history + test results
- Derived: files generated from truth (CHANGELOG, doc blocks, audit reports)
- Drift: derived outputs don’t match what No-git would regenerate
- Verify: prove truth; fail on drift or failing tests
- Fix: rewrite derived outputs deterministically
- Release: verify + tag + (optional) bump

PHASE RAIL (what “complete” means)
Phase 1 — Canonical State + Backend Adapter
- Unlock: nogit_state.yaml exists + VCSAdapter returns history/tags/diffs/files from a backend (GitEngine preferred).
Phase 2 — Derivation Engine
- Unlock: CHANGELOG.md + doc sections generated reproducibly from truth.
Phase 3 — Enforcement
- Unlock: CI refuses drift; release requires green tests.
Phase 4 — Polish
- Unlock: contributors can’t “do it wrong” (great errors, deterministic behavior, audit tools, docs, tests).

DESIGN PRINCIPLES (engineer-facing)
- Deterministic outputs: stable ordering, normalized timestamps/dates, no local timezone dependency.
- Safe by default: `verify` never mutates the working tree.
- Explicit mutation: `fix` is the only command that writes derived artifacts.
- Adapter boundary: No-git core logic must not care whether backend is GitEngine or git CLI.
- Minimal dependencies: prefer stdlib; keep third-party packages minimal.
- CI-first: anything important is enforced in CI.
- Human-friendly failure: errors must say what to do next.
- Idempotency: running fix twice produces no change the second time.
- Small surface area: a few commands that do the whole job.
- Auditability: generate reports (purpose map, drift report) so maintainers can reason about changes.

“MOMMY MODE” (UX CONTRACT)
When `--mommy` or env `NOGIT_MOMMY=1` is enabled:
- The CLI explains what it’s doing in simple steps.
- On success/failure it suggests the next 3 likely commands.
- It offers reassurance + concrete actions (no fluff, but comforting).
- It never becomes sexual; it’s purely beginner onboarding.

REQUIRED CLI BEHAVIOR (high-level)
- `nogit guide`: shows “you are here” in the phase rail + suggested next steps
- `nogit doctor`: checks environment and setup
- `nogit audit`: cohesion/purpose audit across repo files
- `nogit fix`: writes derived artifacts (changelog + doc blocks + reports)
- `nogit verify`: validates state, checks drift (without writing), runs tests
- `nogit release`: requires clean tree + verify pass + tags release

REQUIRED DERIVED ARTIFACTS (baseline)
- CHANGELOG.md (Keep a Changelog)
- Injected README blocks using:
  <!-- NOGIT:BEGIN name --> ... <!-- NOGIT:END name -->
  Required blocks: Status Summary, Command Index, Mommy Quickstart
- reports/ (generated): purpose map JSON + audit markdown summary

QUALITY BAR (definition of “done” for Codex work)
- All tests pass with pytest.
- CI runs verify and fails on drift.
- GitEngine adapter path exists and is test-covered (mock/stub acceptable if engine unavailable).
- Fallback git CLI adapter is integration-tested using temp git repos.
- Outputs are deterministic across machines.

IMPLEMENTATION STYLE
- Prefer clarity over cleverness.
- Refactor ruthlessly for cohesion.
- Every file must have a purpose: executed/imported/tested/referenced/generated/archived.
- No TODOs, no placeholders.

END OF CONTEXT. Use this as the foundation for all No-git implementation work.

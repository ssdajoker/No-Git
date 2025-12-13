# No-git Onboarding (Fresh Machine)

## Prereqs
- Python 3.11+
- Git installed and on `PATH`

## Install
From the repo root:

- Venv (recommended for local dev):
  - `python3 -m venv .venv`
  - `source .venv/bin/activate`
  - `python -m pip install -U pip`
  - `python -m pip install .`

- Pipx (recommended for global CLI use):
  - `python -m pip install --user pipx`
  - `python -m pipx ensurepath`
  - `pipx install .`

## Quickstart (Temp Repo)
1. `mkdir -p /tmp/nogit-demo && cd /tmp/nogit-demo`
2. `git init`
3. Create `nogit_state.yaml`:

```yaml
project: Demo
lineage: main
version: 0.1.0
phase: 3
status: ready
backend:
  type: git
  trunk: main
  repo_path: .
  tag_prefix: v
gates:
  tests_command: pytest -q
  require_green_for_release: true
  require_clean_worktree_for_release: true
derivation:
  timezone: UTC
  ignore_types: [chore]
  section_order: [Added, Changed, Fixed, Removed]
```

4. Run:
   - `nogit --mommy fix`
   - `nogit --mommy verify`
   - `nogit gauntlet --tier 0`

## Mommy Mode: Common Failures
- Missing git:
  - Symptom: “git executable not found”
  - Fix: install git, then rerun `nogit doctor`

- Dirty tree (release):
  - Symptom: “Working tree is not clean”
  - Fix: commit or stash, then rerun `nogit release`

- Drift detected:
  - Symptom: “Drift detected (verify is non-mutating)”
  - Fix: `nogit fix` then `nogit verify`

## One-Command Proof
From the repo root:

- `bash scripts/smoke_install.sh`

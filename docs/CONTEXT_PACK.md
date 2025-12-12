# No-git Context Pack

You are Codex. Do not ask questions. Use this as the product/spec context for “No-git (son of Solo Git).”

## Tagline
“No git in your head. Just intent → test → truth.”

## Core Philosophy
1) Tests are the review.  
2) State is the truth.

## Purpose
No-git is a deterministic automation layer that turns project truth (state + history + tests) into derived artifacts and enforced workflow—so humans stop manually maintaining process documents.

## Vision (done feels like)
- Repo explains itself (status, phase, version, next steps) from the CLI.  
- CHANGELOG and key doc blocks are derived, not edited.  
- CI blocks drift automatically.  
- Releases are impossible unless tests are green.  
- Git may exist underneath, but the user never has to “think in git.”

## What No-git Is
- Repo-level truth engine:
  - Reads canonical state (`nogit_state.yaml`)
  - Reads VCS history (GitEngine preferred; git CLI fallback)
  - Derives artifacts (CHANGELOG.md + injected doc blocks + audit reports)
  - Enforces policy (verify/fix/release + CI)
- CLI that explains and guides (Mommy mode for beginners)

## What No-git Is Not
- Not a replacement for Git’s object database (initially)
- Not an AI coding agent framework
- Not a branching/PR workflow product
- Not a UI app
- Not a plugin ecosystem (Phase 6 scope)
- Not “smart” ML; deterministic by design

## Core Promises
- No drift: docs/changelog match reality or CI fails.  
- No ceremony: user doesn’t write changelog sections/status.  
- No guessing: truth = state + history + tests.  
- No footguns: verify non-mutating; fix explicit; release gated.

## Operating Model
- State: `nogit_state.yaml` (what we believe is true)
- History: commits/tags/diffs (what happened)
- Tests: what is acceptable
- Derived: rebuilt from truth; humans don’t hand-edit
- Enforcement: CI runs verify, refuses drift

## Glossary
- State, Truth, Derived, Drift, Verify, Fix, Release

## Phase Rail
- Phase 1: State + Adapter
- Phase 2: Derivation
- Phase 3: Enforcement
- Phase 4: Polish

## Design Principles
- Deterministic outputs (UTC, stable ordering)
- Safe by default (verify non-mutating)
- Explicit mutation (fix writes)
- Adapter boundary (GitEngine or CLI)
- Minimal deps
- CI-first
- Human-friendly failure (what to do next)
- Idempotency
- Small surface area
- Auditability (reports)

## Mommy Mode UX
- Explain steps, suggest next 3 commands, comforting but concise, never sexual.

## Required CLI Behavior
- guide, doctor, audit, fix, verify, release, help, ci commands, net/prefetch/push helpers

## Required Derived Artifacts
- CHANGELOG.md, injected README blocks (Status Summary, Command Index, Mommy Quickstart), reports (purpose map, audit, cohesion), CI events.

## Quality Bar
- pytest green, CI runs verify, GitEngine adapter path tested, deterministic outputs.

Use this pack as the reference for contributors and automation.

# No-git Playground

This repository is used to exercise the No-git workflow. All work should be done on feature branches using the `codex/<task-slug>` pattern.

<!-- NOGIT:BEGIN Status Summary -->
- Project: No-git Playground
- Version: 0.1.0
- Phase: 3
- Status: in-progress
- Backend: git (trunk=main)
- Last tag: (none)
- Unreleased commits: 3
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

See `nogit_state.yaml` for canonical project metadata.

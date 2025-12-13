# No-git Playground

<!-- NOGIT:BEGIN Status Summary -->
- Project: No-git Playground
- Version: 0.1.0
- Phase: 3
- Status: in-progress
- Backend: git (trunk=main)
- Last tag: (none)
- Unreleased commits: 15
<!-- NOGIT:END Status Summary -->
<!-- NOGIT:BEGIN Command Index -->
- nogit guide: Show phase rail position and next steps
- nogit doctor: Check environment and state validity
- nogit audit: Generate purpose map and audit report
- nogit audit --giga: Run GIGA audit (reports + scorecard)
- nogit fix: Write derived artifacts
- nogit verify: Check drift and run tests without writing
- nogit release: Tag release after verify on clean tree
- nogit gauntlet --tier N: Run gauntlet tiers (0-5)
<!-- NOGIT:END Command Index -->
<!-- NOGIT:BEGIN Mommy Quickstart -->
1. Take a breath—I'll guide you.
2. Run `python -m nogit fix` to regenerate docs/changelog.
3. Run `python -m nogit verify` to be sure everything matches.
4. When green and clean, run `python -m nogit release`.
5. Tests run with: pytest -q
<!-- NOGIT:END Mommy Quickstart -->

# GIGA Audit
- SHA: 9ff24d02ca63aa80009b942961182edd82b81f23
- Version: 0.1.0
- Phase: 3
- Adapter: GitEngineAdapter
- Net mode: offline
- CI mode: off

## Scorecard
- AX1 (Correctness/Contracts): + — State schema + invariants validated; derived outputs match | Fix: Keep state timezone UTC; keep tag_prefix stable
- AX2 (Determinism/Idempotency): + — Derivation stable and fix idempotent | Fix: Keep marker blocks and changelog ordered
- AX3 (Safety/Atomicity/Concurrency): + — Locks + atomic writes proven; verify/fix separated | Fix: Keep mutators behind locks; no force push
- AX4 (Adapter Parity/Harmony): + — Adapter aligned with git CLI | Fix: Keep adapter boundary clean; prefer GitEngine but mirror git CLI behavior
- AX5 (Offline-first / Online-ready): + — Offline path ready (bundle/capsule); remote ops opt-in | Fix: Print bundle guidance when network blocked
- AX6 (Efficiency/Ergonomics/Harmony): + — File map coherent; no duplicate basenames | Fix: Keep code/tests/docs aligned; prune unused helpers

## Fail Fast (top)
- none

## Perf (sampled, quantized)
- derive_p50: ok (<1s)
- verify_p50: heavy (>=1s)
- gauntlet_hint: tier0-1 budget fast; tier3+ heavier

## File Map
- Counts: ci=2, code=19, docs=4, other=8, reports=5, tests=16, tools=5
- Orphans: none
- Duplicates: none

## Next-Phase Prep
- P1: ready
- P2: ready
- P3: ready
- P4: ready

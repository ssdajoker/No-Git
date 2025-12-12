SEAL_ART = r"""
┌───────────────────────────────┐
│ ▓▓ NO-GIT CYBERPUNK VERIFIED ▓│
│ ── intent → test → truth  ✓ ─│
│ ── offline-safe · deterministic│
│ ── bundles/capsules hardened  │
└───────────────────────────────┘
""".strip("\n")


def maybe_print_seal(enabled: bool) -> None:
    if enabled:
        print(SEAL_ART)


__all__ = ["SEAL_ART", "maybe_print_seal"]

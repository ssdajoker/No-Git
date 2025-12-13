from .brand.seal import render_seal, SIGNATURE

# Static fallback for legacy imports
SEAL_ART = render_seal(style="micro", color="ascii", unicode="ascii")


def maybe_print_seal(enabled: bool) -> None:
    if enabled:
        print(SEAL_ART)


__all__ = ["SEAL_ART", "maybe_print_seal", "render_seal", "SIGNATURE"]

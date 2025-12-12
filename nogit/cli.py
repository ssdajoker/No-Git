import argparse
import os
from pathlib import Path
from typing import Optional

from . import enforce
from .state import State, StateValidationError
from .guidance import format_guidance


DEFAULT_STATE_CONTENT = """project: No-git Sample
lineage: main
version: 0.1.0
phase: 2
status: in-progress
backend:
  type: git
  trunk: main
gates:
  tests_command: pytest -q
  require_green_for_release: true
"""


def mommy_enabled(args: argparse.Namespace) -> bool:
    return bool(getattr(args, "mommy", False) or os.environ.get("NOGIT_MOMMY"))


def load_state(path: Path, allow_init: bool = False) -> State:
    if not path.exists():
        if allow_init:
            path.write_text(DEFAULT_STATE_CONTENT, encoding="utf-8")
        else:
            raise StateValidationError(f"State file not found: {path}")
    state = State.load(path)
    repo_path = state.backend.repo_path
    if repo_path is None:
        state.backend.repo_path = str(path.parent)
    else:
        repo_path_path = Path(repo_path)
        if not repo_path_path.is_absolute():
            state.backend.repo_path = str((path.parent / repo_path_path).resolve())
    return state


def command_fix(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state), allow_init=True)
    result = enforce.fix(state)
    if mommy_enabled(args):
        print(format_guidance(state, "fix", drift=result.drift_paths))
    if result.drift_paths:
        print("Updated derived files:")
        for path in result.drift_paths:
            print(f"- {path}")
    return 0


def command_verify(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    try:
        result = enforce.verify(state)
    except SystemExit as exc:  # tests/coverage failure bubble up here
        code = int(exc.code) if isinstance(exc.code, int) else 1
        message = str(exc) if str(exc) else "Verify failed."
        print(message)
        if "coverage" in message.lower():
            print("Generate coverage.xml (e.g., run tests with coverage) to satisfy coverage requirements.")
            if mommy_enabled(args):
                print(format_guidance(state, "verify", coverage_failed=True))
        else:
            print("Tests failed during verify. Run your tests locally, fix failures, then retry `python -m nogit verify`.")
            if mommy_enabled(args):
                print(format_guidance(state, "verify", tests_failed=True))
        return code
    if result.drift_paths:
        print("Drift detected (verify is non-mutating). Run `python -m nogit fix` to regenerate:")
        for path in result.drift_paths:
            print(f"- {path}")
        if mommy_enabled(args):
            print(format_guidance(state, "verify", drift=result.drift_paths))
        else:
            print("Next: python -m nogit fix && python -m nogit verify")
        return 1
    if mommy_enabled(args):
        print(format_guidance(state, "verify", drift=result.drift_paths))
    print("Verified: derived outputs match and tests passed.")
    return 0


def command_release(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    try:
        enforce.release(state)
    except SystemExit as exc:
        msg = str(exc)
        if msg:
            print(msg)
        if mommy_enabled(args):
            print(format_guidance(state, "release"))
        else:
            print("Next: ensure clean tree (`git status`), run `python -m nogit fix`, then `python -m nogit verify`.")
        return int(exc.code) if isinstance(exc.code, int) else 1
    if mommy_enabled(args):
        print(format_guidance(state, "release"))
    print(f"Tagged release v{state.version}")
    return 0


def command_doctor(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    findings = enforce.doctor(state)
    print("Doctor report:")
    for line in findings:
        print(f"- {line}")
    if mommy_enabled(args):
        print(format_guidance(state, "doctor"))
    return 0


def command_audit(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    reports = enforce.audit(state)
    print("Generated audit reports:")
    for path in sorted(reports.keys(), key=lambda p: str(p)):
        print(f"- {path}")
    if mommy_enabled(args):
        print(format_guidance(state, "audit", drift=reports.keys()))
    return 0


def command_guide(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state), allow_init=True)
    outputs = enforce.derive_outputs(state)
    drift = enforce.detect_drift(outputs)
    status = "drift detected" if drift else "in sync"
    print("No-git Phase Rail: Phase 1 (state), Phase 2 (derivation), Phase 3 (enforcement)")
    print(f"You are in phase {state.phase} with status '{state.status}' - outputs are {status}.")
    if drift:
        print("Files needing attention:")
        for path in drift:
            print(f"- {path}")
    suggestions = ["python -m nogit fix", "python -m nogit verify", "python -m nogit release"]
    print("Suggested next commands:")
    for cmd in suggestions:
        print(f"- {cmd}")
    if mommy_enabled(args):
        print(format_guidance(state, "guide", drift=drift))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nogit", description="No-git CLI")
    parser.add_argument("--state", default="nogit_state.yaml", help="Path to state file")
    parser.add_argument("--mommy", action="store_true", help="Enable mommy mode guidance")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("fix", help="Apply derived outputs to disk")
    sub.add_parser("verify", help="Validate derived outputs and run tests")
    sub.add_parser("release", help="Verify and tag a release")
    sub.add_parser("doctor", help="Check environment and setup")
    sub.add_parser("audit", help="Generate purpose map and audit report")
    sub.add_parser("guide", help="Friendly guidance on status and next steps")
    return parser


def main(argv: Optional[list] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    command = args.command
    if command == "fix":
        return command_fix(args)
    if command == "verify":
        return command_verify(args)
    if command == "release":
        return command_release(args)
    if command == "doctor":
        return command_doctor(args)
    if command == "audit":
        return command_audit(args)
    if command == "guide":
        return command_guide(args)
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

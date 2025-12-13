import argparse
import os
import json
import hashlib
import subprocess
import tempfile
import sys
from pathlib import Path
from typing import Optional

from . import enforce
from .state import State, StateValidationError
from .guidance import format_guidance
from .ci import emit_event, ingest_event, load_latest_event
from .lock import file_lock
from .policy import decide
from .brand.seal import render_seal, frames_seal, play_animation, SIGNATURE
from .giga import run_giga_audit
from .gauntlet import run_gauntlet
from .gam import run_gam_ship_audit
from .vcs.git_cli import get_adapter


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


def load_cache(cache_path: Path = Path(".nogit_cache.json")) -> Optional[dict]:
    if cache_path.exists():
        try:
            return json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def _bundle_name(state: State, sha: str) -> str:
    template = state.transport.name_template
    return template.format(project=state.project, version=state.version, sha=sha)


def _bundle_can_create(state: State) -> bool:
    adapter_root = Path(get_adapter(state.backend.repo_path).root_path)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=adapter_root, check=True, capture_output=True, text=True
    ).stdout.strip()
    name = _bundle_name(state, sha)
    refs = state.transport.bundle_refs.split() if state.transport.bundle_refs else ["--all"]
    if state.transport.include_tags and "--tags" not in refs:
        refs.append("--tags")
    tmp = Path(tempfile.gettempdir()) / f"{name}.bundle"
    try:
        result = subprocess.run(["git", "bundle", "create", str(tmp), *refs], cwd=adapter_root)
        return result.returncode == 0
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except Exception:
                pass


def command_fix(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state), allow_init=True)
    lock_path = Path(".nogit.lock")
    try:
        with file_lock(lock_path):
            result = enforce.fix(state)
    except TimeoutError as exc:
        print(str(exc))
        if mommy_enabled(args):
            print("Take a breath—another command is writing. Wait and retry `nogit fix` soon.")
        return 1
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
    if getattr(args, "seal", False) or os.environ.get("NOGIT_SEAL") == "1":
        print(render_seal(style=os.environ.get("NOGIT_STYLE", "slash_cleanroom")))
    return 0


def command_release(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    try:
        with file_lock(Path(".nogit.lock")):
            enforce.release(state)
            # policy: require capsule when transport mode not online
            if state.transport.mode != "online" and state.transport.require_capsule_for_release:
                print("Transport policy: creating release capsule (bundle).")
                command_handoff_bundle(args)
    except SystemExit as exc:
        msg = str(exc)
        if msg:
            print(msg)
        dirty = "not clean" in msg.lower() or "dirty" in msg.lower()
        if mommy_enabled(args):
            print(format_guidance(state, "release", dirty=dirty))
        else:
            print("Next: ensure clean tree (`git status`), run `python -m nogit fix`, then `python -m nogit verify`.")
        return int(exc.code) if isinstance(exc.code, int) else 1
    if getattr(args, "seal", False) or os.environ.get("NOGIT_SEAL") == "1":
        print(render_seal(style=os.environ.get("NOGIT_STYLE", "slash_cleanroom")))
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
    if getattr(args, "gam_ship", False):
        out, code = run_gam_ship_audit(state, run=getattr(args, "run", False), strict=getattr(args, "strict", False))
        print("Generated GAM ship audit reports:")
        for name, path in sorted(out.items()):
            print(f"- {name}: {path}")
        return code
    reports = enforce.audit(state)
    print("Generated audit reports:")
    for path in sorted(reports.keys(), key=lambda p: str(p)):
        print(f"- {path}")
    if getattr(args, "giga", False):
        giga_reports = run_giga_audit(state, strict=getattr(args, "strict", False), apply_fixes=getattr(args, "fix", False))
        print("Generated GIGA audit reports:")
        for path in sorted(giga_reports.values(), key=lambda p: str(p)):
            print(f"- {path}")
        if getattr(args, "json", False):
            data = json.loads(giga_reports["json"].read_text(encoding="utf-8"))
            print(json.dumps(data, indent=2))
        if mommy_enabled(args):
            print(format_guidance(state, "audit", drift=list(giga_reports.values())))
        return 0
    if getattr(args, "mega", False):
        mega = Path("reports/MEGA_AUDIT.md")
        adapter_root = Path(get_adapter(state.backend.repo_path).root_path)
        sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=adapter_root, check=True, capture_output=True, text=True
        ).stdout.strip()
        bundle_ready = _bundle_can_create(state)
        template_ok = ("{version}" in state.transport.name_template) and ("{sha}" in state.transport.name_template)
        outputs = enforce.derive_outputs(state)
        drift = enforce.detect_drift(outputs)
        clean = get_adapter(state.backend.repo_path).is_clean()
        base = mega.read_text(encoding="utf-8")
        for marker in ("## Computed Status", "## Bundle Readiness"):
            if marker in base:
                base = base.split(marker)[0].rstrip()
        dynamic_sections = [
            "## Computed Status",
            f"- Phase: {state.phase}",
            f"- Status: {state.status}",
            f"- Drift: {'yes' if drift else 'no'}",
            f"- Clean tree: {'yes' if clean else 'no'}",
            f"- Current SHA: {sha}",
            "",
            "## Bundle Readiness",
            f"- Bundle creatable now: {'yes' if bundle_ready else 'no'}",
            f"- Name template includes version+sha: {'yes' if template_ok else 'no'}",
            f"- Required refs: {state.transport.required_refs}",
            f"- Transport mode: {state.transport.mode}",
        ]
        mega.write_text((base.rstrip() + "\n\n" + "\n".join(dynamic_sections).strip() + "\n"), encoding="utf-8")
        print(f"Mega audit regenerated at {mega}")
    if mommy_enabled(args):
        print(format_guidance(state, "audit", drift=reports.keys()))
    return 0


def command_help(args: argparse.Namespace) -> int:
    base = Path(".")
    docs = {
        "context": base / "docs" / "CONTEXT_PACK.md",
        "README": base / "README.md",
        "CI schema": base / "docs" / "ci_event.schema.json",
    }
    print("Local No-git help files:")
    for name, path in docs.items():
        print(f"- {name}: {path}")
    print("\nOffline publishing:\n- Use `python -m nogit handoff bundle` (alias ngb) to create a bundle when blocked.\n- Capsule build: `python -m nogit capsule build` writes bundle + state snapshot.\n")
    if getattr(args, "seal", False):
        maybe_print_seal(True)
    if args.subcommand == "open":
        for path in docs.values():
            if path.exists():
                try:
                    subprocess.run(["xdg-open", str(path)], check=False)
                except Exception:
                    try:
                        subprocess.run(["open", str(path)], check=False)
                    except Exception:
                        pass
    return 0


def command_guide(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state), allow_init=True)
    cache = load_cache()
    if cache:
        status = "drift detected" if cache.get("drift_guess") else "in sync"
        print("No-git Phase Rail: Phase 1 (state), Phase 2 (derivation), Phase 3 (enforcement)")
        print(f"You are in phase {state.phase} with version {cache.get('version', state.version)} - outputs are {status}.")
        suggestions = ["python -m nogit fix", "python -m nogit verify", "python -m nogit release"]
        print("Suggested next commands:")
        for cmd in suggestions:
            print(f"- {cmd}")
        if mommy_enabled(args):
            print(format_guidance(state, "guide", drift=[Path("DRIFT")] if cache.get("drift_guess") else []))
        return 0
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


def command_decide(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    cache = load_cache() or {}
    net_ok = bool(cache.get("net_ok", False))
    decision = decide(state, goal=getattr(args, "goal", "ship"), net_ok=net_ok)
    for line in decision.as_lines():
        print(line)
    return 0


def command_gauntlet(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    tier = int(getattr(args, "tier", 0))
    result = run_gauntlet(state, tier)
    if getattr(args, "json", False):
        data = json.loads(result["json"].read_text(encoding="utf-8"))
        print(json.dumps(data, indent=2))
    else:
        print(f"Gauntlet tier {tier}: {'pass' if result['success'] else 'fail'}")
        print(f"Report: {result['markdown']}")
    if (getattr(args, "seal", False) or os.environ.get("NOGIT_SEAL") == "1") and result["success"]:
        print(render_seal(style=os.environ.get("NOGIT_STYLE", "slash_cleanroom")))
    return 0 if result["success"] else 1


def command_net(args: argparse.Namespace) -> int:
    remote = None
    try:
        remote = subprocess.run(["git", "config", "--get", "remote.origin.url"], check=True, capture_output=True, text=True).stdout.strip()
    except Exception:
        pass
    try:
        proc = subprocess.run(["git", "ls-remote", "--heads", remote or "origin"], timeout=5, capture_output=True, text=True)
        if proc.returncode == 0:
            print("Network OK")
            cache = load_cache() or {}
            cache["net_ok"] = True
            Path(".nogit_cache.json").write_text(json.dumps(cache, indent=2), encoding="utf-8")
            return 0
    except Exception:
        pass
    print("Network unreachable or remote unavailable. Offline mode.")
    cache = load_cache() or {}
    cache["net_ok"] = False
    Path(".nogit_cache.json").write_text(json.dumps(cache, indent=2), encoding="utf-8")
    return 1


def command_prefetch(args: argparse.Namespace) -> int:
    net = command_net(args)
    if net != 0:
        print("Offline; skipping fetch. Next: connect to network or use git bundle.")
        return 1
    proc = subprocess.run(["git", "fetch", "--tags", "--prune"])
    if proc.returncode != 0:
        return proc.returncode
    print("Fetched remote refs.")
    return 0


def command_push(args: argparse.Namespace) -> int:
    # verify first
    verify_code = command_verify(args)
    if verify_code != 0:
        return verify_code
    state = load_state(Path(args.state))
    if state.transport.mode == "offline" and not state.transport.allow_remote_ops:
        print("Transport policy: push disallowed in offline mode. Use `nogit handoff bundle` instead.")
        return 1
    net = command_net(args)
    if net != 0:
        print("Network blocked. Create a bundle with `git bundle create nogit.bundle --all` and transfer manually.")
        return 1
    proc = subprocess.run(["git", "push"])
    return proc.returncode


def _bundle_name(state: State, sha: str) -> str:
    template = state.transport.name_template
    return template.format(project=state.project, version=state.version, sha=sha)


def command_handoff_bundle(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    # ensure derived outputs committed before bundling
    drift_check = enforce.verify(state)
    if drift_check.drift_paths:
        enforce.fix(state)
    adapter_root = Path(get_adapter(state.backend.repo_path).root_path)
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=adapter_root, check=True, capture_output=True, text=True).stdout.strip()
    name = _bundle_name(state, sha)
    out_dir = adapter_root / state.transport.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle_path = out_dir / f"{name}.bundle"
    refs = state.transport.bundle_refs.split() if state.transport.bundle_refs else ["--all"]
    cmd = ["git", "bundle", "create", str(bundle_path), *refs]
    if state.transport.include_tags and "--tags" not in refs:
        cmd.append("--tags")
    result = subprocess.run(cmd, cwd=adapter_root)
    if result.returncode != 0:
        return result.returncode
    handoff = out_dir / "handoff.md"
    if state.transport.handoff_instructions:
        handoff.write_text(
            f"# No-git Handoff\n\nBundle: {bundle_path}\nNext:\n- Transfer the bundle to the target machine.\n- On target: `git clone {bundle_path} -b {state.backend.trunk} <dir>` or `git pull {bundle_path} {state.backend.trunk}`.\n",
            encoding="utf-8",
        )
    print(f"Bundle created at {bundle_path}")
    return 0


def command_handoff_mbox(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    adapter_root = Path(get_adapter(state.backend.repo_path).root_path)
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=adapter_root, check=True, capture_output=True, text=True).stdout.strip()
    name = _bundle_name(state, sha)
    out_dir = adapter_root / state.transport.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    mbox_path = out_dir / f"{name}.mbox"
    with mbox_path.open("w", encoding="utf-8") as fh:
        subprocess.run(["git", "format-patch", "--stdout", state.backend.trunk], cwd=adapter_root, check=True, stdout=fh)
    handoff = out_dir / "handoff.md"
    if state.transport.handoff_instructions:
        handoff.write_text(
            f"# No-git Handoff (mbox)\n\nMbox: {mbox_path}\nNext:\n- Apply with `git am {mbox_path}` on target.\n",
            encoding="utf-8",
        )
    print(f"Mbox created at {mbox_path}")
    return 0


def command_cov(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    # run tests command
    result = subprocess.run(state.gates.tests_command.split(), cwd=Path("."))
    cov_file = Path("coverage.xml")
    if cov_file.exists():
        print("coverage.xml generated.")
    else:
        print("coverage.xml not found. Generate coverage report compatible with verify.")
    return result.returncode


def command_ci(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    base = Path(args.state).parent
    out_dir = base / "reports/ci"
    if args.ci_command == "emit":
        out = Path(args.out)
        run_id = os.environ.get("CI_RUN_ID") or os.environ.get("GITHUB_RUN_ID")
        emit_event(state, out, run_id=run_id)
        print(f"CI event written to {out}")
        return 0
    if args.ci_command == "ingest":
        data = ingest_event(Path(args.path), out_dir / "history")
        print(f"Ingested CI event for {data['sha']}")
        return 0
    if args.ci_command == "status":
        latest = load_latest_event(out_dir / "history")
        if not latest:
            print("No CI events recorded.")
            return 1
        print(f"Last CI: sha={latest['sha']} result={latest['test_result']} drift={latest['drift']}")
        return 0
    return 1


def command_capsule(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    adapter_root = Path(get_adapter(state.backend.repo_path).root_path)
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=adapter_root, check=True, capture_output=True, text=True).stdout.strip()
    name = _bundle_name(state, sha)
    capsules_root = adapter_root / "dist" / "capsules"
    out_dir = capsules_root / name
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.capsule_command == "build":
        try:
            with file_lock(Path(".nogit.lock")):
                result = enforce.verify(state)
                if result.drift_paths:
                    enforce.fix(state)
                    result = enforce.verify(state)
                    if result.drift_paths:
                        print("Unable to build capsule: drift persists.")
                        return 1
                # build bundle
                bundle_path = out_dir / "repo.bundle"
                refs = state.transport.bundle_refs.split() if state.transport.bundle_refs else ["--all"]
                cmd = ["git", "bundle", "create", str(bundle_path), *refs]
                if state.transport.include_tags and "--tags" not in refs:
                    cmd.append("--tags")
                result_bundle = subprocess.run(cmd, cwd=adapter_root)
        except TimeoutError as exc:
            print(str(exc))
            return 1
        if result_bundle.returncode != 0:
            return result_bundle.returncode
        snapshot = {
            "state": state.summary_dict(),
            "sha": sha,
        }
        snapshot["state_hash"] = hashlib.sha256(json.dumps(snapshot["state"], sort_keys=True).encode("utf-8")).hexdigest()
        snap_path = out_dir / "nogit_state_snapshot.json"
        snap_path.write_text(json.dumps(snapshot, indent=2, sort_keys=True), encoding="utf-8")
        # copy reports
        reports_dir = adapter_root / "reports"
        if reports_dir.exists():
            for p in reports_dir.rglob("*"):
                if p.is_file():
                    target = out_dir / "reports" / p.relative_to(reports_dir)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Capsule built at {out_dir}")
        if (getattr(args, "seal", False) or os.environ.get("NOGIT_SEAL") == "1"):
            print(render_seal(style=os.environ.get("NOGIT_STYLE", "slash_cleanroom")))
        return 0
    if args.capsule_command == "verify":
        target_dir = Path(getattr(args, "path", out_dir))
        snap_path = target_dir / "nogit_state_snapshot.json"
        bundle_path = target_dir / "repo.bundle"
        ok = True
        if not bundle_path.exists():
            print(f"Missing bundle: {bundle_path}")
            ok = False
        if not snap_path.exists():
            print(f"Missing state snapshot: {snap_path}")
            ok = False
        else:
            try:
                snap = json.loads(snap_path.read_text(encoding="utf-8"))
                state_hash = hashlib.sha256(json.dumps(state.summary_dict(), sort_keys=True).encode("utf-8")).hexdigest()
                if snap.get("state_hash") != state_hash:
                    print("State hash mismatch in capsule snapshot.")
                    ok = False
            except Exception as exc:
                print(f"Unable to read capsule snapshot: {exc}")
                ok = False
        if ok:
            import tempfile

            tempdir = Path(tempfile.mkdtemp(prefix="nogit-capsule-verify-"))
            subprocess.run(["git", "clone", str(bundle_path), str(tempdir)], check=True)
            code = main(["--state", str(tempdir / "nogit_state.yaml"), "verify"])
            ok = ok and (code == 0)
        if ok and (getattr(args, "seal", False) or os.environ.get("NOGIT_SEAL") == "1"):
            print(render_seal(style=os.environ.get("NOGIT_STYLE", "slash_cleanroom")))
        return 0 if ok else 1
    return 1


def command_endrun(args: argparse.Namespace) -> int:
    state = load_state(Path(args.state))
    reports_dir = Path("reports")
    reports_dir.mkdir(parents=True, exist_ok=True)
    # audit + verify (non-mutating)
    audit_reports = enforce.audit(state)
    try:
        verify_result = enforce.verify(state)
    except SystemExit as exc:
        print("Endrun failed: verify did not pass.")
        return int(exc.code) if isinstance(exc.code, int) else 1
    if verify_result.drift_paths:
        print("Endrun failed: drift detected.")
        return 1
    ci_out = reports_dir / "ci" / "nogit_ci_event.json"
    emit_event(state, ci_out, run_id=os.environ.get("CI_RUN_ID"))
    endrun_report = reports_dir / "endrun_phase1.md"
    endrun_lines = [
        "# Endrun Phase 1",
        "- State validated",
        f"- Drift: {'yes' if verify_result.drift_paths else 'no'}",
        "- CI event emitted",
    ]
    endrun_report.write_text("\n".join(endrun_lines), encoding="utf-8")
    # preaudit
    preaudit_lines = ["# Pre-audit Phase 2"]
    issues = []
    if not Path("docs/ci_event.schema.json").exists():
        issues.append("Missing ci_event.schema.json")
    if not Path("tools/nogit-shell.sh").exists():
        issues.append("Missing shell helper")
    if not Path("tools/nogit-helper.py").exists():
        issues.append("Missing cache helper")
    if not state.derivation.section_order:
        issues.append("Derivation rules incomplete")
    if not _bundle_can_create(state):
        issues.append("Bundle cannot be created with current settings")
    if "{version}" not in state.transport.name_template or "{sha}" not in state.transport.name_template:
        issues.append("Bundle name template missing {version} or {sha}")
    if issues:
        preaudit_lines.append("Warnings:")
        preaudit_lines.extend(f"- {i}" for i in issues)
    else:
        preaudit_lines.append("Ready for Phase 2")
    preaudit_report = reports_dir / "preaudit_phase2.md"
    preaudit_report.write_text("\n".join(preaudit_lines), encoding="utf-8")
    return 1 if issues else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nogit", description="No-git CLI")
    parser.add_argument("--state", default="nogit_state.yaml", help="Path to state file")
    parser.add_argument("--mommy", action="store_true", help="Enable mommy mode guidance")
    parser.add_argument("--version", "-V", action="store_true", help="Print version and exit")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("fix", help="Apply derived outputs to disk")
    sub.add_parser("verify", help="Validate derived outputs and run tests")
    sub.add_parser("release", help="Verify and tag a release")
    sub.add_parser("doctor", help="Check environment and setup")
    audit_parser = sub.add_parser("audit", help="Generate purpose map and audit report")
    audit_parser.add_argument("--mega", action="store_true", help="Generate Mega Audit report")
    audit_parser.add_argument("--giga", action="store_true", help="Generate GIGA audit + scorecard")
    audit_parser.add_argument("--gam-ship", dest="gam_ship", action="store_true", help="Generate GAM v1 ship audit + proofs")
    audit_parser.add_argument("--run", action="store_true", help="Run proof steps (may use network) for GAM ship audit")
    audit_parser.add_argument("--fix", action="store_true", help="Apply safe fixes during GIGA audit")
    audit_parser.add_argument("--strict", action="store_true", help="Run strict checks (tests/idempotency)")
    audit_parser.add_argument("--json", action="store_true", help="Print GIGA audit JSON to stdout")
    sub.add_parser("guide", help="Friendly guidance on status and next steps")
    help_parser = sub.add_parser("help", help="Show local docs/help")
    help_sub = help_parser.add_subparsers(dest="subcommand")
    help_sub.add_parser("open", help="Open local docs")
    sub.add_parser("net", help="Check network reachability")
    sub.add_parser("prefetch", help="Fetch refs safely when online")
    sub.add_parser("push", help="Verify then git push with guidance")
    sub.add_parser("cov", help="Run tests and ensure coverage.xml exists")
    sub.add_parser("endrun", help="Run endrun + preaudit reports")

    ci_parser = sub.add_parser("ci", help="CI event utilities")
    ci_sub = ci_parser.add_subparsers(dest="ci_command", required=True)
    emit = ci_sub.add_parser("emit", help="Emit CI event to file")
    emit.add_argument("--out", required=True, help="Output path for CI event")
    ci_sub.add_parser("status", help="Show latest CI event")
    ingest = ci_sub.add_parser("ingest", help="Ingest CI event file")
    ingest.add_argument("path", help="Path to CI event json")

    handoff = sub.add_parser("handoff", help="Offline transport helpers")
    handoff_sub = handoff.add_subparsers(dest="handoff_command", required=True)
    handoff_sub.add_parser("bundle", help="Create git bundle handoff")
    handoff_sub.add_parser("mbox", help="Create mbox handoff")

    capsule = sub.add_parser("capsule", help="Capsule helpers")
    capsule_sub = capsule.add_subparsers(dest="capsule_command", required=True)
    cap_build = capsule_sub.add_parser("build", help="Build capsule (bundle + state snapshot)")
    cap_build.add_argument("--seal", action="store_true", help="Print seal on success")
    cap_verify = capsule_sub.add_parser("verify", help="Verify capsule files exist and state matches")
    cap_verify.add_argument("--path", help="Path to capsule directory", default=None)
    cap_verify.add_argument("--seal", action="store_true", help="Print seal on success")

    decide_parser = sub.add_parser("decide", help="Policy-based decision helper")
    decide_parser.add_argument("--goal", default="ship", help="Goal (e.g., ship, verify)")

    gauntlet = sub.add_parser("gauntlet", help="Run gauntlet tiers")
    gauntlet.add_argument("--tier", type=int, default=0, help="Tier level (0-5)")
    gauntlet.add_argument("--seal", action="store_true", help="Print seal on success")
    gauntlet.add_argument("--json", action="store_true", help="Reserved for JSON output (writes reports instead).")

    seal_cmd = sub.add_parser("seal", help="Print No-git seal")
    seal_cmd.add_argument(
        "--style",
        choices=["slash_cleanroom", "loop_mzi", "air_vector", "rune_monoline", "crest_sparks", "micro"],
        default="slash_cleanroom",
    )
    seal_cmd.add_argument("--animate", action="store_true")
    seal_cmd.add_argument("--no-color", action="store_true")
    seal_cmd.add_argument("--ascii", action="store_true", help="Force ASCII fallback")
    seal_cmd.add_argument("--unicode", action="store_true", help="Force Unicode glyphs")
    seal_cmd.add_argument("--width", type=int, default=80)
    return parser


def _extract_state_path(argv: list[str]) -> Path:
    if "--state" not in argv:
        return Path("nogit_state.yaml")
    idx = argv.index("--state")
    if idx + 1 >= len(argv):
        return Path("nogit_state.yaml")
    return Path(argv[idx + 1])


def main(argv: Optional[list] = None) -> int:
    if argv is None:
        argv = sys.argv[1:]

    if "--version" in argv or "-V" in argv:
        from .version import tool_version

        tool = tool_version()
        state_version = None
        state_path = _extract_state_path(argv)
        try:
            state_version = State.load(state_path).version
        except Exception:
            state_version = None
        if state_version and state_version != tool:
            print(f"nogit {tool} (state {state_version})")
        else:
            print(f"nogit {tool}")
        return 0

    parser = build_parser()
    args = parser.parse_args(argv)
    command = args.command
    try:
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
        if command == "help":
            return command_help(args)
        if command == "net":
            return command_net(args)
        if command == "prefetch":
            return command_prefetch(args)
        if command == "push":
            return command_push(args)
        if command == "cov":
            return command_cov(args)
        if command == "ci":
            return command_ci(args)
        if command == "handoff":
            if args.handoff_command == "bundle":
                return command_handoff_bundle(args)
            if args.handoff_command == "mbox":
                return command_handoff_mbox(args)
        if command == "capsule":
            return command_capsule(args)
        if command == "decide":
            return command_decide(args)
        if command == "gauntlet":
            return command_gauntlet(args)
        if command == "endrun":
            return command_endrun(args)
        if command == "seal":
            style = getattr(args, "style", "slash_cleanroom")
            use_color = not getattr(args, "no_color", False)
            unicode_mode = "ascii" if getattr(args, "ascii", False) else (
                "unicode" if getattr(args, "unicode", False) else "auto"
            )
            seal_text = render_seal(
                style=style,
                color="color" if use_color else "ascii",
                width=getattr(args, "width", 80),
                unicode=unicode_mode,
            )
            if getattr(args, "animate", False):
                frames = frames_seal(style=style, unicode=unicode_mode)
                play_animation(frames)
            else:
                print(seal_text)
            return 0
        parser.print_help()
        return 1
    except FileNotFoundError as exc:
        if getattr(exc, "filename", None) == "git":
            print("git executable not found. Install git and ensure it's on your PATH.")
            if mommy_enabled(args):
                print("Take a breath—git is missing. Install it, then rerun `nogit doctor`.")
            return 127
        raise


if __name__ == "__main__":
    raise SystemExit(main())

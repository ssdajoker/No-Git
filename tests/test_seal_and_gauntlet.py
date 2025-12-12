from pathlib import Path

from nogit import cli
from nogit.seal import SEAL_ART


def test_seal_prints_on_success(tmp_path: Path, capsys):
    state_path = tmp_path / "nogit_state.yaml"
    state_path.write_text(
        """project: Demo\nlineage: main\nversion: 0.1.0\nphase: 1\nstatus: dev\nbackend:\n  type: git\n  trunk: main\n  repo_path: .\ngates:\n  tests_command: python3 -c \"print('ok')\"\n  require_green_for_release: true\n  require_clean_worktree_for_release: true\nderivation:\n  timezone: UTC\n  ignore_types: [chore]\n  section_order: [Added, Changed, Fixed, Removed]\n""",
        encoding="utf-8",
    )
    (tmp_path / ".git").mkdir()
    code = cli.main(["--state", str(state_path), "gauntlet", "--tier", "0", "--seal"])
    out = capsys.readouterr().out
    assert SEAL_ART.splitlines()[0] in out
    assert code == 0

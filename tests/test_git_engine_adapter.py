import sys
import types
from datetime import datetime, timezone

from nogit.vcs.git_cli import get_adapter


class DummyCommit:
    def __init__(self):
        self.sha = "abc123"
        self.message = "feat: demo"
        self.timestamp = datetime(2021, 1, 1, tzinfo=timezone.utc)


class DummyEngine:
    def __init__(self, root=None):
        self.root = root or "."

    def current_branch(self):
        return "main"

    def is_clean(self):
        return True

    def list_tags(self):
        return ["v0.1.0"]

    def get_history(self, limit=None, since_ref=None, until_ref=None):
        return [DummyCommit()]

    def get_file_content(self, path, ref=None):
        return "content"

    def write_tag(self, name, ref="HEAD"):
        self.written = name

    def diff(self, ref_a, ref_b):
        return "diff"


def test_get_adapter_prefers_git_engine(monkeypatch, tmp_path):
    dummy_module = types.ModuleType("git_engine")
    dummy_module.GitEngine = DummyEngine
    monkeypatch.setitem(sys.modules, "git_engine", dummy_module)

    adapter = get_adapter(str(tmp_path))
    assert adapter.current_branch() == "main"
    assert adapter.get_tags() == ["v0.1.0"]
    history = adapter.get_history()
    assert history and history[0].sha == "abc123"
    assert adapter.get_file("README.md") == "content"
    adapter.write_tag("v1.0.0")
    assert adapter.diff("HEAD", "HEAD") == "diff"

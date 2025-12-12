import types
import sys
from pathlib import Path

from nogit.vcs.git_cli import get_adapter


class DummyEngine:
    def __init__(self, root=None):
        self.root = str(Path(root or ".").resolve())
    def current_branch(self):
        return "dummy"
    def is_clean(self):
        return True
    def list_tags(self):
        return ["v0.0.1"]
    def get_history(self, limit=None, since_ref=None, until_ref=None):
        return []
    def get_file_content(self, path, ref=None):
        return ""
    def write_tag(self, name, ref="HEAD"):
        self.written = (name, ref)
    def diff(self, ref_a, ref_b):
        return ""


def test_get_adapter_prefers_git_engine(monkeypatch, tmp_path):
    # Inject dummy git_engine module
    dummy_module = types.SimpleNamespace(GitEngine=DummyEngine)
    sys.modules["git_engine"] = dummy_module
    try:
        adapter = get_adapter(str(tmp_path))
        assert adapter.current_branch() == "dummy"
        adapter.write_tag("v1.0.0")
    finally:
        sys.modules.pop("git_engine", None)

import os

from nogit.brand import seal


def test_seal_static_contains_signature():
    out = seal.render_seal()
    assert "NO-GIT :: VERIFIED" in out


def test_seal_no_color_mode_strips_ansi(monkeypatch):
    monkeypatch.setenv("NOGIT_NO_ANSI", "1")
    out = seal.render_seal(color="ascii")
    assert "\x1b[" not in out


def test_frames_count_and_stability():
    frames = seal.frames_seal(style="slash", fps=10, duration=1.0)
    assert len(frames) == 10
    assert all(isinstance(f, str) for f in frames)


def test_animation_skips_in_ci(monkeypatch, capsys):
    monkeypatch.setenv("CI", "true")
    frames = ["frame1", "frame2"]
    class Buf:
        def __init__(self):
            self.data = ""
        def write(self, s):
            self.data += s
        def flush(self):
            pass
        def isatty(self):
            return False
    buf = Buf()
    seal.play_animation(frames, stream=buf)
    assert "frame2" in buf.data
    assert "\x1b[?25l" not in buf.data


def test_windows_enable_ansi_best_effort_is_safe(monkeypatch):
    monkeypatch.setenv("OS_OVERRIDE", "posix")
    orig = os.name
    try:
        # Force path through non-windows branch
        seal.enable_windows_ansi_best_effort()
    finally:
        os.name = orig

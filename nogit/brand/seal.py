import os
import sys
import time
from typing import List


ION_BLUE = (0, 195, 255)
HAZE_SILVER = (221, 225, 230)
PHOTON_VIOLET = (201, 148, 255)
PLASMA_PINK = (255, 122, 219)
LASER_GOLD = (255, 239, 136)

SIGNATURE = "NO-GIT :: VERIFIED"


def supports_ansi() -> bool:
    if os.environ.get("NOGIT_NO_ANSI") == "1":
        return False
    return sys.stdout.isatty()


def supports_truecolor() -> bool:
    override = os.environ.get("NOGIT_TRUECOLOR")
    if override is not None:
        return override == "1"
    colorterm = os.environ.get("COLORTERM", "")
    term = os.environ.get("TERM", "")
    return "truecolor" in colorterm.lower() or "24bit" in colorterm.lower() or "direct" in term.lower()


def enable_windows_ansi_best_effort() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


def _rgb(r, g, b) -> str:
    return f"\x1b[38;2;{r};{g};{b}m"


def _reset() -> str:
    return "\x1b[0m"


def _maybe_color(text: str, rgb) -> str:
    if not supports_ansi():
        return text
    if supports_truecolor():
        return f"{_rgb(*rgb)}{text}{_reset()}"
    return text


def _frame_slash(color: bool, width: int) -> str:
    blade = _maybe_color("╲", ION_BLUE) if color else "\\"
    fringe = _maybe_color("/", PHOTON_VIOLET) if color else "/"
    lines = [
        f"   {fringe}    {_maybe_color('~~~', HAZE_SILVER)}",
        f"    {blade}{_maybe_color('===>', ION_BLUE) if color else '===>'}",
        f"     {_maybe_color('·', LASER_GOLD) if color else '*'}   {SIGNATURE}",
    ]
    return "\n".join(line[:width] for line in lines)


def _frame_loop(color: bool, width: int) -> str:
    loop = _maybe_color("◌", PLASMA_PINK) if color else "o"
    crest = _maybe_color("◎", ION_BLUE) if color else "O"
    lines = [
        f"   {loop}{_maybe_color('~', HAZE_SILVER)}{loop}{_maybe_color('~', HAZE_SILVER)}{loop}",
        f"    {crest}   {SIGNATURE}",
    ]
    return "\n".join(line[:width] for line in lines)


def _frame_crest(color: bool, width: int) -> str:
    spark = _maybe_color("✶", LASER_GOLD) if color else "*"
    line = f"{spark} NO-GIT :: VERIFIED {spark}"
    return line[:width]


def render_seal(style: str = "slash", color: str = "auto", width: int = 80) -> str:
    if os.environ.get("NOGIT_STYLE"):
        style = os.environ["NOGIT_STYLE"]
    use_color = supports_ansi() if color == "auto" else (color == "color")
    if style == "loop":
        return _frame_loop(use_color, width)
    if style == "crest":
        return _frame_crest(use_color, width)
    return _frame_slash(use_color, width)


def frames_seal(style: str = "slash", fps: int = 30, duration: float = 1.2) -> List[str]:
    total = max(1, int(fps * duration))
    frames: List[str] = []
    for idx in range(total):
        phase = idx / total
        color = supports_ansi()
        if style == "loop":
            base = _frame_loop(color, 80)
            frames.append(base)
            continue
        if style == "crest":
            frames.append(_frame_crest(color, 80))
            continue
        # slash animation phases
        if phase < 0.25:
            frames.append("~" * 10 + "  " + " " + " " + SIGNATURE)
        elif phase < 0.5:
            frames.append(_maybe_color("/////", HAZE_SILVER) + "  " + SIGNATURE)
        elif phase < 0.75:
            frames.append(_frame_slash(color, 80))
        else:
            frames.append(_frame_slash(color, 80))
    return frames


def play_animation(frames: List[str], stream=sys.stdout) -> None:
    if not frames:
        return
    is_tty = getattr(stream, "isatty", lambda: False)()
    if os.environ.get("CI") == "true" or os.environ.get("NOGIT_NO_ANIM") == "1" or not is_tty:
        stream.write(frames[-1] + "\n")
        stream.flush()
        return
    enable_windows_ansi_best_effort()
    hide = "\x1b[?25l"
    show = "\x1b[?25h"
    save = "\x1b[s"
    restore = "\x1b[u"
    try:
        stream.write(hide)
        stream.write(save)
        for frame in frames:
            stream.write(restore)
            stream.write("\x1b[K")
            stream.write(frame + "\n")
            stream.flush()
            time.sleep(0.033)
    finally:
        stream.write(show)
        stream.flush()


__all__ = [
    "supports_ansi",
    "supports_truecolor",
    "enable_windows_ansi_best_effort",
    "render_seal",
    "frames_seal",
    "play_animation",
    "SIGNATURE",
]

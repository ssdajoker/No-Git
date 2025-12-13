import os
import sys
import time
from typing import Dict, List, Tuple

ION_BLUE = (0, 195, 255)
HAZE_SILVER = (221, 225, 230)
PHOTON_VIOLET = (201, 148, 255)
PLASMA_PINK = (255, 122, 219)
LASER_GOLD = (255, 239, 136)

ANSI_256 = {
    ION_BLUE: 45,
    HAZE_SILVER: 250,
    PHOTON_VIOLET: 141,
    PLASMA_PINK: 205,
    LASER_GOLD: 179,
}

SIGNATURE = "NO-GIT :: VERIFIED"


def supports_ansi(stream=sys.stdout) -> bool:
    if os.environ.get("NOGIT_NO_ANSI") == "1":
        return False
    return getattr(stream, "isatty", lambda: False)()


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


def _colorize(text: str, rgb: Tuple[int, int, int], enabled: bool) -> str:
    if not enabled:
        return text
    if supports_truecolor():
        return f"\x1b[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m{text}\x1b[0m"
    code = ANSI_256.get(rgb, 15)
    return f"\x1b[38;5;{code}m{text}\x1b[0m"


def _choose_unicode(unicode: str) -> bool:
    if unicode == "ascii":
        return False
    if unicode == "unicode":
        return True
    if os.environ.get("NOGIT_ASCII") == "1":
        return False
    return True


STYLE_ART: Dict[str, Dict[str, List[str]]] = {
    "slash_cleanroom": {
        "unicode": [
            "   ╲    ─── ion spray ",
            "    ╲═══╱    beam →",
            "     ·      NO-GIT :: VERIFIED",
        ],
        "ascii": [
            "   \\    --- ion spray ",
            "    \\===/    beam ->",
            "     *      NO-GIT :: VERIFIED",
        ],
    },
    "loop_mzi": {
        "unicode": [
            "   ◌~◌~◌    interference fringe",
            "    ◎      NO-GIT :: VERIFIED",
        ],
        "ascii": [
            "   o~o~o    interference fringe",
            "    O      NO-GIT :: VERIFIED",
        ],
    },
    "air_vector": {
        "unicode": [
            " ~~~  >>>    flow aligned",
            "   ╱╲         NO-GIT :: VERIFIED",
        ],
        "ascii": [
            " ~~~  >>>    flow aligned",
            "   /\\         NO-GIT :: VERIFIED",
        ],
    },
    "rune_monoline": {
        "unicode": [
            "  ╲╱╲╱   etched control",
            "   ╳     NO-GIT :: VERIFIED",
        ],
        "ascii": [
            "  \\/\\/   etched control",
            "   x     NO-GIT :: VERIFIED",
        ],
    },
    "crest_sparks": {
        "unicode": [
            " ✶  ═══  ✶  ion crest",
            "    ║║     NO-GIT :: VERIFIED",
        ],
        "ascii": [
            " *  ===  *  ion crest",
            "    ||     NO-GIT :: VERIFIED",
        ],
    },
    "micro": {
        "unicode": ["NO-GIT :: VERIFIED"],
        "ascii": ["NO-GIT :: VERIFIED"],
    },
}


def _apply_palette(lines: List[str], use_color: bool) -> List[str]:
    # Light touch: beam ion-blue, structure silver, accents violet/pink, spark gold.
    colored: List[str] = []
    for line in lines:
        line = line.replace("ion", _colorize("ion", HAZE_SILVER, use_color))
        line = line.replace("spray", _colorize("spray", PHOTON_VIOLET, use_color))
        line = line.replace("beam", _colorize("beam", ION_BLUE, use_color))
        line = line.replace("flow", _colorize("flow", HAZE_SILVER, use_color))
        line = line.replace("aligned", _colorize("aligned", PLASMA_PINK, use_color))
        line = line.replace("etched", _colorize("etched", HAZE_SILVER, use_color))
        line = line.replace("control", _colorize("control", PHOTON_VIOLET, use_color))
        line = line.replace("crest", _colorize("crest", PHOTON_VIOLET, use_color))
        line = line.replace("interference", _colorize("interference", HAZE_SILVER, use_color))
        line = line.replace("fringe", _colorize("fringe", PLASMA_PINK, use_color))
        line = line.replace("NO-GIT :: VERIFIED", _colorize(SIGNATURE, ION_BLUE, use_color))
        line = line.replace("✶", _colorize("✶", LASER_GOLD, use_color))
        line = line.replace("·", _colorize("·", LASER_GOLD, use_color))
        line = line.replace("◎", _colorize("◎", ION_BLUE, use_color))
        colored.append(line)
    return colored


def _render_lines(style: str, use_unicode: bool) -> List[str]:
    art = STYLE_ART.get(style, STYLE_ART["slash_cleanroom"])
    key = "unicode" if use_unicode else "ascii"
    return art[key]


def render_seal(style: str = "slash_cleanroom", color: str = "auto", width: int = 80, unicode: str = "auto") -> str:
    if os.environ.get("NOGIT_STYLE"):
        style = os.environ["NOGIT_STYLE"]
    use_unicode = _choose_unicode(unicode)
    use_color = supports_ansi() if color == "auto" else (color == "color")
    lines = _render_lines(style, use_unicode)
    lines = _apply_palette(lines, use_color)
    trimmed = [line[:width].rstrip() for line in lines]
    return "\n".join(trimmed)


def _phase_frame(style: str, stage: str, use_unicode: bool, use_color: bool, width: int) -> str:
    base = _render_lines(style, use_unicode)
    if stage == "air":
        overlay = [" ~~~   >>>", ""]
    elif stage == "sweep":
        overlay = ["    ╲═══╱" if use_unicode else "    \\===/", ""]
    elif stage == "ion":
        overlay = ["     ·   o", ""]
    else:
        overlay = ["", ""]
    padded = []
    for idx, line in enumerate(base):
        extra = overlay[idx] if idx < len(overlay) else ""
        padded.append((extra + " " + line).strip())
    return "\n".join(_apply_palette([p[:width] for p in padded], use_color))


def frames_seal(style: str = "slash_cleanroom", fps: int = 12, duration: float = 1.2, unicode: str = "auto") -> List[str]:
    total = max(1, int(fps * duration))
    use_unicode = _choose_unicode(unicode)
    use_color = supports_ansi()
    frames: List[str] = []
    for idx in range(total):
        phase = idx / total
        if phase < 0.25:
            frames.append(_phase_frame(style, "air", use_unicode, use_color, 80))
        elif phase < 0.5:
            frames.append(_phase_frame(style, "sweep", use_unicode, use_color, 80))
        elif phase < 0.75:
            frames.append(_phase_frame(style, "ion", use_unicode, use_color, 80))
        else:
            frames.append(render_seal(style=style, color="color" if use_color else "ascii", width=80, unicode=unicode))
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
    save = "\x1b7"
    restore = "\x1b8"
    try:
        stream.write(hide)
        stream.write(save)
        for frame in frames:
            stream.write(restore)
            stream.write("\x1b[K")
            stream.write(frame + "\n")
            stream.flush()
            time.sleep(0.05)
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

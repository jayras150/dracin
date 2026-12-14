"""Subtitle stage: ASS dari beat episode + burn ke video (libass)."""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

FFMPEG_TIMEOUT = 600
DIALOGUE_KEYS = ("dialogue", "dialog", "dialog_kunci", "lines", "subtitle", "subtitle_text")
DEFAULT_BEAT_SECONDS = 30.0


def default_font() -> str:
    if sys.platform == "win32":
        return "Arial"
    for candidate in ("/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/truetype/liberation"):
        if Path(candidate).is_dir():
            return "DejaVu Sans" if "dejavu" in candidate else "Liberation Sans"
    return "sans-serif"


def _escape_text(value: str) -> str:
    """Bersihkan override code ASS agar teks tidak merusak file."""
    return value.replace("\\", "").replace("{", "(").replace("}", ")").strip()


def _ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{int(hours):d}:{int(minutes):02d}:{secs:05.2f}"


def _dialogue_lines(beat: dict[str, Any]) -> list[str]:
    for key in DIALOGUE_KEYS:
        value = beat.get(key)
        if not value:
            continue
        if isinstance(value, str):
            parts = re.split(r"[\n|]+", value)
        elif isinstance(value, list):
            parts = [str(item) for item in value]
        else:
            continue
        lines = [_escape_text(part) for part in parts]
        lines = [line for line in lines if line]
        if lines:
            return lines
    return []


def _beat_seconds(beat: dict[str, Any]) -> float:
    for key in ("duration", "duration_seconds", "seconds"):
        value = beat.get(key)
        if isinstance(value, (int, float)) and value > 0:
            return float(value)
    time_range = str(beat.get("time") or beat.get("beat_time") or "")
    match = re.search(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)", time_range)
    if match:
        start, end = float(match.group(1)), float(match.group(2))
        if end > start:
            return end - start
    return DEFAULT_BEAT_SECONDS


def build_ass_subtitles(
    episode: dict[str, Any],
    output_path: str | Path,
    width: int = 1280,
    height: int = 720,
    font: str | None = None,
    font_size: int | None = None,
) -> Path | None:
    """Bangun file .ass dari beat episode. None bila tidak ada dialog."""
    beats = episode.get("beats") or episode.get("shots") or []
    if not isinstance(beats, list) or not beats:
        return None
    font = font or default_font()
    size = font_size or max(18, round(height / 20))
    margin_v = max(24, round(height * 0.055))  # bawah, tapi tetap di dalam frame

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Dracin,{font},{size},&H00FFFFFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,0.4,0,1,3.2,1.6,2,{round(width * 0.06)},{round(width * 0.06)},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    clock = 0.0
    for beat in beats:
        if not isinstance(beat, dict):
            continue
        duration = _beat_seconds(beat)
        lines = _dialogue_lines(beat)
        if lines:
            slot = duration / len(lines)
            for index, line in enumerate(lines):
                start = clock + index * slot
                end = start + slot
                events.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Dracin,,0,0,0,,{line}")
        clock += duration

    if not events:
        return None
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return target


def _escape_filter_path(path: Path) -> str:
    """Escape path untuk filtergraph FFmpeg (colon & backslash)."""
    value = path.as_posix().replace("\\", "/")
    value = value.replace(":", "\\:").replace("'", "\\'")
    return value


def burn_subtitles(
    video: str | Path,
    ass_path: str | Path,
    output: str | Path,
    fonts_dir: str | Path | None = None,
    crf: int = 18,
) -> Path:
    """Bakar subtitle ke dalam video (hardcoded), posisi dari style ASS."""
    source = Path(video)
    if not source.is_file():
        raise FileNotFoundError(source)
    subtitles = Path(ass_path)
    if not subtitles.is_file():
        raise FileNotFoundError(subtitles)
    filter_value = f"ass='{_escape_filter_path(subtitles)}'"
    if fonts_dir:
        filter_value = f"ass='{_escape_filter_path(Path(fonts_dir))}':fontsdir='{_escape_filter_path(Path(fonts_dir))}'"
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y", "-i", str(source),
               "-vf", filter_value, "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
               "-c:a", "aac", "-ar", "48000", "-ac", "2", str(target)]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=FFMPEG_TIMEOUT)
    except FileNotFoundError as exc:
        raise RuntimeError("ffmpeg tidak ditemukan di PATH") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"burn subtitle timeout setelah {FFMPEG_TIMEOUT}s") from exc
    if result.returncode:
        raise RuntimeError(f"burn subtitle gagal: {result.stderr[-800:]}")
    return target


def add_subtitles(
    video: str | Path,
    episode: dict[str, Any],
    output: str | Path | None = None,
    width: int = 1280,
    height: int = 720,
    font: str | None = None,
    font_size: int | None = None,
    keep_ass: bool = True,
) -> Path:
    """Bangun ASS lalu bakar ke video. Bila tidak ada dialog, video disalin apa adanya."""
    source = Path(video)
    target = Path(output) if output else source.with_name(f"{source.stem}_sub{source.suffix}")
    with tempfile.TemporaryDirectory() as directory:
        ass_path = Path(directory) / "subtitle.ass"
        built = build_ass_subtitles(episode, ass_path, width, height, font, font_size)
        if built is None:
            import shutil
            shutil.copyfile(source, target)
            return target
        if keep_ass:
            saved = target.with_suffix(".ass")
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_text(built.read_text(encoding="utf-8"), encoding="utf-8")
        return burn_subtitles(source, built, target)

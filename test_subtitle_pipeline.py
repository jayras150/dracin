import subprocess
import tempfile
from pathlib import Path

from subtitle_pipeline import add_subtitles, build_ass_subtitles, default_font

episode = {"episode": 1, "beats": [
    {"duration": 30, "dialogue": ["Kau berani datang ke sini?", "Aku datang untuk mengambil yang kau rampas."]},
    {"duration": 40, "dialogue": "Pedang itu milik keluargaku!"},
    {"duration": 30, "dialogue": ["Kita akan bertemu lagi.", "Kali ini kau tidak akan lolos."]},
]}

with tempfile.TemporaryDirectory() as directory:
    directory = Path(directory)
    ass = build_ass_subtitles(episode, directory / "sub.ass", 1280, 720)
    text = ass.read_text(encoding="utf-8")
    assert "Style: Dracin" in text and default_font() in text
    assert ",2,77,77,40,1" in text  # Alignment 2 = bawah tengah, MarginV di dalam frame
    assert "Dialogue: 0,0:00:00.00,0:00:15.00" in text
    assert "Dialogue: 0,0:01:10.00,0:01:25.00" in text

    # beat tanpa dialog tidak menghasilkan file
    assert build_ass_subtitles({"beats": [{"duration": 30}]}, directory / "none.ass") is None

    # dialog dari list dan string harus sama-sama terbaca
    assert build_ass_subtitles({"beats": [{"dialogue": ["a", "b"]}]}, directory / "l.ass")
    assert build_ass_subtitles({"beats": [{"dialogue": "a|b"}]}, directory / "s.ass")

    # karakter ASS yang berbahaya harus dinetralkan
    dirty = build_ass_subtitles({"beats": [{"dialogue": "{\\pos(0,0)}halo"}]}, directory / "d.ass")
    assert "{\\pos" not in dirty.read_text(encoding="utf-8")

    video = directory / "ep.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:size=1280x720:rate=24:duration=20", "-c:v", "libx264", str(video)], check=True)
    out = add_subtitles(video, {"beats": [{"duration": 20, "dialogue": "Pedang itu milik keluargaku!"}]}, directory / "out.mp4")
    assert out.is_file() and out.stat().st_size > 0

print("subtitle self-check passed")

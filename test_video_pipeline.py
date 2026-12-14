import json
import tempfile
from pathlib import Path

from dracin_pipeline import episodes_to_shots, record_video_output, save_json
from video_pipeline import build_shot_manifest, probe

# save_json harus menghasilkan JSON yang bisa dibaca kembali (regression bug \n literal)
with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "cfg.json"
    save_json(path, {"a": 1})
    assert json.loads(path.read_text(encoding="utf-8")) == {"a": 1}

config = {"main_characters": [{"id": "protagonist", "character_visual_lock": "rambut hitam panjang"}]}
episode = {"episode": 1, "beats": [{"summary": "Protagonis bangkit", "location": "Kota Utara", "characters": ["protagonist"]}]}
shots = episodes_to_shots(episode, config)
assert shots[0]["prompt"].startswith("Protagonis bangkit")
assert "rambut hitam panjang" in shots[0]["prompt"]

manifest = build_shot_manifest({"episode": 1, "shots": shots}, "outputs")
assert manifest["shots"][0]["output"].endswith("shot_001.mp4")
assert manifest["shots"][0]["frame_num"] % 4 == 1

with tempfile.TemporaryDirectory() as directory:
    state_path = Path(directory) / "state.json"
    save_json(state_path, {"episode_cursor": 1})
    record_video_output(state_path, {"episode_cursor": 1}, 1, "outputs/episode_001.mp4")
    assert json.loads(state_path.read_text(encoding="utf-8"))["video_outputs"]["1"].endswith("episode_001.mp4")

try:
    probe("tidak-ada.mp4")
    raise AssertionError("probe harus menolak file yang tidak ada")
except RuntimeError:
    pass

print("video self-check passed")

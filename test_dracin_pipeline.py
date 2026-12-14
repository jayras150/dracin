import json
import tempfile
from pathlib import Path

from dracin_pipeline import build_context_payload, create_story_config, update_state_atomic


def test_interactive_config(monkeypatch=None):
    assert callable(create_story_config)


test_interactive_config()


config = json.loads(Path("story_config.json").read_text(encoding="utf-8"))
state = json.loads(Path("story_state.json").read_text(encoding="utf-8"))

payload = build_context_payload(config, state, {"number": 1, "start_episode": 1, "end_episode": 10}, "arc_outline")
assert payload["mode"] == "arc_outline"
assert "Lead Showrunner" in payload["storytelling_skill"]
assert "character_visual_lock" in payload["storytelling_skill"]
assert "endpoint_url" not in json.dumps(payload)
assert payload["character_visual_lock"]["protagonist"] == config["main_characters"][0]["character_visual_lock"]

batch = build_context_payload(config, state, {"number": 1, "start_episode": 1, "end_episode": 3}, "episodes_batch")
assert batch["current_arc"]["end_episode"] == 3

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "state.json"
    path.write_text(json.dumps(state), encoding="utf-8")
    update_state_atomic(path, state, {"episodes": [{"episode": 1}], "continuity_notes": ["ok"]})
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["episode_cursor"] == 2
    assert saved["last_continuity_notes"] == ["ok"]

print("self-check passed")

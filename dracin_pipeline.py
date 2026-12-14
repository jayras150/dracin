"""Minimal, provider-neutral story pipeline for a JupyterLab runtime."""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib import error, request


STORYTELLING_SKILL = """Anda adalah Lead Showrunner dan Scriptwriter serial dracin.

ATURAN WAJIB:
1. Gunakan hanya fakta dari story_config, story_state, current_arc, dan character_visual_lock.
2. Jangan mengubah kematian, cedera, relasi, kekuatan, lokasi, item, atau reveal yang sudah tercatat.
3. Setiap karakter wajib menggunakan character_visual_lock persis; jangan menambah ciri fisik/kostum baru.
4. Hormati episode_cursor dan buat episode berurutan tanpa lompat.
5. Mode arc_outline menghasilkan tepat 10-20 episode; mode episodes_batch menghasilkan 1-3 episode.
6. Setiap episode berdurasi 120-180 detik, terdiri dari 3-5 beat, hook dalam 15 detik pertama, dan cliffhanger dalam 10 detik terakhir.
7. Konflik harus memiliki sebab-akibat, tujuan karakter, eskalasi, konsekuensi, dan payoff; jangan memakai deus ex machina.
8. Bedakan fakta lama, fakta baru, dan prediksi. Catat semua perubahan pada continuity_notes agar state dapat diperbarui.
9. Jika data penting hilang atau konflik dengan state, jangan mengarang: tandai di validation_warnings.
10. Setiap beat wajib memuat field "dialogue": daftar 1-2 kalimat dialog pendek dan tajam (maksimal 12 kata per kalimat) untuk subtitle. Dialog harus memakai nama karakter dari story_config, bukan "Dia" atau "Mereka".
11. Keluarkan JSON valid saja, tanpa Markdown, tanpa komentar, dan ikuti schema output mode yang diminta.

Schema beat (mode episodes_batch):
{"episode": <int>, "title": "...", "beats": [{"summary": "...", "location": "...", "characters": ["id"], "duration": <detik>, "dialogue": ["..."]}], "continuity_notes": ["..."]}
"""


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)


def load_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as file:
        value = json.load(file)
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def _ask(prompt: str, default: str = "") -> str:
    answer = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    return answer or default


def _ask_characters(label: str) -> list[dict[str, Any]]:
    print(f"\n{label} (kosongkan nama untuk selesai)")
    characters = []
    while True:
        name = _ask("Nama")
        if not name:
            return characters
        characters.append({
            "id": _ask("ID", name.lower().replace(" ", "_")),
            "name": name,
            "role": _ask("Peran"),
            "traits": [item.strip() for item in _ask("Sifat, pisahkan koma").split(",") if item.strip()],
            "goal": _ask("Tujuan"),
            "character_visual_lock": _ask("Character visual lock"),
        })


def create_story_config() -> dict[str, Any]:
    """Collect story_config interactively, then return JSON-ready data."""
    return {
        "schema_version": "1.0",
        "language": _ask("Bahasa", "id-ID"),
        "premise": _ask("Sinopsis/alur cerita mentah"),
        "main_characters": _ask_characters("Karakter utama"),
        "supporting_characters": _ask_characters("Karakter pendukung"),
        "themes": [item.strip() for item in _ask("Tema, pisahkan koma").split(",") if item.strip()],
        "genre": _ask("Genre"),
        "target_episodes": int(_ask("Target jumlah episode", "100")),
        "episode_duration_seconds": {"min": 120, "max": 180},
        "tone": _ask("Gaya bahasa dan tone"),
        "beat_rules": {"min": 3, "max": 5, "seconds_per_beat": {"min": 25, "max": 40}, "hook_seconds": 15, "cliffhanger_seconds": 10},
    }


def save_json(path: str | Path, value: dict[str, Any]) -> None:
    Path(path).write_text(_json(value) + "\n", encoding="utf-8")


def build_context_payload(
    config: dict[str, Any],
    state: dict[str, Any],
    current_arc: int | dict[str, Any],
    batch_mode: str,
) -> dict[str, Any]:
    if batch_mode not in {"arc_outline", "episodes_batch"}:
        raise ValueError("batch_mode must be arc_outline or episodes_batch")
    arc = current_arc if isinstance(current_arc, dict) else {"number": current_arc}
    start = int(arc.get("start_episode", state.get("episode_cursor", 1)))
    end = int(arc.get("end_episode", start + (9 if batch_mode == "arc_outline" else 2)))
    count = end - start + 1
    if batch_mode == "arc_outline" and not 10 <= count <= 20:
        raise ValueError("arc_outline must contain 10-20 episodes")
    if batch_mode == "episodes_batch" and not 1 <= count <= 3:
        raise ValueError("episodes_batch must contain 1-3 episodes")
    return {
        "mode": batch_mode,
        "story_config": config,
        "character_visual_lock": {
            c["id"]: c["character_visual_lock"]
            for group in ("main_characters", "supporting_characters")
            for c in config.get(group, [])
            if c.get("id") and c.get("character_visual_lock")
        },
        "current_arc": {**arc, "start_episode": start, "end_episode": end},
        "story_state": state,
        "storytelling_skill": STORYTELLING_SKILL,
        "generation_rules": {
            "language": config.get("language", "id-ID"),
            "duration_seconds": config.get("episode_duration_seconds", {"min": 120, "max": 180}),
            "beats": config.get("beat_rules", {}),
            "no_runtime_config_or_secrets": True,
        },
    }


def strip_fence(text: str) -> str:
    """Buang pagar markdown ```json ... ``` yang sering ditambahkan LLM."""
    value = text.strip()
    if value.startswith("```"):
        value = value.split("\n", 1)[1] if "\n" in value else ""
        if value.rstrip().endswith("```"):
            value = value.rstrip()[:-3]
    return value.strip()


def _validate_beat(beat: Any, index: int) -> None:
    if not isinstance(beat, dict):
        raise ValueError(f"beat {index} harus object")
    if not str(beat.get("summary") or beat.get("action") or beat.get("prompt") or "").strip():
        raise ValueError(f"beat {index} tanpa summary/action/prompt")
    dialogue = beat.get("dialogue")
    if not dialogue:
        raise ValueError(f"beat {index} tanpa dialogue (subtitle akan kosong)")
    lines = dialogue if isinstance(dialogue, list) else [dialogue]
    if not all(isinstance(line, str) and line.strip() for line in lines):
        raise ValueError(f"beat {index} dialogue harus teks tidak kosong")
    duration = beat.get("duration")
    if not isinstance(duration, (int, float)) or duration <= 0:
        raise ValueError(f"beat {index} butuh duration angka > 0")
    characters = beat.get("characters", [])
    if characters and not isinstance(characters, list):
        raise ValueError(f"beat {index} characters harus list")


def validate_episode(episode: Any, min_seconds: int = 120, max_seconds: int = 180) -> None:
    """Gate struktur beat dan total durasi episode."""
    if not isinstance(episode, dict):
        raise ValueError("episode harus object")
    beats = episode.get("beats")
    if not isinstance(beats, list) or not 3 <= len(beats) <= 5:
        raise ValueError(f"episode {episode.get('episode')} butuh 3-5 beat, dapat {len(beats) if isinstance(beats, list) else 0}")
    for index, beat in enumerate(beats, 1):
        _validate_beat(beat, index)
    total = sum(float(beat["duration"]) for beat in beats)
    if not min_seconds <= total <= max_seconds:
        raise ValueError(f"episode {episode.get('episode')} total {total:.0f}s, harus {min_seconds}-{max_seconds}s")


def _validate_response(value: Any, mode: str) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("mode") not in (None, mode):
        raise ValueError("LLM response must be a JSON object for the requested mode")
    if mode == "arc_outline" and not (10 <= len(value.get("episodes", [])) <= 20):
        raise ValueError("arc_outline response must contain 10-20 episodes")
    if mode == "episodes_batch":
        if not (1 <= len(value.get("episodes", [])) <= 3):
            raise ValueError("episodes_batch response must contain 1-3 episodes")
        for episode in value["episodes"]:
            validate_episode(episode)
    return value


def call_llm(payload: dict[str, Any], llm_config: dict[str, Any]) -> dict[str, Any]:
    """Call an OpenAI-compatible endpoint; secrets remain outside payload/logs."""
    url = str(llm_config["endpoint_url"]).rstrip("/") + "/chat/completions"
    body = {"model": llm_config["model"], "temperature": llm_config.get("temperature", 0.7),
            "max_tokens": llm_config.get("max_tokens", 4096),
            "messages": [{"role": "system", "content": "Return valid JSON only."},
                         {"role": "user", "content": _json(payload)}]}
    data = json.dumps(body).encode()
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {llm_config['api_key']}"}
    retries = int(llm_config.get("retries", 3))
    for attempt in range(retries):
        try:
            req = request.Request(url, data=data, headers=headers, method="POST")
            with request.urlopen(req, timeout=float(llm_config.get("timeout", 120))) as response:
                result = json.loads(response.read())
            text = result["choices"][0]["message"]["content"]
            return _validate_response(json.loads(strip_fence(text)), payload["mode"])
        except (error.HTTPError, error.URLError, TimeoutError, json.JSONDecodeError, KeyError, IndexError) as exc:
            if attempt == retries - 1:
                raise RuntimeError(f"LLM request failed after {retries} attempts: {type(exc).__name__}") from exc
            time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def episodes_to_shots(episode: dict[str, Any], config: dict[str, Any]) -> list[dict[str, Any]]:
    """Ubah beats LLM menjadi shots berprompt untuk pipeline video."""
    beats = episode.get("beats") or episode.get("shots")
    if not isinstance(beats, list) or not beats:
        raise ValueError("episode needs non-empty beats")
    lock = {c["id"]: c["character_visual_lock"] for group in ("main_characters", "supporting_characters")
            for c in config.get(group, []) if c.get("id") and c.get("character_visual_lock")}
    shots = []
    for beat in beats:
        if not isinstance(beat, dict):
            raise ValueError("setiap beat harus berupa object")
        parts = [str(beat.get("summary") or beat.get("action") or beat.get("prompt") or "").strip()]
        if beat.get("location"):
            parts.append(f"lokasi: {beat['location']}")
        for name in beat.get("characters", []):
            if name in lock:
                parts.append(f"{name}: {lock[name]}")
        prompt = ". ".join(p for p in parts if p)
        if not prompt:
            raise ValueError("beat tanpa teks untuk dijadikan prompt")
        shots.append({"prompt": prompt, "reference_image": beat.get("reference_image"),
                      "negative_prompt": beat.get("negative_prompt", "")})
    return shots


def update_state_atomic(path: str | Path, state: dict[str, Any], result: dict[str, Any]) -> None:
    """Write state only after validated output, replacing the file atomically.

    Hanya episode yang punya `beats` yang disimpan ke `episode_scripts`. Episode
    dari mode arc_outline hanya berisi ringkasan (tanpa beats); kalau ikut
    disimpan, ia akan menimpa naskah asli dari episodes_batch dan generate video
    gagal dengan "episode needs non-empty beats".
    """
    new_state = dict(state)
    new_state["last_continuity_notes"] = result.get("continuity_notes", [])
    for key in ("timeline", "character_status", "reveals_completed", "arc_summaries", "locations", "items"):
        if key in result:
            new_state[key] = result[key]

    scripts = dict(new_state.get("episode_scripts", {}))
    written = 0
    for episode in result.get("episodes", []):
        if not isinstance(episode, dict) or episode.get("episode") is None:
            continue
        if not episode.get("beats"):
            continue  # ringkasan arc, bukan naskah
        scripts[str(episode["episode"])] = episode
        written += 1
    if written:
        new_state["episode_scripts"] = scripts
    # cursor hanya maju untuk episode yang benar-benar ditulis
    new_state["episode_cursor"] = int(state.get("episode_cursor", 1)) + written

    target = Path(path)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, delete=False) as file:
        json.dump(new_state, file, ensure_ascii=False, indent=2)
        file.flush()
        os.fsync(file.fileno())
        temporary = Path(file.name)
    temporary.replace(target)


def record_video_output(path: str | Path, state: dict[str, Any], episode: int, video_path: str | Path) -> None:
    """Simpan path MP4 episode ke state setelah assembly berhasil."""
    new_state = dict(state)
    new_state.setdefault("video_outputs", {})[str(episode)] = str(video_path)
    target = Path(path)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, delete=False) as file:
        json.dump(new_state, file, ensure_ascii=False, indent=2)
        file.flush()
        os.fsync(file.fileno())
        temporary = Path(file.name)
    temporary.replace(target)


if __name__ == "__main__":
    config_path = Path("story_config.json")
    if config_path.exists() and _ask("Gunakan config yang sudah ada?", "y").lower() in {"y", "ya"}:
        config = load_json(config_path)
    else:
        config = create_story_config()
        save_json(config_path, config)
        print(f"Config tersimpan di {config_path}")
    state = load_json("story_state.json")
    mode = _ask("Mode (arc_outline/episodes_batch)", "arc_outline")
    count = int(_ask("Jumlah episode dalam panggilan", "10" if mode == "arc_outline" else "3"))
    start = int(state.get("episode_cursor", 1))
    payload = build_context_payload(config, state, {"number": state.get("current_arc", 1), "start_episode": start, "end_episode": start + count - 1}, mode)
    print(_json(payload))

    # Panggil call_llm(payload, llm_config) dari notebook setelah llm_config runtime tersedia.
    print("Payload siap dikirim ke endpoint LLM.")


def run_interactive() -> dict[str, Any]:
    """Notebook-friendly interactive setup; returns payload without calling the LLM."""
    config = create_story_config()
    save_json("story_config.json", config)
    state = load_json("story_state.json")
    mode = _ask("Mode (arc_outline/episodes_batch)", "arc_outline")
    count = int(_ask("Jumlah episode", "10" if mode == "arc_outline" else "3"))
    start = int(state.get("episode_cursor", 1))
    return build_context_payload(config, state, {"number": state.get("current_arc", 1), "start_episode": start, "end_episode": start + count - 1}, mode)

"""Autopilot: jalankan pipeline cerita dan video bertahap tanpa klik berulang."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from dracin_pipeline import (
    build_context_payload,
    call_llm,
    episodes_to_shots,
    load_json,
    record_video_output,
    update_state_atomic,
    validate_episode,
)
from settings import s3_config, s3_enabled, wan_config
from storage import upload_episode
from subtitle_pipeline import add_subtitles
from video_pipeline import assemble_episode, build_shot_manifest, generate_episode_clips

MAX_CALLS = 200


def run_story_serial(
    config_path="story_config.json",
    state_path="story_state.json",
    llm_config: dict[str, Any] | None = None,
    target_episodes: int | None = None,
    arc_size: int = 10,
    batch_size: int = 3,
    max_calls: int = MAX_CALLS,
    on_progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Loop arc_outline + episodes_batch sampai target episode tercapai."""
    if not llm_config:
        raise ValueError("llm_config (endpoint/model/api_key) wajib untuk autopilot")
    config = load_json(config_path)
    state = load_json(state_path)
    target = int(target_episodes or config.get("target_episodes", 100))
    batch_size = max(1, min(3, batch_size))
    calls = 0
    report_log: list[dict[str, Any]] = []

    def report(message: str) -> None:
        if on_progress:
            on_progress(message)

    def log_call(kind: str, arc: int, start: int, end: int) -> None:
        report_log.append({"call": len(report_log) + 1, "kind": kind, "arc": arc, "start": start, "end": end})

    def finish(reason: str) -> dict[str, Any]:
        state["last_run_report"] = {"reason": reason, "calls": len(report_log), "max_calls": max_calls, "log": report_log}
        Path(state_path).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        report(f"{reason}: {len(report_log)}/{max_calls} panggilan, cursor di episode {state.get('episode_cursor')}")
        return state

    while int(state.get("episode_cursor", 1)) <= target:
        if calls >= max_calls:
            return finish(f"berhenti di batas biaya {max_calls} panggilan")
        cursor = int(state.get("episode_cursor", 1))
        arc_number = int(state.get("current_arc", 1))
        arc_start = cursor
        arc_end = min(arc_start + arc_size - 1, target)
        # arc_outline mensyaratkan 10-20 episode; arc terakhir yang pendek tetap di-outline 10 episode
        outline_end = arc_end if arc_end - arc_start + 1 >= 10 else arc_start + 9

        report(f"arc {arc_number}: episode {arc_start}-{arc_end}")
        payload = build_context_payload(config, state, {"number": arc_number, "start_episode": arc_start, "end_episode": outline_end}, "arc_outline")
        outline = call_llm(payload, llm_config)
        calls += 1
        log_call("arc_outline", arc_number, arc_start, outline_end)
        state.setdefault("arc_summaries", []).append({"arc": arc_number, "start": arc_start, "end": arc_end, "outline": outline})
        update_state_atomic(state_path, state, {"episodes": [], "continuity_notes": outline.get("continuity_notes", [])})
        state = load_json(state_path)

        while int(state.get("episode_cursor", 1)) <= arc_end:
            if calls >= max_calls:
                return finish(f"berhenti di batas biaya {max_calls} panggilan")
            start = int(state.get("episode_cursor", 1))
            end = min(start + batch_size - 1, arc_end)
            report(f"tulis episode {start}-{end}")
            payload = build_context_payload(config, state, {"number": arc_number, "start_episode": start, "end_episode": end}, "episodes_batch")
            result = call_llm(payload, llm_config)
            calls += 1
            log_call("episodes_batch", arc_number, start, end)
            # validasi berlapis: jangan simpan episode yang melanggar gate durasi/schema
            for episode in result.get("episodes", []):
                validate_episode(episode)
            update_state_atomic(state_path, state, result)
            state = load_json(state_path)

        state["current_arc"] = arc_number + 1
        state["episode_cursor"] = arc_end + 1
        Path(state_path).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    return finish("selesai")


def run_video_serial(
    config_path="story_config.json",
    state_path="story_state.json",
    comfy_url: str = "http://127.0.0.1:8188",
    output_dir: str | Path = "outputs",
    episodes: list[int] | None = None,
    subtitles: bool = True,
    upload: bool = True,
    on_progress: Callable[[str], None] | None = None,
) -> dict[str, str]:
    """Untuk setiap episode script: generate clip lewat ComfyUI, gabung, bakar subtitle, upload."""
    config = load_json(config_path)
    state = load_json(state_path)
    scripts = state.get("episode_scripts", {})
    if not scripts:
        raise ValueError("story_state.episode_scripts kosong; jalankan autopilot cerita dulu")
    targets = episodes or sorted(int(k) for k in scripts)
    results: dict[str, str] = {}

    def report(message: str) -> None:
        if on_progress:
            on_progress(message)

    for number in targets:
        script = scripts.get(str(number))
        if not script:
            report(f"episode {number}: script tidak ada, dilewati")
            continue
        if str(number) in state.get("video_outputs", {}):
            report(f"episode {number}: sudah ada, dilewati")
            results[str(number)] = state["video_outputs"][str(number)]
            continue
        report(f"episode {number}: generate clip")
        manifest = build_shot_manifest({"episode": number, "shots": episodes_to_shots(script, config)}, output_dir)
        wan = wan_config()
        clips = generate_episode_clips(
            manifest, comfy_url,
            wan["width"], wan["height"], wan["fps"],
            unet_name=wan["unet_name"], clip_name=wan["clip_name"],
            vae_name=wan["vae_name"], use_gguf=wan["use_gguf"],
            on_progress=report,
        )
        report(f"episode {number}: gabung {len(clips)} clip")
        target = Path(output_dir) / f"episode_{number:03d}.mp4"
        episode_file = assemble_episode(clips, target)
        if subtitles:
            report(f"episode {number}: bakar subtitle")
            episode_file = add_subtitles(episode_file, script, width=1280, height=720)
        record_video_output(state_path, state, number, episode_file)
        state = load_json(state_path)
        results[str(number)] = str(episode_file)

        if upload and s3_enabled():
            report(f"episode {number}: upload ke S3")
            try:
                info = upload_episode(episode_file, s3_config(), number)
                state.setdefault("video_urls", {})[str(number)] = info["url"]
                Path(state_path).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
                report(f"episode {number}: {info['url']}")
            except Exception as exc:
                report(f"episode {number}: upload gagal ({type(exc).__name__}: {exc})")

    report(f"selesai: {len(results)} episode video")
    return results

"""UI Gradio untuk pipeline dracin: setup, cerita, video, dan status tiap tombol."""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

import gradio as gr

from dracin_pipeline import (
    build_context_payload,
    call_llm,
    episodes_to_shots,
    load_json,
    record_video_output,
    save_json,
    update_state_atomic,
)
from settings import env_file, llm_config, max_calls, s3_config, s3_enabled, wan_config
from setup_pipeline import check_environment, setup_comfy
from storage import check_storage, upload_episode
from subtitle_pipeline import add_subtitles
from video_pipeline import assemble_episode, build_shot_manifest, generate_episode_clips

CONFIG_PATH = Path("story_config.json")
STATE_PATH = Path("story_state.json")
ENV_PATH = Path(".env")
OUTPUT_DIR = Path("outputs")
IMAGE_DIR = Path("assets") / "characters"

# status disimpan di memori proses, bukan di UI, agar tidak hilang antar callback
STATE: dict = {"config": None, "state": None, "payload": None, "llm": None, "clips": [], "result": None}


def log(message: str) -> str:
    """Kembalikan satu baris log dengan waktu."""
    return f"[{time.strftime('%H:%M:%S')}] {message}"


def banner(title: str) -> str:
    return f"### {title}"


def append_log(existing: str, message: str) -> str:
    return (existing or "") + log(message) + "\n"


# ---------------------------------------------------------------- setup

def do_check_env():
    env = check_environment()
    lines = [f"- **{k}**: {v}" for k, v in env.items() if k != "comfy_ready"]
    return banner("Environment") + "\n" + "\n".join(lines), append_log("", "environment diperiksa")


def do_setup():
    out = []
    try:
        result = setup_comfy(on_step=lambda m: out.append(log(m)))
        msg = f"### Setup selesai\n- ComfyUI: `{result['comfy_dir']}`\n- Model: {'lengkap' if result['models'] else 'belum lengkap'}"
        out.append(log("setup selesai"))
    except Exception as exc:
        msg = f"### Setup gagal\n`{type(exc).__name__}: {exc}`"
        out.append(log(f"setup gagal: {exc}"))
    return msg, "\n".join(out)


def do_check_comfy():
    from comfy_client import check_server

    try:
        info = check_server(wan_config()["comfy_url"])
        return (f"### ComfyUI OK\n- versi: `{info['version']}`\n- node: `{info['nodes']}`\n"
                f"- node GGUF: `{info['gguf']}`\n- node Wan: `{info['wan']}`"), append_log("", "ComfyUI dicek")
    except Exception as exc:
        return f"### ComfyUI gagal\n`{type(exc).__name__}: {exc}`", append_log("", f"ComfyUI gagal: {exc}")


def do_check_s3():
    if not s3_enabled():
        return "### S3 belum aktif\nIsi `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` di `.env`", append_log("", "S3 belum aktif")
    try:
        info = check_storage(s3_config())
        return (f"### S3 OK\n- bucket: `{info['bucket']}`\n- prefix: `{info['prefix']}`"), append_log("", "S3 dicek")
    except Exception as exc:
        return f"### S3 gagal\n`{type(exc).__name__}: {exc}`", append_log("", f"S3 gagal: {exc}")


# ---------------------------------------------------------------- .env

def do_upload_env(files):
    """Terima .env dari komputer lokal, tulis ke instance, lalu muat."""
    if not files:
        return "### Tidak ada file\nPilih file `.env` dulu.", append_log("", "upload .env dibatalkan")
    source = Path(files[0] if isinstance(files, (list, tuple)) else files)
    try:
        text = source.read_text(encoding="utf-8")
    except Exception as exc:
        return f"### Gagal membaca file\n`{type(exc).__name__}: {exc}`", append_log("", "gagal baca .env")

    keys = [line.split("=", 1)[0].strip() for line in text.splitlines()
            if line.strip() and not line.startswith("#") and "=" in line]
    if not keys:
        return "### File tidak valid\nTidak ada baris `KEY=value`.", append_log("", ".env tidak valid")

    backup = ""
    if ENV_PATH.is_file():
        backup = ENV_PATH.read_text(encoding="utf-8")
        shutil.copyfile(ENV_PATH, ENV_PATH.with_suffix(".env.bak"))
    ENV_PATH.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")

    # muat ulang ke proses tanpa restart
    try:
        from dotenv import load_dotenv
        load_dotenv(ENV_PATH, override=True)
    except ImportError:
        for line in text.splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ[key.strip()] = value.strip().strip('"').strip("'")

    missing = [k for k in ("LLM_ENDPOINT", "LLM_MODEL", "LLM_API_KEY") if k not in keys]
    note = f"\n\n**Belum ada:** {', '.join(missing)}" if missing else ""
    return (f"### .env terpasang\n- {len(keys)} key dimuat\n- cadangan: `{ENV_PATH.name}.bak`{note}",
            append_log("", f".env diupload ({len(keys)} key)"))


def do_read_env():
    path = Path(env_file())
    if not path.is_file():
        return "### .env belum ada\nUpload file atau buat manual.", append_log("", ".env tidak ada")
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" not in line or line.strip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if any(s in key.upper() for s in ("KEY", "SECRET", "TOKEN", "PAT")):
            value = f"***({len(value.strip())} karakter)***"
        lines.append(f"- `{key}` = `{value.strip()}`")
    return f"### Isi .env\n- file: `{path}`\n" + "\n".join(lines), append_log("", ".env dibaca")


def do_load_env():
    try:
        STATE["llm"] = llm_config()
        return (f"### Kredensial dimuat\n- model: `{STATE['llm']['model']}`\n- endpoint: `{STATE['llm']['endpoint_url']}`",
                append_log("", "kredensial dimuat"))
    except Exception as exc:
        STATE["llm"] = None
        return f"### .env belum lengkap\n`{exc}`", append_log("", f".env belum lengkap: {exc}")


# ---------------------------------------------------------------- cerita

def do_save_config(language, premise, genre, themes, tone, target, main_json, support_json):
    def parse(value, label):
        if not value or not value.strip():
            return []
        try:
            data = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{label} bukan JSON valid: {exc}") from exc
        if not isinstance(data, list):
            raise ValueError(f"{label} harus array JSON")
        for item in data:
            if not isinstance(item, dict) or not item.get("name"):
                raise ValueError(f"{label}: setiap karakter butuh `name`")
            item.setdefault("id", str(item["name"]).lower().replace(" ", "_"))
            item.setdefault("character_visual_lock", "")
        return data

    try:
        config = {
            "schema_version": "1.0",
            "language": language or "id-ID",
            "premise": premise or "",
            "main_characters": parse(main_json, "Karakter utama"),
            "supporting_characters": parse(support_json, "Karakter pendukung"),
            "themes": [t.strip() for t in (themes or "").split(",") if t.strip()],
            "genre": genre or "",
            "target_episodes": int(target or 100),
            "episode_duration_seconds": {"min": 120, "max": 180},
            "tone": tone or "",
            "beat_rules": {"min": 3, "max": 5, "seconds_per_beat": {"min": 25, "max": 40},
                           "hook_seconds": 15, "cliffhanger_seconds": 10},
        }
        save_json(CONFIG_PATH, config)
        STATE["config"] = config
        return (f"### Config tersimpan\n- karakter utama: `{len(config['main_characters'])}`\n"
                f"- karakter pendukung: `{len(config['supporting_characters'])}`\n"
                f"- target: `{config['target_episodes']}` episode",
                append_log("", "config tersimpan"))
    except Exception as exc:
        return f"### Gagal simpan config\n`{type(exc).__name__}: {exc}`", append_log("", f"gagal simpan config: {exc}")


def do_make_payload(mode, count):
    try:
        if STATE["config"] is None:
            STATE["config"] = load_json(CONFIG_PATH)
        STATE["state"] = load_json(STATE_PATH)
        start = int(STATE["state"].get("episode_cursor", 1))
        STATE["payload"] = build_context_payload(
            STATE["config"], STATE["state"],
            {"number": STATE["state"].get("current_arc", 1), "start_episode": start,
             "end_episode": start + int(count) - 1},
            mode,
        )
        size = len(json.dumps(STATE["payload"]))
        return (f"### Payload siap\n- mode: `{mode}`\n- episode: `{start}`-`{start + int(count) - 1}`\n"
                f"- ukuran: `{size}` byte", append_log("", "payload dibuat"))
    except Exception as exc:
        return f"### Gagal buat payload\n`{type(exc).__name__}: {exc}`", append_log("", f"payload gagal: {exc}")


def do_run_llm():
    try:
        if STATE["payload"] is None:
            return "### Belum ada payload\nTekan **Buat payload** dulu.", append_log("", "payload kosong")
        if STATE["llm"] is None:
            STATE["llm"] = llm_config()
        result = call_llm(STATE["payload"], STATE["llm"])
        STATE["result"] = result
        episodes = len(result.get("episodes", []))
        return (f"### AI selesai\n- episode: `{episodes}`\n- panggilan: 1", append_log("", f"AI selesai ({episodes} episode)"))
    except Exception as exc:
        return f"### LLM gagal\n`{type(exc).__name__}: {exc}`", append_log("", f"LLM gagal: {exc}")


def do_update_state():
    try:
        if STATE["result"] is None:
            return "### Belum ada hasil\nTekan **Jalankan AI** dulu.", append_log("", "hasil kosong")
        update_state_atomic(STATE_PATH, STATE["state"], STATE["result"])
        STATE["state"] = load_json(STATE_PATH)
        return (f"### State diperbarui\n- cursor: `{STATE['state'].get('episode_cursor')}`\n"
                f"- naskah: `{len(STATE['state'].get('episode_scripts', {}))}` episode",
                append_log("", "state diperbarui"))
    except Exception as exc:
        return f"### Gagal update state\n`{type(exc).__name__}: {exc}`", append_log("", f"update state gagal: {exc}")


def do_run_story_serial(target, limit):
    from autopilot import run_story_serial

    try:
        if STATE["llm"] is None:
            STATE["llm"] = llm_config()
        logs = []

        def progress(message):
            logs.append(log(message))

        final = run_story_serial(CONFIG_PATH, STATE_PATH, STATE["llm"], int(target),
                                 max_calls=int(limit), on_progress=progress)
        report = final.get("last_run_report", {})
        STATE["state"] = final
        logs.append(log("serial selesai"))
        return (f"### Serial selesai\n- cursor: `{final.get('episode_cursor')}`\n"
                f"- panggilan: `{report.get('calls')}/{report.get('max_calls')}`\n"
                f"- alasan: `{report.get('reason')}`", "\n".join(logs))
    except Exception as exc:
        return f"### Autopilot gagal\n`{type(exc).__name__}: {exc}`", append_log("", f"autopilot gagal: {exc}")


# ---------------------------------------------------------------- video

def do_generate_clips(episode, comfy_url, unet, clip, vae, use_gguf):
    try:
        config = load_json(CONFIG_PATH)
        state = load_json(STATE_PATH)
        STATE["state"] = state
        script = state.get("episode_scripts", {}).get(str(int(episode)))
        if not script:
            raise ValueError(f"episode {episode} belum ada naskah; jalankan cerita + update state dulu")
        wan = wan_config()
        manifest = build_shot_manifest({"episode": int(episode), "shots": episodes_to_shots(script, config)}, OUTPUT_DIR)
        logs = []
        STATE["clips"] = generate_episode_clips(
            manifest, comfy_url, wan["width"], wan["height"], wan["fps"],
            unet_name=unet, clip_name=clip, vae_name=vae, use_gguf=bool(use_gguf),
            on_progress=lambda m: logs.append(log(m)),
        )
        logs.append(log(f"{len(STATE['clips'])} clip selesai"))
        return f"### Clip selesai\n- jumlah: `{len(STATE['clips'])}`\n- episode: `{episode}`", "\n".join(logs)
    except Exception as exc:
        return f"### Generate gagal\n`{type(exc).__name__}: {exc}`", append_log("", f"generate gagal: {exc}")


def do_assemble(episode, subtitle, upload):
    try:
        if not STATE["clips"]:
            return "### Belum ada clip\nTekan **Generate clips** dulu.", append_log("", "clip kosong")
        logs = [log(f"gabung {len(STATE['clips'])} clip")]
        target = OUTPUT_DIR / f"episode_{int(episode):03d}.mp4"
        result = assemble_episode(STATE["clips"], target)
        logs.append(log("clip digabung"))
        if subtitle:
            script = STATE["state"].get("episode_scripts", {}).get(str(int(episode)), {})
            result = add_subtitles(result, script)
            logs.append(log("subtitle dibakar"))
        record_video_output(STATE_PATH, STATE["state"], int(episode), result)
        extra = ""
        if upload and s3_enabled():
            info = upload_episode(result, s3_config(), int(episode))
            STATE["state"].setdefault("video_urls", {})[str(int(episode))] = info["url"]
            STATE_PATH.write_text(json.dumps(STATE["state"], ensure_ascii=False, indent=2), encoding="utf-8")
            extra = f"\n- URL: `{info['url']}`"
            logs.append(log(f"upload: {info['url']}"))
        return f"### Episode selesai\n- file: `{result}`{extra}", "\n".join(logs)
    except Exception as exc:
        return f"### Assembly gagal\n`{type(exc).__name__}: {exc}`", append_log("", f"assembly gagal: {exc}")


def do_generate_all(comfy_url, subtitle, upload):
    from autopilot import run_video_serial

    try:
        logs = []
        results = run_video_serial(
            CONFIG_PATH, STATE_PATH, comfy_url, OUTPUT_DIR,
            subtitles=bool(subtitle), upload=bool(upload),
            on_progress=lambda m: logs.append(log(m)),
        )
        logs.append(log("semua episode selesai"))
        listing = "\n".join(f"- `{k}`: `{v}`" for k, v in sorted(results.items()))
        return f"### Selesai\n- episode: `{len(results)}`\n{listing}", "\n".join(logs)
    except Exception as exc:
        return f"### Gagal\n`{type(exc).__name__}: {exc}`", append_log("", f"generate semua gagal: {exc}")


def do_status():
    try:
        state = load_json(STATE_PATH)
    except Exception as exc:
        return f"### State tidak terbaca\n`{exc}`", append_log("", f"state tidak terbaca: {exc}")
    scripts = state.get("episode_scripts", {})
    without_beats = [k for k, v in scripts.items() if not v.get("beats")]
    warn = f"\n\n**Peringatan:** {len(without_beats)} episode tanpa beats: {', '.join(sorted(without_beats)[:10])}" if without_beats else ""
    return (f"### Status pipeline\n- cursor: `{state.get('episode_cursor')}`\n- arc: `{state.get('current_arc')}`\n"
            f"- naskah: `{len(scripts)}` episode\n- video: `{len(state.get('video_outputs', {}))}` episode\n"
            f"- URL S3: `{len(state.get('video_urls', {}))}` episode{warn}",
            append_log("", "status diperbarui"))


def do_list_outputs():
    files = sorted(OUTPUT_DIR.glob("*")) if OUTPUT_DIR.is_dir() else []
    if not files:
        return "### Belum ada output", append_log("", "output kosong")
    lines = [f"- `{f.name}` — {f.stat().st_size / 1048576:.1f} MB" for f in files]
    return "### Output\n" + "\n".join(lines), append_log("", f"{len(files)} file output")


# ---------------------------------------------------------------- UI

def build_app() -> gr.Blocks:
    wan = wan_config()
    with gr.Blocks(title="Dracin Autopilot") as app:
        gr.Markdown("# Dracin Autopilot\nPipeline dracin 100+ episode: cerita, video Wan2.2 GGUF, subtitle, S3.")

        with gr.Row():
            with gr.Column(scale=2):
                with gr.Tab("1. Setup"):
                    gr.Markdown("Siapkan environment, ComfyUI, dan model.")
                    with gr.Row():
                        btn_env_check = gr.Button("Cek environment", variant="secondary")
                        btn_comfy = gr.Button("Cek ComfyUI", variant="secondary")
                        btn_s3 = gr.Button("Cek S3", variant="secondary")
                    btn_setup = gr.Button("Setup lengkap ComfyUI + model", variant="primary")
                    setup_status = gr.Markdown("_belum dijalankan_")

                with gr.Tab("2. Kredensial (.env)"):
                    gr.Markdown("Upload `.env` dari komputer lokal, atau baca yang sudah ada.")
                    env_file_input = gr.File(label="File .env", file_types=[".env", ".txt"], type="filepath")
                    with gr.Row():
                        btn_env_upload = gr.Button("Upload dan pasang .env", variant="primary")
                        btn_env_read = gr.Button("Baca .env", variant="secondary")
                        btn_env_load = gr.Button("Muat kredensial", variant="secondary")
                    env_status = gr.Markdown("_belum ada .env terpasang_")

                with gr.Tab("3. Cerita"):
                    gr.Markdown("Isi parameter cerita. Karakter dalam format JSON array.")
                    with gr.Row():
                        f_lang = gr.Textbox(label="Bahasa", value="id-ID")
                        f_genre = gr.Textbox(label="Genre", value="Drama Fantasi")
                    f_premise = gr.Textbox(label="Sinopsis / alur cerita", lines=4)
                    with gr.Row():
                        f_themes = gr.Textbox(label="Tema (pisahkan koma)")
                        f_tone = gr.Textbox(label="Tone", value="cepat, dramatis, hook kuat")
                        f_target = gr.Number(label="Target episode", value=100, precision=0)
                    f_main = gr.Code(label="Karakter utama (JSON)", language="json", lines=8,
                                     value='[\n  {"name": "Protagonis", "role": "protagonis",\n   "traits": ["tegas"], "goal": "balas dendam",\n   "character_visual_lock": "Pria 25 tahun, rambut hitam panjang"}\n]')
                    f_support = gr.Code(label="Karakter pendukung (JSON)", language="json", lines=6, value="[]")
                    with gr.Row():
                        btn_save_config = gr.Button("Simpan config", variant="primary")
                        f_mode = gr.Dropdown(label="Mode", choices=["arc_outline", "episodes_batch"], value="arc_outline")
                        f_count = gr.Number(label="Episode per panggilan", value=10, precision=0)
                        btn_payload = gr.Button("Buat payload")
                    with gr.Row():
                        btn_run_llm = gr.Button("Jalankan AI", variant="primary")
                        btn_update_state = gr.Button("Update state")
                    with gr.Row():
                        f_limit = gr.Number(label="Batas panggilan LLM", value=max_calls(), precision=0)
                        btn_auto = gr.Button("Otomatis sampai target episode", variant="primary")
                    story_status = gr.Markdown("_belum dijalankan_")

                with gr.Tab("4. Video"):
                    gr.Markdown("Generate clip lewat ComfyUI, gabung, bakar subtitle, upload S3.")
                    with gr.Row():
                        f_comfy = gr.Textbox(label="ComfyUI URL", value=wan["comfy_url"])
                        f_unet = gr.Textbox(label="Model GGUF", value=wan["unet_name"])
                    with gr.Row():
                        f_clip = gr.Textbox(label="Text encoder", value=wan["clip_name"])
                        f_vae = gr.Textbox(label="VAE", value=wan["vae_name"])
                    with gr.Row():
                        f_use_gguf = gr.Checkbox(label="Pakai node GGUF", value=wan["use_gguf"])
                        f_episode = gr.Number(label="Episode", value=1, precision=0)
                        f_subtitle = gr.Checkbox(label="Bakar subtitle", value=True)
                        f_upload = gr.Checkbox(label="Upload ke S3", value=s3_enabled())
                    with gr.Row():
                        btn_clips = gr.Button("Generate clips", variant="primary")
                        btn_assemble = gr.Button("Gabungkan episode")
                        btn_all = gr.Button("Generate semua episode", variant="primary")
                    video_status = gr.Markdown("_belum dijalankan_")

            with gr.Column(scale=1):
                gr.Markdown("### Status")
                btn_status = gr.Button("Refresh status", variant="secondary")
                btn_outputs = gr.Button("Lihat output", variant="secondary")
                status_box = gr.Markdown("_tekan Refresh status_")
                gr.Markdown("### Log")
                log_box = gr.Textbox(label="", lines=22, max_lines=22, interactive=False, show_label=False)

        # --- handler ---
        btn_env_check.click(do_check_env, outputs=[setup_status, log_box])
        btn_comfy.click(do_check_comfy, outputs=[setup_status, log_box])
        btn_s3.click(do_check_s3, outputs=[setup_status, log_box])
        btn_setup.click(do_setup, outputs=[setup_status, log_box])

        btn_env_upload.click(do_upload_env, inputs=[env_file_input], outputs=[env_status, log_box])
        btn_env_read.click(do_read_env, outputs=[env_status, log_box])
        btn_env_load.click(do_load_env, outputs=[env_status, log_box])

        btn_save_config.click(do_save_config,
                              inputs=[f_lang, f_premise, f_genre, f_themes, f_tone, f_target, f_main, f_support],
                              outputs=[story_status, log_box])
        btn_payload.click(do_make_payload, inputs=[f_mode, f_count], outputs=[story_status, log_box])
        btn_run_llm.click(do_run_llm, outputs=[story_status, log_box])
        btn_update_state.click(do_update_state, outputs=[story_status, log_box])
        btn_auto.click(do_run_story_serial, inputs=[f_target, f_limit], outputs=[story_status, log_box])

        btn_clips.click(do_generate_clips,
                        inputs=[f_episode, f_comfy, f_unet, f_clip, f_vae, f_use_gguf],
                        outputs=[video_status, log_box])
        btn_assemble.click(do_assemble, inputs=[f_episode, f_subtitle, f_upload], outputs=[video_status, log_box])
        btn_all.click(do_generate_all, inputs=[f_comfy, f_subtitle, f_upload], outputs=[video_status, log_box])

        btn_status.click(do_status, outputs=[status_box, log_box])
        btn_outputs.click(do_list_outputs, outputs=[status_box, log_box])

    return app

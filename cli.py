"""Entry point `dracin`: jalankan Gradio UI, ComfyUI, dan setup dalam satu perintah."""
from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from settings import env_file, wan_config
from ui_server import launch_ui, public_host, ui_url

COMFY_READY_TIMEOUT = 300
COMFY_POLL = 5


def info(message: str) -> None:
    print(f"[dracin] {message}", flush=True)


def comfy_running(url: str) -> bool:
    from comfy_client import check_server

    try:
        check_server(url)
        return True
    except Exception:
        return False


def start_comfy(comfy_dir: Path, port: int = 8188) -> subprocess.Popen | None:
    """Jalankan ComfyUI di background kalau belum jalan."""
    main_py = comfy_dir / "main.py"
    if not main_py.is_file():
        info(f"ComfyUI tidak ditemukan di {comfy_dir}; lewati (pakai COMFY_URL yang ada)")
        return None

    process = subprocess.Popen(
        [sys.executable, str(main_py), "--listen", "0.0.0.0", "--port", str(port)],
        cwd=str(comfy_dir),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )
    info(f"ComfyUI dijalankan (pid {process.pid}), menunggu siap...")
    deadline = time.time() + COMFY_READY_TIMEOUT
    url = f"http://127.0.0.1:{port}"
    while time.time() < deadline:
        if process.poll() is not None:
            info("ComfyUI berhenti sendiri; cek log manual")
            return None
        if comfy_running(url):
            info(f"ComfyUI siap di {url}")
            return process
        time.sleep(COMFY_POLL)
    info(f"ComfyUI belum siap setelah {COMFY_READY_TIMEOUT}s; UI tetap dijalankan")
    return process


def ensure_env() -> None:
    path = Path(env_file())
    if path.is_file():
        info(f".env ditemukan: {path}")
        return
    example = Path(".env.example")
    if example.is_file():
        shutil.copyfile(example, path)
        info(f".env dibuat dari .env.example: {path} (isi kredensialnya lewat UI atau nano)")
    else:
        path.write_text("LLM_ENDPOINT=\nLLM_MODEL=\nLLM_API_KEY=\n", encoding="utf-8")
        info(f".env dibuat kosong: {path}")


def main() -> int:
    parser = argparse.ArgumentParser(prog="dracin", description="Jalankan pipeline dracin (Gradio UI + ComfyUI)")
    parser.add_argument("--port", type=int, default=7860, help="port UI Gradio")
    parser.add_argument("--comfy-port", type=int, default=8188, help="port ComfyUI")
    parser.add_argument("--no-comfy", action="store_true", help="jangan jalankan ComfyUI sendiri")
    parser.add_argument("--share", action="store_true", help="pakai link publik Gradio")
    parser.add_argument("--setup", action="store_true", help="jalankan setup ComfyUI + model dulu")
    parser.add_argument("--host", default=None, help="host yang dipakai di URL yang ditampilkan")
    args = parser.parse_args()

    if not shutil.which("nano"):
        info("peringatan: nano tidak ada di PATH; edit .env lewat UI upload atau editor lain")

    ensure_env()

    if args.setup:
        from setup_pipeline import setup_comfy

        info("setup ComfyUI + model...")
        setup_comfy(on_step=info)

    comfy_process = None
    if not args.no_comfy:
        comfy_dir = Path(wan_config()["comfy_dir"])
        if comfy_running(f"http://127.0.0.1:{args.comfy_port}"):
            info(f"ComfyUI sudah jalan di port {args.comfy_port}")
        else:
            comfy_process = start_comfy(comfy_dir, args.comfy_port)

    host = args.host or public_host()
    info(f"UI akan tersedia di: {ui_url(args.port, host)}")
    info(f"ComfyUI: http://{host}:{args.comfy_port}")
    info("tekan Ctrl+C untuk berhenti")

    def shutdown(*_):
        info("berhenti...")
        if comfy_process and comfy_process.poll() is None:
            comfy_process.terminate()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    from app_gradio import build_app

    app = build_app()
    try:
        launch_ui(app, port=args.port, share=args.share)
    finally:
        if comfy_process and comfy_process.poll() is None:
            comfy_process.terminate()
    return 0


if __name__ == "__main__":
    sys.exit(main())

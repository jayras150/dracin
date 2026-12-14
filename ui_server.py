"""Deteksi URL publik instance dan jalankan Gradio."""
from __future__ import annotations

import os
import socket
import subprocess


def public_host() -> str:
    """Tebak IP/host publik instance.

    Vast.ai menyediakan VAST_PUBLIC_IPADDR / PUBLIC_IPADDR. Kalau tidak ada,
    dipakai IP container, lalu fallback ke localhost.
    """
    for key in ("VAST_PUBLIC_IPADDR", "PUBLIC_IPADDR", "PUBLIC_IP"):
        value = (os.environ.get(key) or "").strip()
        if value:
            return value
    try:
        output = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=10).stdout.split()
        for candidate in output:
            if not candidate.startswith("127."):
                return candidate
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return "127.0.0.1"


def ui_url(port: int, host: str | None = None) -> str:
    return f"http://{host or public_host()}:{port}"


def launch_ui(app, port: int = 7860, host: str | None = None, share: bool = False, quiet: bool = False):
    """Jalankan Gradio dan kembalikan URL-nya.

    Gradio 6 memindahkan `theme` dari Blocks() ke launch(), jadi parameter ini
    disesuaikan dengan versi yang terpasang.
    """
    bind = host or "0.0.0.0"
    kwargs = {"server_name": bind, "server_port": port, "share": share, "quiet": quiet}
    try:
        import gradio as gr
        if int(gr.__version__.split(".")[0]) >= 6:
            kwargs["theme"] = gr.themes.Soft()
    except (ImportError, ValueError, AttributeError):
        pass
    app.launch(**kwargs)
    return ui_url(port)

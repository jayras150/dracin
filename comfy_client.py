"""Client ComfyUI: upload gambar, queue workflow, tunggu selesai, ambil video."""
from __future__ import annotations

import json
import mimetypes
import time
import uuid
from pathlib import Path
from typing import Any
from urllib import error, request

POLL_INTERVAL = 3.0
UPLOAD_TIMEOUT = 300


def _post_json(url: str, payload: dict[str, Any], timeout: float) -> dict[str, Any]:
    data = json.dumps(payload).encode()
    req = request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with request.urlopen(req, timeout=timeout) as response:
            body = response.read()
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "ignore")[:500]
        raise RuntimeError(f"ComfyUI menolak request ({exc.code}): {detail}") from exc
    except (error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"ComfyUI tidak bisa dihubungi: {type(exc).__name__}") from exc
    return json.loads(body) if body else {}


def _get_json(url: str, timeout: float = 60) -> dict[str, Any]:
    try:
        with request.urlopen(url, timeout=timeout) as response:
            return json.loads(response.read() or b"{}")
    except error.HTTPError as exc:
        raise RuntimeError(f"ComfyUI GET gagal ({exc.code})") from exc
    except (error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"ComfyUI tidak bisa dihubungi: {type(exc).__name__}") from exc


def check_server(base_url: str) -> dict[str, Any]:
    """Verifikasi server hidup dan node kustom GGUF tersedia."""
    base = base_url.rstrip("/")
    stats = _get_json(f"{base}/system_stats")
    info = _get_json(f"{base}/object_info")
    names = set(info)
    return {
        "version": (stats.get("system", {}) or {}).get("comfyui_version", "tidak diketahui"),
        "gguf": "UnetLoaderGGUF" in names,
        "wan": "Wan22ImageToVideoLatent" in names,
        "nodes": len(names),
    }


def upload_image(base_url: str, path: str | Path, subfolder: str = "", overwrite: bool = True) -> str:
    """Upload gambar referensi; kembalikan nama file di dalam ComfyUI."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(source)
    boundary = uuid.uuid4().hex
    parts = bytearray()
    for key, value in (("subfolder", subfolder), ("overwrite", "true" if overwrite else "false")):
        parts.extend(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode())
    content_type = mimetypes.guess_type(source.name)[0] or "application/octet-stream"
    parts.extend(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{source.name}\"\r\n"
        f"Content-Type: {content_type}\r\n\r\n".encode()
    )
    parts.extend(source.read_bytes())
    parts.extend(f"\r\n--{boundary}--\r\n".encode())

    url = base_url.rstrip("/") + "/upload/image"
    req = request.Request(url, data=bytes(parts), headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, method="POST")
    try:
        with request.urlopen(req, timeout=UPLOAD_TIMEOUT) as response:
            result = json.loads(response.read())
    except (error.HTTPError, error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"upload gambar gagal: {type(exc).__name__}") from exc
    name = result.get("name")
    if not name:
        raise RuntimeError(f"respons upload tanpa nama file: {result}")
    if result.get("subfolder"):
        return f"{result['subfolder']}/{name}"
    return name


def queue_prompt(base_url: str, workflow: dict[str, Any], client_id: str | None = None) -> str:
    """Kirim workflow ke /prompt; kembalikan prompt_id."""
    payload = {"prompt": workflow, "client_id": client_id or uuid.uuid4().hex}
    result = _post_json(base_url.rstrip("/") + "/prompt", payload, timeout=120)
    prompt_id = result.get("prompt_id")
    if not prompt_id:
        raise RuntimeError(f"ComfyUI tidak mengembalikan prompt_id: {json.dumps(result)[:300]}")
    return prompt_id


def wait_for_prompt(base_url: str, prompt_id: str, timeout: float = 3600, on_progress=None) -> dict[str, Any]:
    """Tunggu prompt selesai; kembalikan entri history-nya."""
    base = base_url.rstrip("/")
    deadline = time.time() + timeout
    while time.time() < deadline:
        history = _get_json(f"{base}/history/{prompt_id}")
        entry = history.get(prompt_id)
        if entry:
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError(f"ComfyUI gagal menjalankan workflow: {json.dumps(status.get('messages', []))[:500]}")
            if entry.get("outputs"):
                return entry
        if on_progress:
            on_progress("menunggu ComfyUI...")
        time.sleep(POLL_INTERVAL)
    raise RuntimeError(f"ComfyUI timeout setelah {timeout}s (prompt {prompt_id})")


def _collect_videos(entry: dict[str, Any]) -> list[dict[str, Any]]:
    videos = []
    for node_output in (entry.get("outputs") or {}).values():
        for item in node_output.get("videos") or []:
            videos.append(item)
        for item in node_output.get("gifs") or []:  # sebagian versi ComfyUI memakai 'gifs'
            videos.append(item)
    return videos


def fetch_video(base_url: str, entry: dict[str, Any], destination: str | Path, timeout: float = 900) -> Path:
    """Unduh video hasil dari /view ke path tujuan."""
    videos = _collect_videos(entry)
    if not videos:
        raise RuntimeError("tidak ada video di output ComfyUI")
    item = videos[0]
    query = f"filename={item['filename']}&subfolder={item.get('subfolder', '')}&type={item.get('type', 'output')}"
    url = base_url.rstrip("/") + "/view?" + query
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with request.urlopen(url, timeout=timeout) as response:
            target.write_bytes(response.read())
    except (error.HTTPError, error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"unduh video gagal: {type(exc).__name__}") from exc
    if target.stat().st_size == 0:
        raise RuntimeError(f"video hasil kosong: {target}")
    return target


def generate(
    base_url: str,
    workflow: dict[str, Any],
    destination: str | Path,
    timeout: float = 3600,
    on_progress=None,
) -> Path:
    """Queue, tunggu, lalu unduh video."""
    prompt_id = queue_prompt(base_url, workflow)
    if on_progress:
        on_progress(f"prompt {prompt_id} masuk antrean")
    entry = wait_for_prompt(base_url, prompt_id, timeout, on_progress)
    return fetch_video(base_url, entry, destination)

"""Self-check alur ComfyUI: workflow, client, dan integrasi video_pipeline."""
import json
import subprocess
import tempfile
from pathlib import Path

from comfy_workflow import build_workflow

# --- workflow ---
workflow = build_workflow(prompt="Protagonis berdiri di tengah hujan", image_name="ref.png", seed=42)
assert workflow["37"]["class_type"] == "UnetLoaderGGUF"
assert workflow["37"]["inputs"]["unet_name"].endswith("Q8_0.gguf")
assert workflow["3"]["inputs"]["seed"] == 42
assert workflow["55"]["inputs"]["length"] == 121
assert workflow["55"]["inputs"]["start_image"] == ["56", 0]
assert workflow["58"]["class_type"] == "SaveVideo"

# text-to-video: tanpa gambar
t2v = build_workflow(prompt="pemandangan gunung")
assert "56" not in t2v and "start_image" not in t2v["55"]["inputs"]

# non-GGUF memakai loader bawaan
plain = build_workflow(prompt="x", use_gguf=False)
assert plain["37"]["class_type"] == "UNETLoader"
assert plain["37"]["inputs"]["weight_dtype"] == "default"

# validasi parameter
for bad, label in [
    ({"prompt": "x", "frames": 120}, "frames bukan 4n+1"),
    ({"prompt": "x", "width": 1000}, "width bukan kelipatan 32"),
    ({"prompt": "   "}, "prompt kosong"),
]:
    try:
        build_workflow(**bad)
        raise AssertionError(f"tidak ditolak: {label}")
    except ValueError:
        pass

# --- client dengan server tiruan ---
import comfy_client

posted = {}
history_calls = []


class FakeResponse:
    def __init__(self, body):
        self._body = body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def fake_urlopen(req, timeout=None):
    url = req.full_url if hasattr(req, "full_url") else str(req)
    if url.endswith("/prompt"):
        posted["prompt"] = json.loads(req.data)
        return FakeResponse(json.dumps({"prompt_id": "abc123"}).encode())
    if "/history/" in url:
        history_calls.append(url)
        return FakeResponse(json.dumps({"abc123": {"outputs": {"58": {"videos": [{"filename": "out.mp4", "subfolder": "dracin", "type": "output"}]}}}}).encode())
    if "/view?" in url:
        posted["view_url"] = url
        return FakeResponse(b"fake-mp4-bytes")
    if url.endswith("/upload/image"):
        return FakeResponse(json.dumps({"name": "ref.png", "subfolder": ""}).encode())
    if url.endswith("/system_stats"):
        return FakeResponse(json.dumps({"system": {"comfyui_version": "0.3.99"}}).encode())
    if url.endswith("/object_info"):
        return FakeResponse(json.dumps({"UnetLoaderGGUF": {}, "Wan22ImageToVideoLatent": {}, "KSampler": {}}).encode())
    raise AssertionError(f"URL tak terduga: {url}")


comfy_client.request.urlopen = fake_urlopen

with tempfile.TemporaryDirectory() as directory:
    directory = Path(directory)

    # check_server
    info = comfy_client.check_server("http://fake:8188")
    assert info["gguf"] is True and info["wan"] is True and info["nodes"] == 3

    # upload
    image = directory / "ref.png"
    image.write_bytes(b"png")
    assert comfy_client.upload_image("http://fake:8188", image) == "ref.png"

    # queue + wait + fetch
    prompt_id = comfy_client.queue_prompt("http://fake:8188", workflow)
    assert prompt_id == "abc123"
    assert posted["prompt"]["prompt"]["37"]["class_type"] == "UnetLoaderGGUF"

    entry = comfy_client.wait_for_prompt("http://fake:8188", prompt_id, timeout=10)
    target = comfy_client.fetch_video("http://fake:8188", entry, directory / "out.mp4")
    assert target.read_bytes() == b"fake-mp4-bytes"
    assert "subfolder=dracin" in posted["view_url"]

    # --- integrasi video_pipeline ---
    import video_pipeline

    original = video_pipeline.comfy_generate
    video_pipeline.comfy_generate = lambda url, wf, dest, timeout=3600, on_progress=None: Path(dest).write_bytes(b"x" * 2048) or Path(dest)

    # probe harus menolak byte palsu
    shot = {"shot": 1, "prompt": "adegan", "frame_num": 121, "sample_steps": 20, "guidance_scale": 5.0, "seed": 7, "output": str(directory / "shot_001.mp4")}
    try:
        video_pipeline.generate_shot_clip(shot, "http://fake:8188", retries=0)
        raise AssertionError("probe seharusnya menolak video palsu")
    except RuntimeError as exc:
        assert "ffprobe" in str(exc) or "video" in str(exc).lower()

    # frame_num tidak 4n+1 ditolak sebelum menyentuh server
    try:
        video_pipeline.generate_shot_clip({**shot, "frame_num": 120}, "http://fake:8188")
        raise AssertionError("frame_num 120 seharusnya ditolak")
    except ValueError:
        pass

    video_pipeline.comfy_generate = original

print("comfy self-check passed")

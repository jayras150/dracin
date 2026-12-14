"""Unduh tiga file model Wan2.2 ke folder ComfyUI (dipakai saat build Docker)."""
import os
import shutil
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download

COMFY = Path(os.environ.get("COMFY_DIR", "/opt/ComfyUI"))

TARGETS = [
    ("unet", "QuantStack/Wan2.2-TI2V-5B-GGUF", "Wan2.2-TI2V-5B-Q8_0.gguf"),
    ("text_encoders", "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
     "split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
    ("vae", "Comfy-Org/Wan_2.2_ComfyUI_Repackaged", "split_files/vae/wan2.2_vae.safetensors"),
]

failed = []
for folder, repo, filename in TARGETS:
    local_name = Path(filename).name
    destination = COMFY / "models" / folder / local_name
    if destination.is_file() and destination.stat().st_size > 0:
        print(f"{folder}/{local_name}: sudah ada, dilewati")
        continue
    print(f"unduh {repo} :: {filename}")
    try:
        downloaded = Path(hf_hub_download(repo_id=repo, filename=filename))
    except Exception as exc:
        print(f"GAGAL unduh {filename}: {type(exc).__name__}: {exc}", file=sys.stderr)
        failed.append(filename)
        continue
    destination.parent.mkdir(parents=True, exist_ok=True)
    if downloaded != destination:
        shutil.move(str(downloaded), destination)
    size = destination.stat().st_size / 1073741824
    print(f"  -> {destination} ({size:.2f} GB)")

if failed:
    print(f"gagal: {', '.join(failed)}", file=sys.stderr)
    sys.exit(1)
print("semua model terunduh")

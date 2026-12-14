"""Pastikan file model ComfyUI tersedia (dipakai saat build Docker).

Kalau BAKE_MODEL=false, model belum ada dan itu wajar: hanya dilaporkan,
build tidak digagalkan.
"""
import os
import sys
from pathlib import Path

comfy = Path(os.environ.get("COMFY_DIR", "/opt/ComfyUI"))
bake = os.environ.get("BAKE_MODEL", "true").lower() == "true"

required = {
    "unet": os.environ.get("WAN_UNET", "Wan2.2-TI2V-5B-Q8_0.gguf"),
    "text_encoders": os.environ.get("WAN_CLIP", "umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
    "vae": os.environ.get("WAN_VAE", "wan2.2_vae.safetensors"),
}

missing = []
for folder, name in required.items():
    path = comfy / "models" / folder / name
    ok = path.is_file() and path.stat().st_size > 0
    size = f"{path.stat().st_size / 1073741824:.2f} GB" if path.is_file() else "-"
    print(f"{folder:14} {name:48} {'ada' if ok else 'TIDAK ADA':9} {size}")
    if not ok:
        missing.append(f"{folder}/{name}")

if missing and bake:
    print(f"model hilang padahal BAKE_MODEL=true: {', '.join(missing)}", file=sys.stderr)
    sys.exit(1)
if missing:
    print("model belum ada (BAKE_MODEL=false); unduh saat runtime lewat setup_comfy()")
else:
    print("semua model tersedia")

"""Unduh tiga file model Wan2.2 ke folder ComfyUI (dipakai saat build Docker).

Catatan penting: hf_hub_download TANPA local_dir mengembalikan symlink ke cache
HF. Memindahkan symlink itu dengan shutil.move merusak target relatifnya,
sehingga file tujuan tidak bisa dibaca. Karena itu dipakai local_dir.

local_dir diarahkan LANGSUNG ke folder ComfyUI, bukan ke staging, supaya file
tidak pernah disalin dua kali (puncak pemakaian disk hemat ~12,6 GB).
"""
import os
import shutil
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download

COMFY = Path(os.environ.get("COMFY_DIR", "/opt/ComfyUI"))

# (folder ComfyUI, repo, path di repo)
TARGETS = [
    ("unet", "QuantStack/Wan2.2-TI2V-5B-GGUF", "Wan2.2-TI2V-5B-Q8_0.gguf"),
    ("text_encoders", "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
     "split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
    ("vae", "Comfy-Org/Wan_2.2_ComfyUI_Repackaged", "split_files/vae/wan2.2_vae.safetensors"),
]


def fetch(repo: str, filename: str, folder: str, comfy: Path | None = None) -> Path:
    """Unduh satu file langsung ke folder ComfyUI; kembalikan path akhirnya."""
    base = comfy or COMFY
    destination = base / "models" / folder / Path(filename).name
    if destination.is_file() and destination.stat().st_size > 0:
        print(f"{folder}/{destination.name}: sudah ada, dilewati")
        return destination

    print(f"unduh {repo} :: {filename}")
    local_dir = base / "models" / folder
    local_dir.mkdir(parents=True, exist_ok=True)
    downloaded = Path(hf_hub_download(repo_id=repo, filename=filename, local_dir=str(local_dir)))

    # local_dir mempertahankan struktur repo, jadi file bisa berada di subfolder.
    if downloaded != destination and downloaded.is_file():
        shutil.move(str(downloaded), destination)

    if not destination.is_file() or destination.stat().st_size == 0:
        raise RuntimeError(f"file tujuan tidak valid: {destination}")
    print(f"  -> {destination} ({destination.stat().st_size / 1073741824:.2f} GB)")
    return destination


def main() -> int:
    failed = []
    for folder, repo, filename in TARGETS:
        try:
            fetch(repo, filename, folder)
        except Exception as exc:
            print(f"GAGAL {filename}: {type(exc).__name__}: {exc}", file=sys.stderr)
            failed.append(filename)

    if failed:
        print(f"gagal: {', '.join(failed)}", file=sys.stderr)
        return 1
    print("semua model terunduh")
    return 0


if __name__ == "__main__":
    sys.exit(main())

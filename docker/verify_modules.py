"""Pastikan modul wajib bisa diimpor (dipakai saat build Docker)."""
import importlib.util as util
import sys

REQUIRED = ("torch", "gguf", "transformers", "einops", "safetensors", "av", "PIL")
OPTIONAL = ("torchvision", "boto3", "ipywidgets", "huggingface_hub", "jupyterlab")

missing = [name for name in REQUIRED if util.find_spec(name) is None]
for name in REQUIRED + OPTIONAL:
    state = "ada" if util.find_spec(name) else "tidak ada"
    print(f"{name:16} {state}")

if missing:
    print(f"modul wajib hilang: {', '.join(missing)}", file=sys.stderr)
    sys.exit(1)
print("semua modul wajib tersedia")

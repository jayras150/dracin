"""Saring requirements ComfyUI: buang torch/torchvision agar tidak menimpa versi CUDA."""
import sys
from pathlib import Path

SKIP = {"torch", "torchvision", "torchaudio"}


def package_name(line: str) -> str:
    value = line.split("#", 1)[0].strip()
    for separator in ("==", ">=", "<=", "~=", "!=", ">", "<", "[", ";", " "):
        value = value.split(separator, 1)[0]
    return value.strip().lower().replace("_", "-")


source = Path(sys.argv[1])
target = Path(sys.argv[2])
kept, skipped = [], []
for line in source.read_text(encoding="utf-8").splitlines():
    name = package_name(line)
    if name and name in SKIP:
        skipped.append(name)
        continue
    kept.append(line)

target.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("dilewati:", sorted(set(skipped)) or "tidak ada")
print("baris tersisa:", len(kept))

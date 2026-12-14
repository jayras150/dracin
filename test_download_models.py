"""Self-check docker/download_models.py.

Bug yang dicegah: hf_hub_download tanpa local_dir mengembalikan symlink ke cache
HF. shutil.move pada symlink memindahkan symlink itu, target relatifnya rusak,
dan stat() gagal dengan FileNotFoundError saat build Docker.

Juga dipastikan file diunduh langsung ke folder tujuan (tanpa staging) supaya
tidak ada penyalinan ganda yang menghabiskan disk runner.
"""
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path

MODULE = Path(__file__).with_name("docker") / "download_models.py"


def load_module(fake_download):
    spec = importlib.util.spec_from_file_location("download_models_test", MODULE)
    module = importlib.util.module_from_spec(spec)
    sys.modules["download_models_test"] = module
    import huggingface_hub
    original = huggingface_hub.hf_hub_download
    huggingface_hub.hf_hub_download = fake_download
    try:
        spec.loader.exec_module(module)
    finally:
        huggingface_hub.hf_hub_download = original
    return module


def make_symlink(target: Path, link: Path) -> bool:
    try:
        os.symlink(target, link)
        return True
    except (OSError, NotImplementedError):
        return False


with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    blob = root / "blob.bin"
    blob.write_bytes(b"y" * 4096)
    comfy = root / "comfy"
    calls = []

    def fake_download(repo_id, filename, local_dir=None):
        calls.append({"filename": filename, "local_dir": local_dir})
        if local_dir:
            # tiru HF: local_dir menghasilkan file asli, struktur repo dipertahankan
            target = Path(local_dir) / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(blob, target)
            return str(target)
        # tanpa local_dir: symlink ke cache (perilaku Linux yang memicu bug)
        snapshot = root / "cache" / "snapshots" / "sha"
        snapshot.mkdir(parents=True, exist_ok=True)
        link = snapshot / Path(filename).name
        if not make_symlink(blob, link):
            shutil.copyfile(blob, link)
        return str(link)

    module = load_module(fake_download)

    # kasus 1: file di akar repo (tanpa subfolder)
    path = module.fetch("fake/repo", "model.gguf", "unet", comfy)
    assert path.is_file(), "file tujuan harus ada"
    assert not path.is_symlink(), "file tujuan tidak boleh symlink"
    assert path.stat().st_size == 4096, f"ukuran salah: {path.stat().st_size}"
    assert path.parent == comfy / "models" / "unet", f"folder salah: {path.parent}"
    print("kasus 1 (akar repo): file asli di folder unet OK")

    # kasus 2: file di subfolder repo (text encoder, VAE)
    path2 = module.fetch("fake/repo", "split_files/vae/wan2.2_vae.safetensors", "vae", comfy)
    assert path2.is_file() and not path2.is_symlink()
    assert path2.name == "wan2.2_vae.safetensors"
    assert path2.parent == comfy / "models" / "vae"
    print("kasus 2 (subfolder repo): file dipindah ke folder vae OK")

    # semua unduhan harus memakai local_dir (tanpa staging = tanpa salinan ganda)
    assert all(call["local_dir"] for call in calls), f"ada unduhan tanpa local_dir: {calls}"
    print("semua unduhan memakai local_dir (tanpa staging) OK")

    # idempoten: file sudah ada -> tidak ada unduhan baru
    before = len(calls)
    module.fetch("fake/repo", "model.gguf", "unet", comfy)
    module.fetch("fake/repo", "split_files/vae/wan2.2_vae.safetensors", "vae", comfy)
    assert len(calls) == before, f"unduhan ulang tidak dilewati: {calls[before:]}"
    print("unduhan ulang dilewati OK")

    # main() harus mengembalikan 0 saat semua berhasil
    module.COMFY = comfy
    module.TARGETS = [("unet", "fake/repo", "model.gguf")]
    assert module.main() == 0
    print("main() mengembalikan 0 saat berhasil OK")

    # main() harus mengembalikan 1 saat gagal
    def failing_download(repo_id, filename, local_dir=None):
        raise RuntimeError("jaringan mati")

    module.hf_hub_download = failing_download
    module.TARGETS = [("unet", "fake/repo", "gagal.gguf")]
    assert module.main() == 1
    print("main() mengembalikan 1 saat gagal OK")

print("download_models self-check passed")

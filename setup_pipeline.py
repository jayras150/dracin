"""Setup otomatis environment Wan2.2 untuk JupyterLab/Vast.ai."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

WAN_REPO_URL = "https://github.com/Wan-Video/Wan2.2"
WAN_MODEL_ID = "Wan-AI/Wan2.2-TI2V-5B"
SETUP_TIMEOUT = 7200
MODEL_MARKERS = ("config.json", "model_index.json", "diffusion_pytorch_model.safetensors")

# Paket yang butuh torch saat proses build; dipasang terpisah setelah torch siap.
TORCH_BUILD_PACKAGES = ("flash_attn", "flash-attn", "xformers", "apex", "bitsandbytes", "deepspeed")
# Torch dipasang sendiri dengan index CUDA yang benar, jadi baris ini disaring dari requirements.
TORCH_PROVIDED_PACKAGES = ("torch", "torchvision", "torchaudio")
# Modul minimum yang harus bisa diimpor agar Wan2.2 bisa jalan.
REQUIRED_MODULES = ("torch", "diffusers", "transformers", "einops", "ftfy")


def _run(command: list[str], timeout: int = SETUP_TIMEOUT, cwd: str | Path | None = None) -> str:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    except FileNotFoundError as exc:
        raise RuntimeError(f"binary tidak ditemukan: {command[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"timeout setelah {timeout}s: {' '.join(command[:3])}") from exc
    if result.returncode:
        raise RuntimeError(f"gagal ({' '.join(command[:3])}): {result.stderr[-500:]}")
    return result.stdout


def workspace_root() -> Path:
    for candidate in ("/workspace", str(Path.home())):
        if Path(candidate).is_dir():
            return Path(candidate)
    return Path.cwd()


def _model_ready(path: Path) -> bool:
    if not path.is_dir():
        return False
    if any((path / marker).is_file() for marker in MODEL_MARKERS):
        return True
    return any(path.glob("*.safetensors")) or any(path.glob("*.pth"))


def detect_paths(root: str | Path | None = None) -> dict:
    """Tebak lokasi repo dan checkpoint tanpa input manual."""
    base = Path(root) if root else workspace_root()
    repo = next((p for p in (base / "Wan2.2", Path.cwd() / "Wan2.2") if (p / "generate.py").is_file()), None)
    ckpt = next((p for p in (base / "Wan2.2-TI2V-5B", Path.cwd() / "Wan2.2-TI2V-5B") if _model_ready(p)), None)
    return {
        "repo": str(repo or base / "Wan2.2"),
        "ckpt": str(ckpt or base / "Wan2.2-TI2V-5B"),
        "repo_ready": repo is not None,
        "ckpt_ready": ckpt is not None,
    }


def check_environment() -> dict:
    """Status environment untuk ditampilkan di UI."""
    paths = detect_paths()
    info = {
        "python": sys.version.split()[0],
        "ffmpeg": shutil.which("ffmpeg") or "TIDAK ADA",
        "ffprobe": shutil.which("ffprobe") or "TIDAK ADA",
        "git": shutil.which("git") or "TIDAK ADA",
        "repo": paths["repo"] if paths["repo_ready"] else "belum ada",
        "ckpt": paths["ckpt"] if paths["ckpt_ready"] else "belum ada",
        "gpu": "tidak terdeteksi",
    }
    if shutil.which("nvidia-smi"):
        try:
            info["gpu"] = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], timeout=60).strip()
        except RuntimeError as exc:
            info["gpu"] = f"gagal query: {exc}"
    return info


def clone_wan_repo(target: str | Path) -> Path:
    target = Path(target)
    if (target / "generate.py").is_file():
        return target
    if shutil.which("git") is None:
        raise RuntimeError("git tidak tersedia. Install git dulu.")
    target.parent.mkdir(parents=True, exist_ok=True)
    _run(["git", "clone", "--depth", "1", WAN_REPO_URL, str(target)])
    if not (target / "generate.py").is_file():
        raise RuntimeError(f"clone selesai tapi generate.py tidak ada di {target}")
    return target


def _package_name(line: str) -> str:
    """Ambil nama paket dari satu baris requirements (tanpa versi, marker, atau komentar)."""
    value = line.split("#", 1)[0].strip()
    for separator in ("==", ">=", "<=", "~=", "!=", ">", "<", "[", ";", " "):
        value = value.split(separator, 1)[0]
    return value.strip().lower().replace("_", "-")


def filter_requirements(requirements: str | Path, output: str | Path) -> dict:
    """Buang paket berat yang harus dipasang khusus, tulis requirements bersih."""
    source = Path(requirements)
    lines = source.read_text(encoding="utf-8").splitlines()
    kept, skipped = [], []
    for line in lines:
        name = _package_name(line)
        if name and name in {p.replace("_", "-") for p in TORCH_BUILD_PACKAGES + TORCH_PROVIDED_PACKAGES}:
            skipped.append(name)
            continue
        kept.append(line)
    target = Path(output)
    target.write_text("\n".join(kept) + "\n", encoding="utf-8")
    return {"kept": len(kept), "skipped": sorted(set(skipped))}


def install_torch(cuda: str = "cu124", on_step=None) -> str:
    """Pasang torch dengan index CUDA yang benar sebelum paket lain dibangun."""
    if on_step:
        on_step(f"install torch ({cuda})")
    return _run([sys.executable, "-m", "pip", "install", "-q",
                 "--index-url", f"https://download.pytorch.org/whl/{cuda}", "torch", "torchvision"])


def install_wan_deps(repo: str | Path, cuda: str = "cu124", on_step=None) -> dict:
    """Pasang dependency Wan2.2 dengan urutan yang benar: torch dulu, lalu sisanya."""
    repo = Path(repo)
    requirements = repo / "requirements.txt"
    if not requirements.is_file():
        raise RuntimeError(f"requirements.txt tidak ada di {repo}")

    filtered = repo / "requirements.dracin.txt"
    info = filter_requirements(requirements, filtered)
    if on_step:
        on_step(f"requirements disaring, dilewati: {', '.join(info['skipped']) or 'tidak ada'}")

    install_torch(cuda, on_step)
    _run([sys.executable, "-m", "pip", "install", "-q", "-r", str(filtered)])
    info["missing"] = missing_modules()
    return info


def install_flash_attn(on_step=None) -> str:
    """Coba pasang flash_attn; gagal tidak fatal karena Wan2.2 jalan tanpa itu."""
    if on_step:
        on_step("coba install flash_attn (opsional)")
    try:
        return _run([sys.executable, "-m", "pip", "install", "-q", "flash_attn",
                     "--no-build-isolation"])
    except RuntimeError as exc:
        if on_step:
            on_step(f"flash_attn dilewati: {str(exc)[:200]}")
        return ""


def missing_modules() -> list[str]:
    """Modul wajib yang belum bisa diimpor di environment ini."""
    import importlib.util
    return [name for name in REQUIRED_MODULES if importlib.util.find_spec(name) is None]


def download_wan_model(target: str | Path, model_id: str = WAN_MODEL_ID) -> Path:
    target = Path(target)
    if _model_ready(target):
        return target
    target.mkdir(parents=True, exist_ok=True)
    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        _run([sys.executable, "-m", "pip", "install", "-q", "huggingface_hub"])
        from huggingface_hub import snapshot_download
    snapshot_download(repo_id=model_id, local_dir=str(target))
    if not _model_ready(target):
        raise RuntimeError(f"download selesai tapi checkpoint tidak terdeteksi di {target}")
    return target


def setup_all(root: str | Path | None = None, cuda: str = "cu124", on_step=None) -> dict:
    """Jalankan seluruh setup berurutan; dipakai tombol 'Setup lengkap'."""
    base = Path(root) if root else workspace_root()
    repo = base / "Wan2.2"

    if on_step:
        on_step("clone repo Wan2.2")
    clone_wan_repo(repo)

    deps = install_wan_deps(repo, cuda, on_step)
    install_flash_attn(on_step)

    if on_step:
        on_step("download model")
    download_wan_model(base / "Wan2.2-TI2V-5B")

    missing = missing_modules()
    if missing:
        raise RuntimeError(f"dependency belum lengkap: {', '.join(missing)}")
    if on_step:
        on_step("setup selesai, semua modul wajib tersedia")

    paths = detect_paths(base)
    paths["deps"] = deps
    return paths

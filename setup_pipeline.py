"""Setup ComfyUI + node GGUF + model Wan2.2 TI2V-5B untuk JupyterLab/Vast.ai."""
from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

COMFY_REPO_URL = "https://github.com/comfyanonymous/ComfyUI"
GGUF_NODE_URL = "https://github.com/city96/ComfyUI-GGUF"
SETUP_TIMEOUT = 7200

GGUF_REPO = "QuantStack/Wan2.2-TI2V-5B-GGUF"
GGUF_FILE = "Wan2.2-TI2V-5B-Q8_0.gguf"
TEXT_ENCODER_REPO = "Comfy-Org/Wan_2.2_ComfyUI_Repackaged"
TEXT_ENCODER_FILE = "split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"
VAE_REPO = "Comfy-Org/Wan_2.2_ComfyUI_Repackaged"
VAE_FILE = "split_files/vae/wan2.2_vae.safetensors"

REQUIRED_MODULES = ("torch", "gguf", "diffusers", "transformers")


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


def _comfy_dir() -> Path:
    import os
    override = os.environ.get("COMFY_DIR")
    if override:
        return Path(override)
    for candidate in ("/opt/ComfyUI", str(workspace_root() / "ComfyUI")):
        if (Path(candidate) / "main.py").is_file():
            return Path(candidate)
    return Path("/opt/ComfyUI")


def _model_ready(comfy: Path) -> bool:
    checks = (
        comfy / "models" / "unet" / GGUF_FILE,
        comfy / "models" / "text_encoders" / Path(TEXT_ENCODER_FILE).name,
        comfy / "models" / "vae" / Path(VAE_FILE).name,
    )
    return all(path.is_file() and path.stat().st_size > 0 for path in checks)


def check_environment() -> dict:
    """Status environment untuk UI."""
    comfy = _comfy_dir()
    ready = (comfy / "main.py").is_file()
    gguf_node = (comfy / "custom_nodes" / "ComfyUI-GGUF").is_dir()
    models = _model_ready(comfy)
    info = {
        "python": sys.version.split()[0],
        "ffmpeg": shutil.which("ffmpeg") or "TIDAK ADA",
        "ffprobe": shutil.which("ffprobe") or "TIDAK ADA",
        "git": shutil.which("git") or "TIDAK ADA",
        "comfy": f"{comfy} ({'siap' if ready else 'belum ada'})",
        "gguf_node": "ada" if gguf_node else "belum ada",
        "models": "lengkap" if models else "belum lengkap",
        "gpu": "tidak terdeteksi",
    }
    info["comfy_ready"] = ready and gguf_node and models
    if shutil.which("nvidia-smi"):
        try:
            info["gpu"] = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], timeout=60).strip()
        except RuntimeError as exc:
            info["gpu"] = f"gagal query: {exc}"
    return info


def clone_comfy(target: str | Path = None) -> Path:
    """Clone ComfyUI dan node ComfyUI-GGUF."""
    target = Path(target) if target else _comfy_dir()
    if not (target / "main.py").is_file():
        if shutil.which("git") is None:
            raise RuntimeError("git tidak tersedia. Install git dulu.")
        target.parent.mkdir(parents=True, exist_ok=True)
        _run(["git", "clone", "--depth", "1", COMFY_REPO_URL, str(target)])
    node = target / "custom_nodes" / "ComfyUI-GGUF"
    if not node.is_dir():
        node.parent.mkdir(parents=True, exist_ok=True)
        _run(["git", "clone", "--depth", "1", GGUF_NODE_URL, str(node)])
    if not (target / "main.py").is_file():
        raise RuntimeError(f"clone selesai tapi main.py tidak ada di {target}")
    return target


def install_comfy_deps(comfy: str | Path, on_step=None) -> None:
    """Install dependency ComfyUI dan node GGUF."""
    comfy = Path(comfy)
    requirements = comfy / "requirements.txt"
    if not requirements.is_file():
        raise RuntimeError(f"requirements.txt tidak ada di {comfy}")
    if on_step:
        on_step("install dependency ComfyUI")
    _run([sys.executable, "-m", "pip", "install", "-q", "-r", str(requirements)])
    node_req = comfy / "custom_nodes" / "ComfyUI-GGUF" / "requirements.txt"
    if node_req.is_file():
        if on_step:
            on_step("install dependency ComfyUI-GGUF")
        _run([sys.executable, "-m", "pip", "install", "-q", "-r", str(node_req)])


def download_models(comfy: str | Path, on_step=None) -> dict:
    """Unduh tiga file model ke folder ComfyUI yang benar."""
    comfy = Path(comfy)
    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        _run([sys.executable, "-m", "pip", "install", "-q", "huggingface_hub"])
        from huggingface_hub import hf_hub_download

    targets = [
        ("unet", GGUF_REPO, GGUF_FILE, Path(GGUF_FILE).name),
        ("text_encoders", TEXT_ENCODER_REPO, TEXT_ENCODER_FILE, Path(TEXT_ENCODER_FILE).name),
        ("vae", VAE_REPO, VAE_FILE, Path(VAE_FILE).name),
    ]
    result = {}
    for folder, repo, filename, local_name in targets:
        destination = comfy / "models" / folder / local_name
        if destination.is_file() and destination.stat().st_size > 0:
            if on_step:
                on_step(f"{folder}/{local_name} sudah ada, dilewati")
            result[folder] = str(destination)
            continue
        if on_step:
            on_step(f"unduh {repo} :: {filename}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        path = hf_hub_download(repo_id=repo, filename=filename, local_dir=str(comfy / "models" / folder))
        downloaded = Path(path)
        if downloaded != destination:
            shutil.move(str(downloaded), destination)
        result[folder] = str(destination)
    return result


def missing_modules() -> list[str]:
    return [name for name in REQUIRED_MODULES if importlib.util.find_spec(name) is None]


def setup_comfy(root: str | Path | None = None, on_step=None) -> dict:
    """Clone, install dependency, dan unduh model."""
    target = Path(root) if root else _comfy_dir()
    if on_step:
        on_step("siapkan ComfyUI + node GGUF")
    comfy = clone_comfy(target)
    install_comfy_deps(comfy, on_step)
    download_models(comfy, on_step)

    missing = missing_modules()
    if missing:
        raise RuntimeError(f"dependency belum lengkap: {', '.join(missing)}")
    if on_step:
        on_step("setup selesai")
    return {"comfy_dir": str(comfy), "models": _model_ready(comfy)}


# kompatibilitas nama lama
setup_all = setup_comfy

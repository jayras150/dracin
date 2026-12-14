"""Baca konfigurasi runtime dari .env (fallback ke environment)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

def env_file() -> Path:
    """DRACIN_ENV_FILE > .env di folder proyek > .env di cwd."""
    override = os.environ.get("DRACIN_ENV_FILE")
    if override:
        return Path(override)
    project = Path(__file__).with_name(".env")
    if project.is_file():
        return project
    return Path.cwd() / ".env"


def _load_env_file() -> None:
    """Muat .env tanpa dependency wajib; environment yang sudah ada tidak ditimpa."""
    path = env_file()
    if not path.is_file():
        return
    try:
        from dotenv import load_dotenv
        load_dotenv(path, override=False)
        return
    except ImportError:
        pass
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file()


def _get(key: str, default: str = "") -> str:
    return os.environ.get(key, default).strip()


def llm_config(overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Konfigurasi LLM dari .env; overrides menang untuk nilai non-kosong."""
    config: dict[str, Any] = {
        "endpoint_url": _get("LLM_ENDPOINT"),
        "model": _get("LLM_MODEL"),
        "api_key": _get("LLM_API_KEY"),
        "temperature": float(_get("LLM_TEMPERATURE", "0.7")),
        "max_tokens": int(_get("LLM_MAX_TOKENS", "4096")),
        "timeout": float(_get("LLM_TIMEOUT", "120")),
    }
    for key, value in (overrides or {}).items():
        if value not in (None, ""):
            config[key] = value
    missing = [k for k in ("endpoint_url", "model", "api_key") if not config.get(k)]
    if missing:
        raise ValueError(f"Lengkapi .env: {', '.join(missing)}")
    return config


def wan_config(overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Konfigurasi video: ComfyUI + model GGUF."""
    config: dict[str, Any] = {
        "comfy_url": _get("COMFY_URL", "http://127.0.0.1:8188"),
        "unet_name": _get("WAN_UNET", "Wan2.2-TI2V-5B-Q8_0.gguf"),
        "clip_name": _get("WAN_CLIP", "umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
        "vae_name": _get("WAN_VAE", "wan2.2_vae.safetensors"),
        "use_gguf": _get("WAN_USE_GGUF", "true").lower() in {"1", "true", "yes", "ya"},
        "width": int(_get("WAN_WIDTH", "1280")),
        "height": int(_get("WAN_HEIGHT", "704")),
        "fps": int(_get("WAN_FPS", "24")),
        "cuda": _get("CUDA_VERSION", "cu124"),
        "comfy_dir": _get("COMFY_DIR", "/opt/ComfyUI"),
    }
    for key, value in (overrides or {}).items():
        if value not in (None, ""):
            config[key] = value
    return config


def s3_config(overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Kredensial S3-compatible; kosong berarti upload dinonaktifkan."""
    config: dict[str, Any] = {
        "endpoint_url": _get("S3_ENDPOINT"),
        "bucket": _get("S3_BUCKET"),
        "access_key": _get("S3_ACCESS_KEY"),
        "secret_key": _get("S3_SECRET_KEY"),
        "region": _get("S3_REGION"),
        "prefix": _get("S3_PREFIX", "dracin"),
        "public_base_url": _get("S3_PUBLIC_BASE_URL"),
    }
    for key, value in (overrides or {}).items():
        if value not in (None, ""):
            config[key] = value
    return config


def s3_enabled(config: dict[str, Any] | None = None) -> bool:
    """Upload aktif hanya jika endpoint, bucket, dan kredensial lengkap."""
    config = config or s3_config()
    return all(config.get(key) for key in ("endpoint_url", "bucket", "access_key", "secret_key"))


def max_calls(default: int = 200) -> int:
    try:
        return int(_get("LLM_MAX_CALLS", str(default)))
    except ValueError:
        return default


def hf_token() -> str:
    return _get("HF_TOKEN")

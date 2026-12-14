"""Bangun workflow API-format ComfyUI untuk Wan2.2 TI2V-5B (GGUF)."""
from __future__ import annotations

from typing import Any

# Nilai default mengikuti template resmi video_wan2_2_5B_ti2v.json
DEFAULT_NEGATIVE = (
    "色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，"
    "最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，画得不好的手部，"
    "画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，"
    "杂乱的背景，三条腿，背景人很多，倒着走"
)


def build_workflow(
    prompt: str,
    negative_prompt: str = "",
    image_name: str | None = None,
    width: int = 1280,
    height: int = 704,
    frames: int = 121,
    fps: int = 24,
    steps: int = 20,
    cfg: float = 5.0,
    seed: int = 0,
    shift: float = 8.0,
    unet_name: str = "Wan2.2-TI2V-5B-Q8_0.gguf",
    clip_name: str = "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
    vae_name: str = "wan2.2_vae.safetensors",
    filename_prefix: str = "dracin/episode",
    use_gguf: bool = True,
) -> dict[str, Any]:
    """Workflow dalam format API (/prompt), siap dikirim ke ComfyUI.

    use_gguf=True memakai UnetLoaderGGUF dari node ComfyUI-GGUF.
    use_gguf=False memakai UNETLoader bawaan (safetensors).
    """
    if frames % 4 != 1:
        raise ValueError(f"frames harus 4n+1 (17/33/49/81/121), dapat {frames}")
    if width % 32 or height % 32:
        raise ValueError(f"width/height harus kelipatan 32, dapat {width}x{height}")
    if not prompt.strip():
        raise ValueError("prompt kosong")

    loader = "UnetLoaderGGUF" if use_gguf else "UNETLoader"
    loader_inputs: dict[str, Any] = {"unet_name": unet_name}
    if not use_gguf:
        loader_inputs["weight_dtype"] = "default"

    workflow: dict[str, Any] = {
        "37": {"class_type": loader, "inputs": loader_inputs},
        "38": {"class_type": "CLIPLoader", "inputs": {"clip_name": clip_name, "type": "wan", "device": "default"}},
        "39": {"class_type": "VAELoader", "inputs": {"vae_name": vae_name}},
        "48": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["37", 0], "shift": shift}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["38", 0], "text": prompt}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["38", 0], "text": negative_prompt or DEFAULT_NEGATIVE}},
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["48", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["55", 0],
                "seed": seed,
                "control_after_generate": "fixed",
                "steps": steps,
                "cfg": cfg,
                "sampler_name": "uni_pc",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["39", 0]}},
        "57": {"class_type": "CreateVideo", "inputs": {"images": ["8", 0], "fps": fps}},
        "58": {"class_type": "SaveVideo", "inputs": {"video": ["57", 0], "filename_prefix": filename_prefix, "format": "auto", "codec": "auto"}},
    }

    latent_inputs: dict[str, Any] = {"vae": ["39", 0], "width": width, "height": height, "length": frames, "batch_size": 1}
    if image_name:
        workflow["56"] = {"class_type": "LoadImage", "inputs": {"image": image_name}}
        latent_inputs["start_image"] = ["56", 0]
    workflow["55"] = {"class_type": "Wan22ImageToVideoLatent", "inputs": latent_inputs}

    return workflow

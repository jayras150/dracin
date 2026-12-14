"""Video stage: shot manifest, Wan2.2 CLI runner, FFmpeg normalization/assembly."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

FFMPEG_TIMEOUT = 600
WAN_TIMEOUT = 3600


def _run(command: list[str], timeout: int, label: str) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError as exc:
        raise RuntimeError(f"{label}: binary tidak ditemukan ({command[0]}). Pastikan FFmpeg/Wan ada di PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{label}: timeout setelah {timeout}s") from exc
    if result.returncode:
        raise RuntimeError(f"{label} gagal: {result.stderr[-1000:]}")
    return result


def build_shot_manifest(episode: dict[str, Any], output_dir: str | Path = "outputs") -> dict[str, Any]:
    """Episode shots/beats -> manifest. Setiap shot butuh prompt."""
    shots = episode.get("shots", episode.get("beats", []))
    if not isinstance(shots, list) or not shots:
        raise ValueError("episode must contain non-empty shots or beats")
    manifest = {"episode": int(episode.get("episode", 1)), "shots": []}
    for index, shot in enumerate(shots, 1):
        if not isinstance(shot, dict) or not shot.get("prompt"):
            raise ValueError(f"shot {index} needs a prompt")
        manifest["shots"].append({
            "shot": index,
            "prompt": shot["prompt"],
            "reference_image": shot.get("reference_image"),
            "frame_num": int(shot.get("frame_num", 121)),
            "sample_steps": int(shot.get("sample_steps", 40)),
            "guidance_scale": float(shot.get("guidance_scale", 5.0)),
            "seed": shot.get("seed"),
            "output": str(Path(output_dir) / f"shot_{index:03d}.mp4"),
        })
    return manifest


def generate_shot_clip(
    shot: dict[str, Any],
    wan_repo: str | Path,
    ckpt_dir: str | Path,
    size: str = "1280*704",
    python_bin: str = "python",
    offload_model: bool = True,
    t5_cpu: bool = True,
    timeout: int = WAN_TIMEOUT,
    retries: int = 2,
    resume: bool = True,
) -> Path:
    """Jalankan generate.py Wan2.2 untuk satu shot, dengan checkpoint dan retry."""
    repo = Path(wan_repo)
    script = repo / "generate.py"
    if not script.is_file():
        raise FileNotFoundError(f"generate.py tidak ditemukan di {repo}. Clone https://github.com/Wan-Video/Wan2.2")
    if not Path(ckpt_dir).is_dir():
        raise FileNotFoundError(f"ckpt_dir tidak ditemukan: {ckpt_dir}")
    if shot["frame_num"] % 4 != 1:
        raise ValueError(f"frame_num harus 4n+1 (17/33/49/81/121), dapat {shot['frame_num']}")

    target = Path(shot["output"])
    target.parent.mkdir(parents=True, exist_ok=True)
    # checkpoint: clip yang sudah valid tidak di-generate ulang
    if resume and target.is_file() and target.stat().st_size > 0:
        try:
            probe(target)
            return target
        except RuntimeError:
            target.unlink()

    command = [python_bin, str(script), "--task", "ti2v-5B", "--size", size, "--ckpt_dir", str(ckpt_dir),
               "--frame_num", str(shot["frame_num"]), "--sample_steps", str(shot["sample_steps"]),
               "--sample_guide_scale", str(shot["guidance_scale"]), "--prompt", shot["prompt"],
               "--save_file", str(target)]
    image = shot.get("reference_image")
    if image:
        if not Path(image).is_file():
            raise FileNotFoundError(f"reference image missing: {image}")
        command += ["--image", str(image)]
    if shot.get("seed") is not None:
        command += ["--base_seed", str(int(shot["seed"]))]
    command += ["--offload_model", str(offload_model), "--convert_model_dtype"]
    if t5_cpu:
        command += ["--t5_cpu"]

    last: Exception | None = None
    for attempt in range(max(1, retries + 1)):
        try:
            _run(command, timeout, f"Wan shot {shot['shot']}")
            if not target.is_file():
                # generate.py versi lain mengabaikan --save_file
                candidates = sorted(repo.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
                if not candidates:
                    raise RuntimeError("Wan selesai tanpa menghasilkan file .mp4")
                shutil.move(str(candidates[0]), target)
            probe(target)
            return target
        except (RuntimeError, FileNotFoundError) as exc:
            last = exc
            if attempt < retries:
                time.sleep(min(60, 5 * 2 ** attempt))
    raise RuntimeError(f"Wan shot {shot['shot']} gagal setelah {retries + 1} percobaan: {last}") from last


def generate_episode_clips(
    manifest: dict[str, Any],
    wan_repo: str | Path,
    ckpt_dir: str | Path,
    size: str = "1280*704",
    python_bin: str = "python",
    timeout: int = WAN_TIMEOUT,
) -> list[Path]:
    return [generate_shot_clip(shot, wan_repo, ckpt_dir, size, python_bin, timeout=timeout) for shot in manifest["shots"]]


def probe(path: str | Path) -> dict[str, Any]:
    """ffprobe JSON; tolak file tanpa stream video atau durasi tidak valid."""
    source = Path(path)
    if not source.is_file() or source.stat().st_size == 0:
        raise RuntimeError(f"file tidak ada atau kosong: {source}")
    result = _run(["ffprobe", "-v", "error", "-show_entries",
                   "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration,format_name",
                   "-of", "json", str(source)], FFMPEG_TIMEOUT, f"ffprobe {source.name}")
    import json as _json
    info = _json.loads(result.stdout or "{}")
    streams = info.get("streams", [])
    if not any(s.get("codec_type") == "video" for s in streams):
        raise RuntimeError(f"{source.name} tidak punya stream video")
    try:
        duration = float(info.get("format", {}).get("duration", 0))
    except (TypeError, ValueError):
        duration = 0.0
    if duration <= 0:
        raise RuntimeError(f"{source.name} durasi tidak valid")
    return {"duration": duration, "has_audio": any(s.get("codec_type") == "audio" for s in streams), "streams": streams}


def normalize_clip(path: str | Path, output_dir: str | Path, index: int, width=1280, height=720, fps=24) -> Path:
    """Seragamkan resolusi/fps/audio agar concat tidak terpotong."""
    source = Path(path)
    info = probe(source)
    target = Path(output_dir) / f"clip_{index:03d}.mp4"
    target.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source)]
    if not info["has_audio"]:
        command += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest"]
    command += ["-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p",
                "-r", str(fps), "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-c:a", "aac", "-ar", "48000", "-ac", "2", str(target)]
    _run(command, FFMPEG_TIMEOUT, f"normalize {source.name}")
    return target


def assemble_episode(clips: list[str | Path], output: str | Path, width=1280, height=720, fps=24) -> Path:
    """Normalize + concat dengan re-encode dan cek durasi untuk menangkap truncation."""
    if not clips:
        raise ValueError("clips tidak boleh kosong")
    with tempfile.TemporaryDirectory() as directory:
        normalized, expected = [], 0.0
        for index, clip in enumerate(clips, 1):
            normalized.append(normalize_clip(clip, directory, index, width, height, fps))
            expected += probe(normalized[-1])["duration"]
        listing = Path(directory) / "concat.txt"
        listing.write_text("".join(f"file '{clip.as_posix()}'\n" for clip in normalized), encoding="utf-8")
        target = Path(output)
        target.parent.mkdir(parents=True, exist_ok=True)
        _run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
              "-c:v", "libx264", "-crf", "18", "-c:a", "aac", "-ar", "48000", "-ac", "2", str(target)],
             FFMPEG_TIMEOUT, "concat episode")
    actual = probe(target)["duration"]
    if abs(expected - actual) > 0.5:
        raise RuntimeError(f"durasi episode {actual:.2f}s tidak sesuai total clip {expected:.2f}s (kemungkinan truncation)")
    return target

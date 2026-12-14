"""Upload hasil video ke S3-compatible storage."""
from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Any

CONTENT_TYPES = {".mp4": "video/mp4", ".ass": "text/plain; charset=utf-8", ".srt": "text/plain; charset=utf-8"}


def _client(config: dict[str, Any]):
    try:
        import boto3
    except ImportError as exc:
        raise RuntimeError("Install boto3 dulu: %pip install boto3") from exc
    return boto3.client(
        "s3",
        endpoint_url=config["endpoint_url"],
        aws_access_key_id=config["access_key"],
        aws_secret_access_key=config["secret_key"],
        region_name=config.get("region") or None,
    )


def object_key(path: str | Path, prefix: str = "", episode: int | None = None) -> str:
    """Bangun key: <prefix>/episode_001.mp4 (atau <prefix>/<nama file>)."""
    name = Path(path).name
    if episode is not None:
        name = f"episode_{episode:03d}{Path(path).suffix}"
    parts = [part.strip("/") for part in (prefix, name) if part and part.strip("/")]
    return "/".join(parts)


def upload_file(
    path: str | Path,
    config: dict[str, Any],
    key: str | None = None,
    episode: int | None = None,
    extra_files: list[str | Path] | None = None,
) -> dict[str, Any]:
    """Upload file (dan file pendamping seperti .ass) ke S3; kembalikan info objek."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(source)
    bucket = config.get("bucket")
    if not bucket:
        raise ValueError("S3 bucket belum diisi di .env")
    client = _client(config)
    prefix = config.get("prefix", "")
    uploaded: list[dict[str, str]] = []

    targets = [(source, key or object_key(source, prefix, episode))]
    for extra in extra_files or []:
        extra_path = Path(extra)
        if extra_path.is_file():
            targets.append((extra_path, object_key(extra_path, prefix, episode)))

    for target_path, target_key in targets:
        content_type = CONTENT_TYPES.get(target_path.suffix.lower()) or mimetypes.guess_type(target_path.name)[0] or "application/octet-stream"
        client.upload_file(str(target_path), bucket, target_key, ExtraArgs={"ContentType": content_type})
        uploaded.append({"key": target_key, "content_type": content_type})

    base = config.get("public_base_url") or f"{str(config['endpoint_url']).rstrip('/')}/{bucket}"
    return {
        "bucket": bucket,
        "files": uploaded,
        "key": uploaded[0]["key"],
        "url": f"{base.rstrip('/')}/{uploaded[0]['key']}",
    }


def upload_episode(path: str | Path, config: dict[str, Any], episode: int) -> dict[str, Any]:
    """Upload episode MP4 beserta file .ass di sampingnya."""
    source = Path(path)
    sidecar = source.with_suffix(".ass")
    return upload_file(source, config, episode=episode, extra_files=[sidecar] if sidecar.is_file() else [])


def check_storage(config: dict[str, Any]) -> dict[str, Any]:
    """Verifikasi kredensial dan bucket bisa diakses."""
    client = _client(config)
    bucket = config["bucket"]
    client.head_bucket(Bucket=bucket)
    return {"bucket": bucket, "endpoint": config["endpoint_url"], "prefix": config.get("prefix", "")}

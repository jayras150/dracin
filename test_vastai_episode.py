"""Uji 1 episode nyata end-to-end di Vast.ai.

Jalankan di JupyterLab Vast.ai setelah:
  1. Tombol "Setup lengkap" (clone repo + install + download model)
  2. Isi story_config.json (panel cerita)
  3. Isi .env (LLM_ENDPOINT, LLM_MODEL, LLM_API_KEY, WAN_REPO, WAN_CKPT_DIR)

Usage:
  python test_vastai_episode.py --episodes 1
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from autopilot import run_story_serial, run_video_serial
from settings import llm_config, wan_config
from setup_pipeline import check_environment, detect_paths


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=1, help="jumlah episode cerita yang ditulis")
    parser.add_argument("--skip-story", action="store_true", help="pakai episode_scripts yang sudah ada")
    args = parser.parse_args()

    try:
        llm = llm_config()
    except ValueError as exc:
        print(f".env belum lengkap: {exc}", file=sys.stderr)
        return 2
    wan = wan_config()

    env = check_environment()
    print("=== environment ===")
    for k, v in env.items():
        print(f"  {k}: {v}")
    print(f"  LLM model: {llm['model']} | endpoint: {llm['endpoint_url']}")
    print(f"  Wan repo: {wan['wan_repo']} | ckpt: {wan['ckpt_dir']}")

    paths = detect_paths()
    if not paths["repo_ready"] or not paths["ckpt_ready"]:
        print("Repo atau checkpoint belum siap; jalankan tombol Setup lengkap.", file=sys.stderr)
        return 3

    started = time.time()
    if not args.skip_story:
        print(f"\n=== cerita: {args.episodes} episode ===")
        run_story_serial(
            llm_config=llm,
            target_episodes=args.episodes,
            max_calls=20,
            on_progress=lambda m: print(" ", m),
        )

    print("\n=== video: episode 1 ===")
    results = run_video_serial(
        wan_repo=wan["wan_repo"],
        ckpt_dir=wan["ckpt_dir"],
        size=wan["size"],
        episodes=[1],
        subtitles=True,
        on_progress=lambda m: print(" ", m),
    )

    print("\n=== hasil ===")
    print(json.dumps(results, indent=2))
    for path in results.values():
        size_mb = Path(path).stat().st_size / 1_048_576
        print(f"  {path}  {size_mb:.1f} MB")
    print(f"\ntotal waktu: {time.time() - started:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
